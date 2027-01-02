"""Detached Webshare listing and mutation operations shared by both UIs."""
from collections.abc import Mapping
from contextlib import contextmanager
from dataclasses import dataclass
import json
import tempfile
import os
from types import MappingProxyType

from yawsp_app.search import matches_filename, page_offsets, parse_query


CATEGORIES = ("", "video", "images", "audio", "archives", "docs", "adult")
SORTS = ("", "recent", "rating", "largest", "smallest")
BROWSING_SENTINEL = "%#NONE#%"
_HISTORY_LIST = object()
_HISTORY_TUPLE = object()
_HISTORY_SET = object()
_HISTORY_FROZENSET = object()


def xml_ok(response):
    status = response.find("status")
    if status is None or status.text is None or not status.text.strip():
        from yawsp_app.webshare import WebshareError
        raise WebshareError("Webshare response is missing required <status>")
    return status.text == "OK"


def xml_dict(xml, skip=()):
    result = {}
    for element in xml:
        if element.tag in skip:
            continue
        value = element.text if len(list(element)) == 0 else xml_dict(element, skip)
        if element.tag in result:
            if isinstance(result[element.tag], list):
                result[element.tag].append(value)
            else:
                result[element.tag] = [result[element.tag], value]
        else:
            result[element.tag] = value
    return result


def _content_key(value):
    if isinstance(value, Mapping):
        return frozenset((_content_key(key), _content_key(item)) for key, item in value.items())
    if isinstance(value, list):
        return (_HISTORY_LIST, tuple(map(_content_key, value)))
    if isinstance(value, tuple):
        return (_HISTORY_TUPLE, tuple(map(_content_key, value)))
    if isinstance(value, set):
        return (_HISTORY_SET, frozenset(map(_content_key, value)))
    if isinstance(value, frozenset):
        return (_HISTORY_FROZENSET, frozenset(map(_content_key, value)))
    return value


def deduplicate_history(values):
    seen = set()
    result = []
    for value in values:
        key = _content_key(value.data if isinstance(value, FileEntry) else value)
        if key not in seen:
            seen.add(key)
            result.append(value)
    return tuple(result)


@dataclass(frozen=True)
class FileEntry:
    ident: str
    name: str
    size: str
    image: str
    download_id: str
    data: object


@dataclass(frozen=True)
class SearchResult:
    files: tuple
    raw_count: int
    previous: object
    following: object

    @property
    def visible_empty(self):
        return not self.files


class SearchHistoryStore:
    def __init__(self, path, size, logger):
        self.path = path
        self.size = size
        self.logger = logger

    def _load_values(self):
        if not os.path.exists(self.path):
            return []
        with open(self.path, "r", encoding="utf-8") as source:
            value = json.load(source)
        if not isinstance(value, list):
            raise ValueError("Webshare search history root is not a list")
        return [item for item in value if isinstance(item, str) and item.strip()]

    def load(self):
        try:
            return self._load_values()
        except (OSError, UnicodeError, ValueError):
            self.logger.exception("Cannot load Webshare search history")
            return []

    @contextmanager
    def _mutation_lock(self):
        from yawsp_app.tmdb_service_store import _new_lock, _process_lock

        directory = os.path.dirname(self.path)
        if directory:
            os.makedirs(directory, exist_ok=True)
        process_lock = _process_lock(self.path + ".lock")
        with process_lock:
            lock = _new_lock(self.path + ".lock")
            lock.acquire()
            try:
                yield
            finally:
                lock.release()

    def _save(self, values):
        if not isinstance(values, list):
            self.logger.error("Cannot save non-list Webshare search history")
            return False
        descriptor = None
        temporary_path = None
        try:
            serialized = json.dumps(values)
            directory = os.path.dirname(self.path)
            if directory:
                os.makedirs(directory, exist_ok=True)
            descriptor, temporary_path = tempfile.mkstemp(
                prefix=".search_history.", suffix=".tmp", dir=directory or "."
            )
            with os.fdopen(descriptor, "w", encoding="utf-8") as output:
                descriptor = None
                output.write(serialized)
                output.flush()
                os.fsync(output.fileno())
            os.replace(temporary_path, self.path)
            temporary_path = None
            return True
        except (OSError, TypeError, ValueError):
            self.logger.exception("Cannot save Webshare search history")
            return False
        finally:
            if descriptor is not None:
                os.close(descriptor)
            if temporary_path is not None:
                try:
                    os.remove(temporary_path)
                except OSError:
                    pass

    def remember(self, value):
        if not value:
            return True
        try:
            with self._mutation_lock():
                values = self._load_values()
                if value in values:
                    values.remove(value)
                values.insert(0, value)
                return self._save(values[:int(self.size() or 20)])
        except (OSError, UnicodeError, ValueError):
            self.logger.exception("Cannot update Webshare search history")
            return False

    def remove(self, value):
        if not value:
            return True
        try:
            with self._mutation_lock():
                values = self._load_values()
                if value in values:
                    values.remove(value)
                    return self._save(values)
                return True
        except (OSError, UnicodeError, ValueError):
            self.logger.exception("Cannot update Webshare search history")
            return False


