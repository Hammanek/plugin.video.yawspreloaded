"""Validated Webshare transport and authentication without Kodi dependencies."""

from dataclasses import dataclass
import hashlib
import logging
import threading
from typing import Tuple
import uuid
import weakref
from xml.etree import ElementTree as ET

import requests

try:
    from urllib.parse import parse_qs, urlsplit
except ImportError:  # pragma: no cover - retained for older Kodi interpreters
    from urlparse import parse_qs, urlsplit

from md5crypt import md5crypt
from yawsp_app.diagnostics import sanitize_exception


_REALM = b":Webshare:"
_TIMEOUT = 30
_MAX_RESPONSE_BYTES = 4 * 1024 * 1024
_RESPONSE_CHUNK_BYTES = 64 * 1024
_LOGGER = logging.getLogger(__name__)


class WebshareError(RuntimeError):
    """A Webshare transport failure or invalid API response."""


def _has_error_query(link):
    try:
        return "error" in parse_qs(urlsplit(link).query, keep_blank_values=True)
    except (TypeError, ValueError):
        return True


@dataclass(frozen=True)
class XmlSearchPage:
    """Valid raw result elements and the count before invalid items are skipped."""

    files: Tuple[ET.Element, ...]
    raw_count: int


def _required_text(xml, tag):
    element = xml.find(tag)
    if element is None or element.text is None or not element.text.strip():
        raise WebshareError("Webshare response is missing required <{0}>".format(tag))
    return element.text


def _is_ok(xml):
    return _required_text(xml, "status") == "OK"


_SETTINGS_AUTH_LOCKS = weakref.WeakKeyDictionary()
_SETTINGS_AUTH_LOCKS_GUARD = threading.Lock()
_UNSUPPORTED_SETTINGS_AUTH_LOCK = threading.RLock()


def _settings_auth_lock(settings):
    try:
        with _SETTINGS_AUTH_LOCKS_GUARD:
            lock = _SETTINGS_AUTH_LOCKS.get(settings)
            if lock is None:
                lock = threading.RLock()
                _SETTINGS_AUTH_LOCKS[settings] = lock
            return lock
    except TypeError:
        # Over-serialize unsupported settings rather than permit independent auth.
        return _UNSUPPORTED_SETTINGS_AUTH_LOCK


