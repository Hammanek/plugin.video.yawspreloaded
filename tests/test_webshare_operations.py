import json
import logging
import os
import tempfile
import unittest
from unittest import mock
from xml.etree import ElementTree as ET

from yawsp_app.webshare import XmlSearchPage
from yawsp_app.webshare_operations import SearchHistoryStore, WebshareOperations


def xml(status="OK", body=""):
    return ET.fromstring("<response><status>{0}</status>{1}</response>".format(status, body))


class Client:
    def __init__(self):
        self.search_calls = []
        self.api_calls = []
        self.files = [ET.fromstring("<file><ident>a</ident><name>Příliš žluťoučký kůň.mkv</name><size>2048</size></file>")]
        self.raw_count = 501
        self.responses = {}

    def search(self, token, query, category, sort, limit, offset):
        self.search_calls.append((token, query, category, sort, limit, offset))
        return XmlSearchPage(tuple(self.files), self.raw_count)

    def _post(self, endpoint, data):
        self.api_calls.append((endpoint, data))
        responses = self.responses.get(endpoint, [xml()])
        return responses.pop(0)


class Settings:
    def __init__(self):
        self.values = {"scategory": "1", "ssort": "3", "shistory": "2"}

    def get(self, key):
        return self.values.get(key, "")


class SharedOperationTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.addCleanup(self.tempdir.cleanup)
        self.client = Client()
        self.operations = WebshareOperations(self.client, Settings(), logging.getLogger("test"))

    def test_defaults_unicode_filter_raw_paging_and_detached_values(self):
        page = self.operations.search("secret", "prilis zlutoucky kun")
        self.assertEqual(self.client.search_calls[0][2:], ("video", "largest", 500, 0))
        self.assertEqual(self.client.search_calls[0][1].api_text, "prilis zlutoucky kun")
        self.assertEqual(page.raw_count, 501)
        self.assertEqual((page.previous, page.following), (None, 500))
        self.assertEqual(len(page.files), 1)
        self.assertEqual(page.files[0].ident, "a")
        self.assertNotIn("secret", repr(page))
        next_page = self.operations.search("secret", "", offset=500)
        self.assertEqual((next_page.previous, next_page.following), (0, 1000))
        self.assertTrue(next_page.visible_empty)

    def test_invalid_and_filtered_rows_do_not_falsify_raw_count(self):
        self.client.files = [
            ET.fromstring("<file><ident></ident><name></name></file>"),
            ET.fromstring("<file><ident>a</ident><name>Nesouhlasí.mkv</name></file>"),
        ]
        self.client.raw_count = 2
        page = self.operations.search("token", "kun")
        self.assertEqual((page.raw_count, page.files), (2, ()))
        self.assertTrue(page.visible_empty)

    def test_queue_and_history_preserve_content_dedupe_and_download_ids(self):
        duplicate = "<file><ident>a</ident><name>A.mkv</name><download_id>91</download_id><ended_at>today</ended_at></file>"
        same_identity_different_content = duplicate.replace("A.mkv", "B.mkv")
        self.client.responses["history"] = [xml(body=duplicate + same_identity_different_content)]
        rows = self.operations.history("token")
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[0].download_id, "91")
        self.assertNotIn("ended_at", rows[0].data)
        self.client.responses["history"] = [xml(body=duplicate + same_identity_different_content)]
        self.client.responses["clear_history"] = [xml()]
        self.assertTrue(self.operations.remove_history("token", "a"))
        self.assertEqual(self.client.api_calls[-1][1]["ids[]"], ["91", "91"])

    def test_mutations_report_real_api_failure(self):
        self.client.responses["queue_file"] = [xml("ERROR")]
        self.assertFalse(self.operations.queue_file("token", "a"))
        self.assertTrue(self.operations.dequeue_file("token", "a"))
        self.client.responses["history"] = [xml()]
        self.assertFalse(self.operations.remove_history("token", "missing"))
        self.assertFalse(any(endpoint == "clear_history" for endpoint, _ in self.client.api_calls))


class SearchHistoryTests(unittest.TestCase):
    def test_mixed_history_values_are_filtered_and_failed_save_preserves_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "w", encoding="utf-8") as output:
                json.dump(["Movie", None, 4, "", "  ", "Next"], output)
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            self.assertEqual(store.load(), ["Movie", "Next"])

            with mock.patch("os.fdopen", side_effect=OSError("synthetic disk full")):
                self.assertFalse(store._save(["Changed"]))
            self.assertEqual(store.load(), ["Movie", "Next"])

    def test_history_size_unicode_and_remove(self):
        with tempfile.TemporaryDirectory() as directory:
            store = SearchHistoryStore(os.path.join(directory, "search_history"), lambda: 2, logging.getLogger("test"))
            store.remember("Příliš")
            store.remember("žluťoučký")
            store.remember("kůň")
            self.assertEqual(store.load(), ["kůň", "žluťoučký"])
            store.remove("žluťoučký")
            self.assertEqual(store.load(), ["kůň"])
            store._save(None)
            self.assertEqual(store.load(), ["kůň"])


if __name__ == "__main__":
    unittest.main()
