import gc
import hashlib
import threading
import unittest
import weakref
from unittest import mock
from xml.etree import ElementTree as ET

import requests

from tests.support.http_stubs import FakeResponse, FakeSession
from yawsp_app.search import parse_query
from yawsp_app.webshare import WebshareClient, WebshareError


class MemorySettings:
    def __init__(self, **values):
        self.values = {
            "wsuser": "alice",
            "wspass": "password",
            "token": "",
            "token_wsuser_hash": hashlib.sha256(b"alice").hexdigest(),
            "duuid": "device-123",
        }
        self.values.update(values)

    def get(self, key):
        return self.values.get(key, "")

    def set(self, key, value):
        self.values[key] = value


def xml_response(xml, status_code=200):
    return FakeResponse(content=xml, status_code=status_code)


def client_for(responses, **settings):
    session = FakeSession(responses)
    client = WebshareClient(session, MemorySettings(**settings))
    return client, session, client.settings


class TransportTests(unittest.TestCase):
    def test_timeout_raises_chained_domain_error_instead_of_returning_none(self):
        client, _, _ = client_for([requests.Timeout("timed out")])

        with self.assertRaises(WebshareError) as caught:
            client.search("token", parse_query("query"), "", "", 20, 0)

        self.assertIsInstance(caught.exception.__cause__, requests.Timeout)

    def test_http_500_raises_chained_domain_error_instead_of_returning_none(self):
        client, _, _ = client_for([xml_response("", status_code=500)])

        with self.assertRaises(WebshareError) as caught:
            client.login()

        self.assertIsInstance(caught.exception.__cause__, requests.HTTPError)

    def test_redirect_rejects_post_without_forwarding_body_credentials(self):
        for status_code, location in (
            (307, "https://attacker.invalid/collect-307"),
            (308, "https://attacker.invalid/collect-308"),
            (302, "/api/same-origin-target/"),
        ):
            with self.subTest(status_code=status_code, location=location):
                valid_xml = "<response><status>OK</status><vip>0</vip></response>"
                redirect = xml_response(valid_xml, status_code=status_code)
                redirect.headers["Location"] = location
                acceptable_target = xml_response(valid_xml)
                client, session, _ = client_for([redirect, acceptable_target])

                with self.assertRaisesRegex(WebshareError, "HTTP {0}".format(status_code)):
                    client._post("user_data", {"wst": "synthetic-wst"})

                self.assertEqual(len(session.calls), 1)
                self.assertIs(session.calls[0]["kwargs"]["allow_redirects"], False)
                self.assertTrue(redirect.closed)
                self.assertFalse(acceptable_target.closed)

    def test_malformed_xml_raises_chained_domain_error(self):
        client, _, _ = client_for([xml_response("<response><status>OK</status>")])

        with self.assertRaises(WebshareError) as caught:
            client.get_link("ident", "token")

        self.assertIsInstance(caught.exception.__cause__, ET.ParseError)

    def test_valid_chunked_xml_is_parsed_without_content_access_and_closed(self):
        response = FakeResponse(
            chunks=[b"<response><status>OK</status>", b"<vip>0</vip></response>"],
            forbid_content=True,
        )
        client, _, _ = client_for([response])

        xml = client._post("user_data", {"wst": "token"})

        self.assertEqual(xml.findtext("vip"), "0")
        self.assertTrue(response.closed)

    def test_declared_and_chunked_oversize_xml_close_before_parsing(self):
        for declared in (True, False):
            with self.subTest(declared=declared):
                headers = {"Content-Length": str(4 * 1024 * 1024 + 1)} if declared else {}
                chunks = None if declared else [b"<response>", b"x" * (4 * 1024 * 1024)]
                response = FakeResponse(
                    chunks=chunks,
                    headers=headers,
                    forbid_content=True,
                )
                client, _, _ = client_for([response])

                with mock.patch(
                    "yawsp_app.webshare.ET.fromstring",
                    side_effect=AssertionError("oversize body reached XML parser"),
                ):
                    with self.assertRaisesRegex(WebshareError, "response is too large"):
                        client._post("user_data", {"wst": "token"})

                self.assertTrue(response.closed)

    def test_non_ok_search_response_is_a_domain_error(self):
        client, _, _ = client_for(
            [xml_response("<response><status>ERROR</status></response>")]
        )

        with self.assertRaises(WebshareError):
            client.search("token", parse_query("query"), "", "", 20, 0)

    def test_non_ok_link_response_is_a_domain_error(self):
        client, _, _ = client_for(
            [xml_response("<response><status>ERROR</status></response>")]
        )

        with self.assertRaises(WebshareError):
            client.get_link("ident", "token")