class WebshareClient:
    def __init__(self, session, settings, api_url="https://webshare.cz/api/"):
        self.session = session
        self.settings = settings
        self.api_url = api_url if api_url.endswith("/") else api_url + "/"
        self.is_vip = None
        self._auth_lock = _settings_auth_lock(settings)

    def _post(self, endpoint, data):
        response = None
        try:
            response = self.session.post(
                self.api_url + endpoint + "/",
                data=data,
                timeout=_TIMEOUT,
                allow_redirects=False,
            )
            if 300 <= response.status_code < 400:
                raise WebshareError(
                    "Webshare {0} returned HTTP {1}".format(endpoint, response.status_code)
                )
            response.raise_for_status()
            content_length = next(
                (
                    value
                    for name, value in response.headers.items()
                    if str(name).casefold() == "content-length"
                ),
                None,
            )
            if content_length is not None:
                try:
                    declared_length = int(content_length)
                except (TypeError, ValueError, OverflowError):
                    declared_length = None
                if declared_length is not None and declared_length > _MAX_RESPONSE_BYTES:
                    raise WebshareError(
                        "Webshare {0} response is too large".format(endpoint)
                    )

            body = bytearray()
            for chunk in response.iter_content(chunk_size=_RESPONSE_CHUNK_BYTES):
                if not chunk:
                    continue
                if len(body) + len(chunk) > _MAX_RESPONSE_BYTES:
                    raise WebshareError(
                        "Webshare {0} response is too large".format(endpoint)
                    )
                body.extend(chunk)
            return ET.fromstring(bytes(body))
        except requests.RequestException as error:
            sanitize_exception(error)
            raise WebshareError(
                "Webshare {0} request failed: {1}".format(endpoint, error)
            ) from error
        except ET.ParseError as error:
            raise WebshareError(
                "Webshare {0} returned malformed XML".format(endpoint)
            ) from error
        finally:
            if response is not None:
                response.close()

    def _reject_login(self, expected_token):
        if self.settings.get("token") == expected_token:
            self.is_vip = None
            self.settings.set("token", "")
        return None

    def login(self):
        with self._auth_lock:
            expected_token = self.settings.get("token")
            username = self.settings.get("wsuser")
            password = self.settings.get("wspass")
            if not username or not password:
                return self._reject_login(expected_token)

            salt_xml = self._post("salt", {"username_or_email": username})
            if not _is_ok(salt_xml):
                return self._reject_login(expected_token)
            salt = _required_text(salt_xml, "salt")

            encrypted_password = hashlib.sha1(
                md5crypt(password.encode("utf-8"), salt.encode("utf-8")).encode("utf-8")
            ).hexdigest()
            digest = hashlib.md5(
                username.encode("utf-8") + _REALM + encrypted_password.encode("utf-8")
            ).hexdigest()
            login_xml = self._post(
                "login",
                {
                    "username_or_email": username,
                    "password": encrypted_password,
                    "digest": digest,
                    "keep_logged_in": 1,
                },
            )
            if not _is_ok(login_xml):
                return self._reject_login(expected_token)

            token = _required_text(login_xml, "token")
            if self.settings.get("token") != expected_token:
                return None
            self.settings.set("token", token)
            self.settings.set("token_wsuser_hash", hashlib.sha256(username.encode("utf-8")).hexdigest())
            return token

    def _validate_token(self, token):
        user_xml = self._post("user_data", {"wst": token})
        if not _is_ok(user_xml):
            return None
        vip = _required_text(user_xml, "vip")
        if vip not in ("0", "1"):
            raise WebshareError("Webshare user_data returned invalid <vip>")
        self.is_vip = vip == "1"
        return token

    def revalidate(self):
        with self._auth_lock:
            while True:
                token = self.settings.get("token")
                binding = hashlib.sha256(self.settings.get("wsuser").encode("utf-8")).hexdigest()
                if token and self.settings.get("token_wsuser_hash") != binding:
                    if self.settings.get("token") != token:
                        continue
                    self.is_vip = None
                    self.settings.set("token", "")
                    token = ""
                if token:
                    validated = self._validate_token(token)
                    if self.settings.get("token") != token:
                        # Another owner installed a token during the HTTP request.
                        continue
                    if validated is not None:
                        return token
                    self.is_vip = None
                    self.settings.set("token", "")

                previous_token = self.settings.get("token")
                token = self.login()
                if token is None:
                    if self.settings.get("token") != previous_token:
                        continue
                    return None
                self.is_vip = None
                validated = self._validate_token(token)
                if self.settings.get("token") != token:
                    continue
                if validated is None:
                    return self._reject_login(token)
                return token

    def search(self, token, query, category, sort, limit, offset):
        xml = self._post(
            "search",
            {
                "what": query.api_text,
                "category": category,
                "sort": sort,
                "limit": limit,
                "offset": offset,
                "wst": token,
                "maybe_removed": "true",
            },
        )
        if not _is_ok(xml):
            raise WebshareError("Webshare search rejected the request")

        raw_files = list(xml.iter("file"))
        valid_files = []
        for file_element in raw_files:
            try:
                _required_text(file_element, "name")
                _required_text(file_element, "ident")
            except WebshareError as error:
                _LOGGER.warning("Skipping invalid Webshare search result: %s", error)
            else:
                valid_files.append(file_element)
        return XmlSearchPage(files=tuple(valid_files), raw_count=len(raw_files))

    def get_info(self, ident, token):
        xml = self._post("file_info", {"ident": ident, "wst": token})
        if not _is_ok(xml):
            xml = self._post(
                "file_info",
                {"ident": ident, "wst": token, "maybe_removed": "true"},
            )
            if not _is_ok(xml):
                raise WebshareError("Webshare file info rejected the request")

        _required_text(xml, "name")
        return xml

    def get_link(self, ident, token, dtype="video_stream"):
        device_uuid = self.settings.get("duuid")
        if not device_uuid:
            device_uuid = str(uuid.uuid4())
            self.settings.set("duuid", device_uuid)

        xml = self._post(
            "file_link",
            {
                "ident": ident,
                "wst": token,
                "download_type": dtype,
                "device_uuid": device_uuid,
            },
        )
        if not _is_ok(xml):
            raise WebshareError("Webshare file link rejected the request")
        return _required_text(xml, "link")
