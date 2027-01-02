import json
import logging
import os
import subprocess
import sys
import tempfile
import threading
import time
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
    def test_independent_stores_reload_before_replacing_history(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            first = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            second = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            first.remember("A")
            loaded = threading.Event()
            release = threading.Event()
            original_load = first._load_values
            gated = [True]

            def gated_load():
                value = original_load()
                if gated.pop() if gated else False:
                    loaded.set()
                    self.assertTrue(release.wait(5))
                return value

            first._load_values = gated_load
            worker = threading.Thread(target=first.remember, args=("first",))
            other = threading.Thread(target=second.remember, args=("second",))
            worker.start()
            self.assertTrue(loaded.wait(2))
            other.start()
            release.set()
            worker.join(2)
            other.join(2)
            self.assertFalse(worker.is_alive())
            self.assertFalse(other.is_alive())
            self.assertEqual({"first", "second", "A"}, set(first.load()))

    def test_malformed_history_is_not_replaced_by_a_mutation_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "wb") as output:
                output.write(b"not valid json")
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            store.remember("new")
            with open(path, "rb") as source:
                self.assertEqual(b"not valid json", source.read())

    def test_non_list_history_is_not_replaced_by_a_mutation_fallback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            with open(path, "wb") as output:
                output.write(b'{"history": ["A"]}')
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            store.remember("new")
            with open(path, "rb") as source:
                self.assertEqual(b'{"history": ["A"]}', source.read())

    def test_child_process_mutations_retain_additions_and_removals(self):
        script = r'''
import logging
import os
import sys
import time
from yawsp_app.webshare_operations import SearchHistoryStore
store = SearchHistoryStore(sys.argv[1], lambda: 20, logging.getLogger("test"))
original_load = store._load_values
first = [True]
def gated_load():
    value = original_load()
    if first.pop() if first else False:
        with open(sys.argv[4], "w") as output:
            output.write("ready")
        deadline = time.monotonic() + 10
        while not os.path.exists(sys.argv[5]) and time.monotonic() < deadline:
            time.sleep(0.01)
        if not os.path.exists(sys.argv[5]):
            raise RuntimeError("parent release missing")
    return value
store._load_values = gated_load
if sys.argv[2] == "remember":
    store.remember(sys.argv[3])
else:
    store.remove(sys.argv[3])
'''
        for actions, expected in (
            ((("remember", "B"), ("remember", "C")), {"A", "B", "C"}),
            ((("remember", "B"), ("remove", "A")), {"B"}),
        ):
            with self.subTest(actions=actions), tempfile.TemporaryDirectory() as directory:
                path = os.path.join(directory, "search_history")
                with open(path, "w", encoding="utf-8") as output:
                    json.dump(["A"], output)
                children = []
                for index, (operation, value) in enumerate(actions):
                    ready = os.path.join(directory, "ready-{0}".format(index))
                    release = os.path.join(directory, "release-{0}".format(index))
                    process = subprocess.Popen(
                        [sys.executable, "-c", script, path, operation, value, ready, release],
                        cwd=os.getcwd(), stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
                    )
                    children.append((process, ready, release))
                try:
                    pending = list(children)
                    deadline = time.monotonic() + 15
                    while pending and time.monotonic() < deadline:
                        for child in list(pending):
                            process, ready, release = child
                            if os.path.exists(ready):
                                with open(release, "w") as output:
                                    output.write("go")
                                pending.remove(child)
                                break
                            if process.poll() is not None:
                                self.fail(process.stderr.read().decode("utf-8", "replace"))
                        else:
                            time.sleep(0.01)
                    self.assertFalse(pending, "children did not acquire and release their turns")
                    for process, unused_ready, unused_release in children:
                        result = process.wait(10)
                        error = process.stderr.read().decode("utf-8", "replace") if result else ""
                        self.assertEqual(0, result, error)
                    self.assertEqual(expected, set(SearchHistoryStore(path, lambda: 20, logging.getLogger("test")).load()))
                finally:
                    for process, unused_ready, release in children:
                        if not os.path.exists(release):
                            with open(release, "w") as output:
                                output.write("go")
                        if process.poll() is None:
                            process.kill()
                        process.wait()
                        process.stderr.close()

    def test_unlock_failure_does_not_strand_process_lock_or_later_mutation(self):
        from yawsp_app.tmdb_service_store import _new_lock

        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            store.remember("A")
            original_factory = _new_lock

            def failing_unlock(lock_path):
                lock = original_factory(lock_path)
                release = lock.release

                def release_then_fail():
                    release()
                    raise OSError("synthetic history unlock failure")

                lock.release = release_then_fail
                return lock

            with mock.patch("yawsp_app.tmdb_service_store._new_lock", side_effect=failing_unlock):
                store.remember("B")
            independent = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            worker = threading.Thread(target=independent.remember, args=("C",), daemon=True)
            worker.start()
            worker.join(2)
            self.assertFalse(worker.is_alive())
            self.assertEqual(["C", "B", "A"], independent.load())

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

    def test_failed_remember_and_remove_return_false_and_persist_original_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            self.assertTrue(store._save(["Remove", "Keep"]))
            with open(path, "rb") as source:
                original = source.read()
            with mock.patch.object(store, "_save", return_value=False) as save:
                results = (store.remember("Added"), store.remove("Remove"))
            self.assertEqual((False, False), results)
            self.assertEqual(2, save.call_count)
            with open(path, "rb") as source:
                self.assertEqual(original, source.read())
            self.assertEqual(["Remove", "Keep"], store.load())

    def test_successful_and_already_absent_mutations_return_true_without_extra_save(self):
        with tempfile.TemporaryDirectory() as directory:
            path = os.path.join(directory, "search_history")
            store = SearchHistoryStore(path, lambda: 20, logging.getLogger("test"))
            results = (store.remember("A"), store.remove("A"))
            with mock.patch.object(store, "_save", wraps=store._save) as save:
                absent = store.remove("A")
            self.assertEqual((True, True, True), results + (absent,))
            save.assert_not_called()
            self.assertEqual([], store.load())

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