class WebshareOperations:
    def __init__(self, client, settings, logger):
        self.client = client
        self.settings = settings
        self.logger = logger

    def _setting(self, key):
        getter = getattr(self.settings, "get_setting", None) or self.settings.get
        return getter(key)

    def default_category(self):
        return CATEGORIES[int(self._setting("scategory") or 0)]

    def default_sort(self):
        return SORTS[int(self._setting("ssort") or 0)]

    def _entry(self, element, history=False):
        data = xml_dict(element, ("ended_at", "download_id", "started_at") if history else ())
        download_id = (element.findtext("download_id") or "").strip()
        ident, name = data.get("ident"), data.get("name")
        if not isinstance(ident, str) or not ident.strip() or not isinstance(name, str) or not name.strip():
            self.logger.error("Skipping Webshare file row with missing or blank identity")
            return None
        return FileEntry(
            ident=ident, name=name, size=data.get("size") or data.get("sizelized") or "", image=data.get("img") or "",
            download_id=download_id, data=MappingProxyType(data),
        )

    def search(self, token, what, category=None, sort=None, limit=500, offset=0):
        query = parse_query(what)
        page = self.client.search(
            token, query, self.default_category() if category is None else category,
            self.default_sort() if sort is None else sort, limit, offset,
        )
        files = []
        for element in page.files:
            entry = self._entry(element)
            if entry is not None and matches_filename(query, entry.name):
                files.append(entry)
        previous, following = page_offsets(offset, limit, page.raw_count)
        return SearchResult(tuple(files), page.raw_count, previous, following)

    def queue(self, token):
        response = self.client._post("queue", {"wst": token})
        if not xml_ok(response):
            return None
        return tuple(entry for entry in (self._entry(item) for item in response.iter("file")) if entry)

    def history(self, token):
        response = self.client._post("history", {"wst": token})
        if not xml_ok(response):
            return None
        return deduplicate_history(entry for entry in (self._entry(item, True) for item in response.iter("file")) if entry)

    def queue_file(self, token, ident):
        return xml_ok(self.client._post("queue_file", {"ident": ident, "wst": token}))

    def dequeue_file(self, token, ident):
        return xml_ok(self.client._post("dequeue_file", {"ident": ident, "wst": token}))

    def remove_history(self, token, ident):
        response = self.client._post("history", {"wst": token})
        if not xml_ok(response):
            return False
        ids = []
        for element in response.iter("file"):
            download_id = (element.findtext("download_id") or "").strip()
            if element.findtext("ident") == ident and download_id:
                ids.append(download_id)
        if not ids:
            return False
        return xml_ok(self.client._post("clear_history", {"ids[]": ids, "wst": token}))