class AuthenticationTests(unittest.TestCase):
    def test_clients_with_shared_settings_share_and_release_auth_lock(self):
        settings = MemorySettings(token="existing-token")
        settings_reference = weakref.ref(settings)
        session_a = FakeSession(
            [xml_response("<response><status>OK</status><vip>0</vip></response>")]
        )
        session_b = FakeSession(
            [xml_response("<response><status>OK</status><vip>0</vip></response>")]
        )
        client_a = WebshareClient(session_a, settings)
        client_b = WebshareClient(session_b, settings)
        original_post = session_a.post
        first_entered = threading.Event()
        release_first = threading.Event()

        def blocking_post(*args, **kwargs):
            response = original_post(*args, **kwargs)
            first_entered.set()
            if not release_first.wait(2):
                raise AssertionError("timed out waiting to release first validation")
            return response

        session_a.post = blocking_post
        results = []
        errors = []
        second_done = threading.Event()

        def authenticate(client, capture_completion=False):
            try:
                results.append(client.revalidate())
            except Exception as error:
                errors.append(error)
            finally:
                if capture_completion:
                    second_done.set()

        first = threading.Thread(target=authenticate, args=(client_a,))
        second = threading.Thread(
            target=authenticate, args=(client_b,), kwargs={"capture_completion": True}
        )
        first.start()
        self.assertTrue(first_entered.wait(1))
        second.start()
        try:
            self.assertFalse(
                second_done.wait(0.1),
                "independent client entered while shared settings were locked",
            )
            self.assertEqual(session_b.calls, [])
        finally:
            release_first.set()
            first.join(2)
            second.join(2)

        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(results, ["existing-token", "existing-token"])

        del client_a, client_b, settings
        gc.collect()
        self.assertIsNone(settings_reference())

    def test_nonweakrefable_settings_fail_closed_to_one_shared_auth_lock(self):
        class SlottedSettings:
            __slots__ = ()

        first = WebshareClient(FakeSession(), SlottedSettings())
        settings = first.settings
        second = WebshareClient(FakeSession(), settings)

        self.assertIs(first._auth_lock, second._auth_lock)

    def test_late_successful_login_preserves_and_revalidates_replacement(self):
        client, session, settings = client_for(
            [
                xml_response("<response><status>ERROR</status></response>"),
                xml_response("<response><status>OK</status><salt>salt1234</salt></response>"),
                xml_response("<response><status>OK</status><token>stale-login-token</token></response>"),
                xml_response("<response><status>OK</status><vip>0</vip></response>"),
            ],
            token="expired-token",
        )
        original_post = session.post

        def replacing_post(*args, **kwargs):
            response = original_post(*args, **kwargs)
            if args[0].endswith("/login/"):
                settings.set("token", "replacement-token")
            return response

        session.post = replacing_post

        self.assertEqual(client.revalidate(), "replacement-token")

        self.assertEqual(settings.get("token"), "replacement-token")
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["user_data", "salt", "login", "user_data"],
        )
        self.assertEqual(
            session.calls[-1]["kwargs"]["data"], {"wst": "replacement-token"}
        )

    def test_late_rejection_revalidates_and_preserves_replacement_token(self):
        responses = [
            xml_response("<response><status>ERROR</status></response>"),
            xml_response("<response><status>OK</status><vip>0</vip></response>"),
        ]
        client, session, settings = client_for(responses, token="expired-token")
        original_post = session.post

        def replacing_post(*args, **kwargs):
            response = original_post(*args, **kwargs)
            if kwargs["data"] == {"wst": "expired-token"}:
                settings.set("token", "replacement-token")
            return response

        session.post = replacing_post

        self.assertEqual(client.revalidate(), "replacement-token")

        self.assertEqual(settings.get("token"), "replacement-token")
        self.assertEqual(
            [call["kwargs"]["data"] for call in session.calls],
            [{"wst": "expired-token"}, {"wst": "replacement-token"}],
        )

    def test_token_from_another_account_is_never_reused(self):
        client, session, settings = client_for(
            [
                xml_response("<response><status>OK</status><salt>salt1234</salt></response>"),
                xml_response("<response><status>OK</status><token>bob-token</token></response>"),
                xml_response("<response><status>OK</status><vip>0</vip></response>"),
            ],
            token="alice-token",
        )
        settings.set("wsuser", "bob")

        self.assertEqual(client.revalidate(), "bob-token")
        self.assertEqual(settings.get("token"), "bob-token")
        self.assertNotEqual(settings.get("token_wsuser_hash"), hashlib.sha256(b"alice").hexdigest())
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["salt", "login", "user_data"],
        )

    def test_legacy_unbound_token_forces_login_before_validation(self):
        client, session, _ = client_for(
            [
                xml_response("<response><status>OK</status><salt>salt1234</salt></response>"),
                xml_response("<response><status>OK</status><token>new-token</token></response>"),
                xml_response("<response><status>OK</status><vip>0</vip></response>"),
            ],
            token_wsuser_hash="", token="legacy-token",
        )

        self.assertEqual(client.revalidate(), "new-token")
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["salt", "login", "user_data"],
        )

    def test_login_uses_bundled_md5_protocol_and_stores_returned_token(self):
        client, session, settings = client_for(
            [
                xml_response(
                    "<response><status>OK</status><salt>salt1234</salt></response>"
                ),
                xml_response(
                    "<response><status>OK</status><token>new-token</token></response>"
                ),
            ]
        )

        token = client.login()

        self.assertEqual(token, "new-token")
        self.assertEqual(settings.get("token"), "new-token")
        self.assertEqual(len(session.calls), 2)
        self.assertEqual(
            session.calls[0]["kwargs"]["data"], {"username_or_email": "alice"}
        )
        self.assertEqual(
            session.calls[1]["kwargs"]["data"],
            {
                "username_or_email": "alice",
                "password": "cb96eb202b56a652fa18108461fcc0e8d34f961c",
                "digest": "caf8d422b75dd7b72d21dcaa24d666d2",
                "keep_logged_in": 1,
            },
        )
        self.assertTrue(
            session.calls[1]["url"].endswith("/login/"),
            session.calls[1]["url"],
        )
        self.assertEqual(session.calls[1]["kwargs"]["timeout"], 30)

    def test_rejected_login_returns_none_and_leaves_no_saved_token(self):
        client, session, settings = client_for(
            [
                xml_response(
                    "<response><status>OK</status><salt>salt1234</salt></response>"
                ),
                xml_response("<response><status>ERROR</status></response>"),
            ],
            token="stale-token",
        )
        client.is_vip = True

        self.assertIsNone(client.login())
        self.assertIsNone(client.is_vip)
        self.assertEqual(settings.get("token"), "")
        self.assertEqual(len(session.calls), 2)

    def test_rejected_salt_request_returns_none_without_attempting_login(self):
        client, session, settings = client_for(
            [xml_response("<response><status>ERROR</status></response>")]
        )

        self.assertIsNone(client.login())
        self.assertEqual(settings.get("token"), "")
        self.assertEqual(len(session.calls), 1)
        self.assertTrue(session.calls[0]["url"].endswith("/salt/"))

    def test_empty_credentials_return_none_without_transport_or_old_token(self):
        client, session, settings = client_for([], wsuser="", token="stale-token")

        self.assertIsNone(client.login())
        self.assertEqual(settings.get("token"), "")
        self.assertEqual(session.calls, [])

    def test_successful_login_requires_token_element(self):
        client, _, settings = client_for(
            [
                xml_response(
                    "<response><status>OK</status><salt>salt1234</salt></response>"
                ),
                xml_response("<response><status>OK</status></response>"),
            ]
        )

        with self.assertRaises(WebshareError):
            client.login()
        self.assertEqual(settings.get("token"), "")

    def test_empty_token_login_validates_new_token_capability(self):
        client, session, settings = client_for(
            [
                xml_response("<response><status>OK</status><salt>salt1234</salt></response>"),
                xml_response("<response><status>OK</status><token>new-free-token</token></response>"),
                xml_response("<response><status>OK</status><vip>0</vip></response>"),
            ]
        )

        self.assertEqual(client.revalidate(), "new-free-token")
        self.assertIs(client.is_vip, False)
        self.assertEqual(settings.get("token"), "new-free-token")
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["salt", "login", "user_data"],
        )
        self.assertEqual(session.calls[-1]["kwargs"]["data"], {"wst": "new-free-token"})

    def test_rejected_existing_token_renews_and_validates_new_capability(self):
        client, session, settings = client_for(
            [
                xml_response("<response><status>ERROR</status></response>"),
                xml_response("<response><status>OK</status><salt>salt1234</salt></response>"),
                xml_response("<response><status>OK</status><token>renewed-free-token</token></response>"),
                xml_response("<response><status>OK</status><vip>0</vip></response>"),
            ],
            token="expired-token",
        )

        self.assertEqual(client.revalidate(), "renewed-free-token")
        self.assertIs(client.is_vip, False)
        self.assertEqual(settings.get("token"), "renewed-free-token")
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["user_data", "salt", "login", "user_data"],
        )
        self.assertEqual(
            [call["kwargs"]["data"] for call in (session.calls[0], session.calls[-1])],
            [{"wst": "expired-token"}, {"wst": "renewed-free-token"}],
        )

    def test_fresh_login_user_data_rejection_never_returns_unknown_token(self):
        client, session, settings = client_for(
            [
                xml_response("<response><status>OK</status><salt>salt1234</salt></response>"),
                xml_response("<response><status>OK</status><token>unverified-token</token></response>"),
                xml_response("<response><status>ERROR</status></response>"),
            ]
        )
        client.is_vip = True

        self.assertIsNone(client.revalidate())
        self.assertIsNone(client.is_vip)
        self.assertEqual(settings.get("token"), "")
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["salt", "login", "user_data"],
        )

    def test_valid_existing_token_marks_free_account_and_returns_token(self):
        client, session, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status><vip>0</vip></response>"
                )
            ],
            token="existing-token",
        )
        self.assertIsNone(client.is_vip)

        self.assertEqual(client.revalidate(), "existing-token")
        self.assertIs(client.is_vip, False)
        self.assertEqual(
            session.calls[0]["kwargs"]["data"], {"wst": "existing-token"}
        )

    def test_valid_existing_token_marks_vip_account_and_returns_token(self):
        client, _, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status><vip>1</vip></response>"
                )
            ],
            token="existing-token",
        )

        self.assertEqual(client.revalidate(), "existing-token")
        self.assertIs(client.is_vip, True)

    def test_valid_existing_token_rejects_unexpected_vip_value(self):
        client, _, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status><vip>unexpected</vip></response>"
                )
            ],
            token="existing-token",
        )

        with self.assertRaisesRegex(
            WebshareError, "Webshare user_data returned invalid <vip>"
        ):
            client.revalidate()
        self.assertIsNone(client.is_vip)

    def test_successful_revalidation_with_missing_vip_is_invalid_response(self):
        client, session, _ = client_for(
            [xml_response("<response><status>OK</status></response>")],
            token="existing-token",
        )

        with self.assertRaises(WebshareError):
            client.revalidate()
        self.assertEqual(len(session.calls), 1)

    def test_invalid_existing_token_is_cleared_and_failed_fallback_returns_none(self):
        client, session, settings = client_for(
            [
                xml_response("<response><status>ERROR</status></response>"),
                xml_response(
                    "<response><status>OK</status><salt>salt1234</salt></response>"
                ),
                xml_response("<response><status>ERROR</status></response>"),
            ],
            token="expired-token",
        )

        self.assertIsNone(client.revalidate())
        self.assertEqual(settings.get("token"), "")
        self.assertEqual(
            [call["url"].rsplit("/", 2)[-2] for call in session.calls],
            ["user_data", "salt", "login"],
        )


class SearchTests(unittest.TestCase):
    def test_search_sends_normalized_episode_query_and_request_parameters(self):
        client, session, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status>"
                    "<file><name>Show.S01E02.mkv</name><ident>abc</ident></file>"
                    "</response>"
                )
            ]
        )

        page = client.search(
            "token", parse_query("Show S1E2"), "video", "recent", 50, 100
        )

        self.assertEqual(page.raw_count, 1)
        self.assertEqual(len(page.files), 1)
        self.assertEqual(
            session.calls[0]["kwargs"]["data"],
            {
                "what": "Show S01E02",
                "category": "video",
                "sort": "recent",
                "limit": 50,
                "offset": 100,
                "wst": "token",
                "maybe_removed": "true",
            },
        )

    def test_search_retains_raw_count_and_skips_items_missing_name_or_ident(self):
        client, _, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status>"
                    "<file><name>valid.mkv</name><ident>valid-id</ident></file>"
                    "<file><ident>missing-name</ident></file>"
                    "<file><name>missing-ident.mkv</name></file>"
                    "</response>"
                )
            ]
        )

        with self.assertLogs("yawsp_app.webshare", level="WARNING") as logs:
            page = client.search("token", parse_query("valid"), "", "", 20, 0)

        self.assertEqual(page.raw_count, 3)
        self.assertEqual(len(page.files), 1)
        self.assertIsInstance(page.files[0], ET.Element)
        self.assertEqual(page.files[0].findtext("name"), "valid.mkv")
        self.assertEqual(page.files[0].findtext("ident"), "valid-id")
        self.assertEqual(len(logs.output), 2)


class FileOperationTests(unittest.TestCase):
    def test_info_retries_non_ok_response_with_maybe_removed(self):
        client, session, _ = client_for(
            [
                xml_response("<response><status>ERROR</status></response>"),
                xml_response(
                    "<response><status>OK</status><name>file.mkv</name>"
                    "<ident>file-id</ident><size>123</size></response>"
                ),
            ]
        )

        result = client.get_info("file-id", "token")

        self.assertIsInstance(result, ET.Element)
        self.assertEqual(result.findtext("name"), "file.mkv")
        self.assertEqual(len(session.calls), 2)
        self.assertEqual(
            session.calls[0]["kwargs"]["data"],
            {"ident": "file-id", "wst": "token"},
        )
        self.assertEqual(
            session.calls[1]["kwargs"]["data"],
            {"ident": "file-id", "wst": "token", "maybe_removed": "true"},
        )

    def test_info_raises_after_allowed_retry_also_rejects_file(self):
        client, session, _ = client_for(
            [
                xml_response("<response><status>ERROR</status></response>"),
                xml_response("<response><status>ERROR</status></response>"),
            ]
        )

        with self.assertRaises(WebshareError):
            client.get_info("file-id", "token")
        self.assertEqual(len(session.calls), 2)

    def test_info_accepts_documented_success_without_repeating_request_ident(self):
        client, _, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status><name>file.mkv</name>"
                    "<size>123</size><type>mkv</type><available>1</available>"
                    "</response>"
                )
            ]
        )

        result = client.get_info("file-id", "token")

        self.assertEqual(result.findtext("name"), "file.mkv")
        self.assertEqual(result.findtext("available"), "1")
        self.assertIsNone(result.findtext("ident"))

    def test_info_success_requires_name(self):
        for fixture in (
            "<response><status>OK</status><ident>file-id</ident></response>",
            "<response><status>OK</status><name> </name></response>",
        ):
            with self.subTest(fixture=fixture):
                client, _, _ = client_for([xml_response(fixture)])
                with self.assertRaises(WebshareError):
                    client.get_info("file-id", "token")

    def test_link_uses_device_uuid_dtype_and_returns_raw_link(self):
        client, session, _ = client_for(
            [
                xml_response(
                    "<response><status>OK</status>"
                    "<link>https://cdn.invalid/file.mkv</link></response>"
                )
            ]
        )

        link = client.get_link("file-id", "token", dtype="file_download")

        self.assertEqual(link, "https://cdn.invalid/file.mkv")
        self.assertEqual(
            session.calls[0]["kwargs"]["data"],
            {
                "ident": "file-id",
                "wst": "token",
                "download_type": "file_download",
                "device_uuid": "device-123",
            },
        )

    def test_successful_link_response_requires_link_element(self):
        client, _, _ = client_for(
            [xml_response("<response><status>OK</status></response>")]
        )

        with self.assertRaises(WebshareError):
            client.get_link("file-id", "token")

    def test_generated_device_uuid_is_saved_and_reused_by_independent_link_calls(self):
        client, session, settings = client_for(
            [
                xml_response(
                    "<response><status>OK</status><link>https://cdn.invalid/1</link>"
                    "</response>"
                ),
                xml_response(
                    "<response><status>OK</status><link>https://cdn.invalid/2</link>"
                    "</response>"
                ),
            ],
            duuid="",
        )

        self.assertEqual(client.get_link("one", "token"), "https://cdn.invalid/1")
        self.assertEqual(client.get_link("two", "token"), "https://cdn.invalid/2")

        generated = settings.get("duuid")
        self.assertTrue(generated)
        self.assertEqual(
            [call["kwargs"]["data"]["device_uuid"] for call in session.calls],
            [generated, generated],
        )


if __name__ == "__main__":
    unittest.main()
