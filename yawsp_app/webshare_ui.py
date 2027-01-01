"""Webshare Kodi presentation handlers with completion owned by ActionRunner."""

import ntpath
import os
import re

from unidecode import unidecode
from yawsp_app.diagnostics import sanitize_exception

try:
    from urllib.parse import urlencode
except ImportError:  # pragma: no cover - retained for older Kodi interpreters
    from urllib import urlencode

from yawsp_app.download_jobs import DownloadOperation, media_job_key
from yawsp_app.downloads import stream_download
from yawsp_app.metadata import apply_video_metadata
from yawsp_app.runtime import ActionResult, DirectoryResult, PlaybackResult, is_vfs_path
from yawsp_app.webshare import WebshareError
from yawsp_app.webshare_operations import (
    BROWSING_SENTINEL as _BROWSING_SENTINEL,
    CATEGORIES as _CATEGORIES,
    SORTS as _SORTS,
    SearchHistoryStore,
    WebshareOperations,
    _content_key as _shared_history_content_key,
    deduplicate_history as _shared_deduplicate_history,
    xml_dict as _to_dict,
    xml_ok as _is_ok,
)


_SEARCH_HISTORY = "search_history"


def _history_content_key(value):
    return _shared_history_content_key(value)


def _deduplicate_history(files):
    """Retain the classic mutable-dict return shape over the shared operation."""
    return list(_shared_deduplicate_history(files))


def _sizelize(value, units=None):
    units = units or ("B", "KB", "MB", "GB")
    if not value:
        return str(value or "?")
    try:
        size = float(value)
        for unit in units[:-1]:
            if size < 1024.0:
                return "{0:.0f}{1}".format(size, unit) if unit == "B" else "{0:.2f}{1}".format(size, unit)
            size /= 1024.0
        return "{0:.2f}{1}".format(size, units[-1])
    except (TypeError, ValueError):
        return str(value)


def _label(file_data):
    return "{0} ({1})".format(
        file_data["name"], _sizelize(file_data.get("size") or file_data.get("sizelized") or "?")
    )


def _url(runtime, params=None, action=None, **changes):
    values = dict(params or {})
    if action is not None:
        values["action"] = action
    for key, value in changes.items():
        if value is None:
            values.pop(key, None)
        else:
            values[key] = value
    return "{0}?{1}".format(runtime.base_url, urlencode(values))


def _listing_url(runtime, params, **changes):
    """Retain filters/paging while replacing transient listing operations."""
    state = dict(params)
    for transient in ("toqueue", "remove", "dequeue"):
        state.pop(transient, None)
    state.update(changes)
    return _url(runtime, state)


def _add_item(runtime, url, list_item, is_folder=False):
    runtime.add_item(url, list_item, is_folder)


def _valid_file_data(runtime, file_data):
    for field in ("name", "ident"):
        value = file_data.get(field)
        if not isinstance(value, str) or not value.strip():
            runtime.logger.error(
                "Skipping Webshare file row with missing or blank %s", field
            )
            return False
    return True


def _add_file(runtime, file_data, extra_commands=()):
    label = _label(file_data)
    item = runtime.list_item(label=label)
    if file_data.get("img"):
        item.setArt({"thumb": file_data["img"]})
    apply_video_metadata(item, {"title": label})
    item.setProperty("IsPlayable", "true")
    commands = [
        (
            runtime.localized(30211),
            "RunPlugin({0})".format(_url(runtime, action="info", ident=file_data["ident"])),
        ),
        (
            runtime.localized(30212),
            "RunPlugin({0})".format(_url(runtime, action="download", ident=file_data["ident"])),
        ),
    ]
    commands.extend(extra_commands)
    item.addContextMenuItems(commands)
    _add_item(
        runtime,
        _url(runtime, action="play", ident=file_data["ident"], name=file_data["name"]),
        item,
    )


def _infonize(data, key, process=str, showkey=True, prefix="", suffix="\n"):
    if key not in data:
        return ""
    value = process(data[key]) if callable(process) else str(data[key])
    label = key.capitalize() + ": " if showkey else ""
    return "{0}{1}{2}{3}".format(prefix, label, value, suffix)


def _fpsize(value):
    try:
        rounded = round(float(value), 3)
        return str(int(rounded)) if int(rounded) == rounded else str(rounded)
    except (TypeError, ValueError):
        return str(value)


def _info_text(data):
    text = ""
    text += _infonize(data, "name")
    text += _infonize(data, "size", _sizelize)
    for key in ("type", "width", "height", "format"):
        text += _infonize(data, key)
    text += _infonize(data, "fps", _fpsize)
    bitrate_size = lambda value: _sizelize(value, ("bps", "Kbps", "Mbps", "Gbps"))
    text += _infonize(data, "bitrate", bitrate_size)

    for media, title in (("video", "Video stream: "), ("audio", "Audio stream: ")):
        if media not in data or "stream" not in data[media]:
            continue
        streams = data[media]["stream"]
        streams = [streams] if isinstance(streams, dict) else streams
        for stream in streams:
            text += title
            if media == "video":
                text += _infonize(stream, "width", showkey=False, suffix="")
                text += _infonize(stream, "height", showkey=False, prefix="x", suffix="")
            text += _infonize(stream, "format", showkey=False, prefix=", ", suffix="")
            if media == "video":
                text += _infonize(stream, "fps", _fpsize, showkey=False, prefix=", ", suffix="")
            else:
                text += _infonize(stream, "channels", showkey=False, prefix=", ", suffix="")
            text += _infonize(stream, "bitrate", bitrate_size, showkey=False, prefix=", ", suffix="")
            text += "\n"
    text += _infonize(data, "removed", lambda value: "Yes" if value == "1" else "No")
    return text


def _join(folder, filename):
    if is_vfs_path(folder):
        return folder + filename if folder.endswith("/") else folder + "/" + filename
    return os.path.join(folder, filename)


def _safe_filename(value):
    return (
        isinstance(value, str)
        and bool(value.strip())
        and value not in (".", "..")
        and "\x00" not in value
        and "/" not in value
        and "\\" not in value
        and not ntpath.splitdrive(value)[0]
        and not ntpath.isabs(value)
    )


def _download_name(candidates, normalize):
    for candidate in candidates:
        if normalize and isinstance(candidate, str):
            candidate = unidecode(candidate)
        if _safe_filename(candidate):
            return candidate
    return "download"


def _destination(folder, filename):
    destination = _join(folder, filename)
    if not is_vfs_path(folder):
        base = os.path.realpath(folder)
        target = os.path.realpath(destination)
        try:
            contained = os.path.commonpath((base, target)) == base
        except ValueError:
            contained = False
        if not contained:
            raise ValueError("Download destination escapes its configured folder")
    return destination


class _CancellableResponse:
    """Delegate a streaming response while observing job cancellation per chunk."""

    def __init__(self, response, context):
        self._response = response
        self._context = context

    @property
    def headers(self):
        return self._response.headers

    def raise_for_status(self):
        self._context.raise_if_cancelled()
        return self._response.raise_for_status()

    def iter_content(self, chunk_size=1, decode_unicode=False):
        self._context.raise_if_cancelled()
        for chunk in self._response.iter_content(chunk_size, decode_unicode):
            self._context.raise_if_cancelled()
            yield chunk
        self._context.raise_if_cancelled()

    def close(self):
        return self._response.close()


class _CancellableFileOps:
    """Prevent a cancelled transfer from replacing its final destination."""

    def __init__(self, file_ops, context):
        self._file_ops = file_ops
        self._context = context

    def open_write(self, path):
        self._context.raise_if_cancelled()
        return self._file_ops.open_write(path)

    def replace(self, source, destination):
        self._context.raise_if_cancelled()
        return self._file_ops.replace(source, destination)

    def remove(self, path):
        return self._file_ops.remove(path)

    def exists(self, path):
        return self._file_ops.exists(path)


class _MediaDownloadOperation(DownloadOperation):
    def __init__(
        self,
        worker_client_factory,
        ident,
        requested_name,
        folder,
        file_ops,
        normalize,
        notify_progress,
        interval,
        notify,
        logger,
        downloading_label,
        downloaded_label,
        failed_label,
    ):
        self.worker_client_factory = worker_client_factory
        self.ident = ident
        self.requested_name = requested_name
        self.folder = folder
        self.file_ops = file_ops
        self.normalize = normalize
        self.notify_progress = notify_progress
        self.interval = interval
        self.notify = notify
        self.logger = logger
        self.downloading_label = downloading_label
        self.downloaded_label = downloaded_label
        self.failed_label = failed_label
        self.display_name = _download_name((requested_name, ident), normalize)

    def run(self, context):
        context.raise_if_cancelled()
        client = self.worker_client_factory(context.session)
        token = client.revalidate()
        if not token:
            raise WebshareError("Webshare download requires authentication")
        link = client.get_link(self.ident, token, "file_download")
        if not link:
            raise WebshareError("Webshare download returned an empty link")
        xml = client.get_info(self.ident, token)
        metadata = _to_dict(xml)
        self.display_name = _download_name(
            (metadata.get("name"), self.requested_name, self.ident),
            self.normalize,
        )
        destination = _destination(self.folder, self.display_name)
        context.rekey(media_job_key(destination))
        context.raise_if_cancelled()

        if self.notify_progress:
            self.notify("{0} {1}".format(self.downloading_label, self.display_name))

        def progress(percent, name):
            context.raise_if_cancelled()
            self.notify("{0}% - {1}".format(percent, name))

        progress.interval = self.interval
        response = context.session.get(link, stream=True, timeout=60)
        stream_download(
            _CancellableResponse(response, context),
            destination,
            self.display_name,
            _CancellableFileOps(self.file_ops, context),
            progress if self.notify_progress else None,
        )
        return self.display_name

    def succeeded(self, display_name):
        self.notify("{0} {1}".format(self.downloaded_label, display_name))

    def failed(self, error):
        sanitize_exception(error)
        self.logger.error("Webshare download failed: %s", error)
        self.notify("{0} {1}".format(self.failed_label, self.display_name))


def build_webshare_handlers(
    runtime,
    client_factory,
    download_jobs=None,
    worker_client_factory=None,
    notify=None,
):
    """Build Webshare handlers; none calls Kodi directory/playback completion."""
    client = client_factory()
    history_path = os.path.join(runtime.profile, _SEARCH_HISTORY)
    history_store = SearchHistoryStore(
        history_path, lambda: runtime.get_setting("shistory") or 20, runtime.logger
    )
    operations = WebshareOperations(client, runtime, runtime.logger)
    worker_client_factory = worker_client_factory or (lambda session: client_factory())
    notify = notify or runtime.notify

    def token_or_notify():
        token = client.revalidate()
        if not token:
            runtime.notify(runtime.localized(30101) or runtime.localized(30102))
            return None
        return token

    def store_search(what):
        history_store.remember(what)

    def remove_search(what):
        history_store.remove(what)

    def notify_api_result(xml, success_message):
        if _is_ok(xml):
            if success_message:
                runtime.notify(success_message)
            return True
        runtime.notify(runtime.localized(30107))
        return False

    def to_queue(ident, token):
        if operations.queue_file(token, ident):
            runtime.notify(runtime.localized(30105))
            return True
        runtime.notify(runtime.localized(30107))
        return False

    def search_menu():
        item = runtime.list_item(label=runtime.localized(30205))
        item.setArt({"icon": "DefaultAddSource.png"})
        _add_item(runtime, _url(runtime, action="search", what=""), item, True)

        for label_id, sort in ((30208, _SORTS[1]), (30209, _SORTS[3])):
            item = runtime.list_item(label=runtime.localized(label_id))
            item.setArt({"icon": "DefaultAddonsRecentlyUpdated.png" if sort == "recent" else "DefaultHardDisk.png"})
            _add_item(
                runtime,
                _url(runtime, action="search", what=_BROWSING_SENTINEL, sort=sort),
                item,
                True,
            )

        for search_term in history_store.load():
            item = runtime.list_item(label=search_term)
            item.setArt({"icon": "DefaultAddonsSearch.png"})
            item.addContextMenuItems(
                [
                    (
                        runtime.localized(30213),
                        "Container.Update({0})".format(
                            _url(runtime, action="search", remove=search_term)
                        ),
                    )
                ]
            )
            _add_item(
                runtime,
                _url(runtime, action="search", what=search_term, ask=1),
                item,
                True,
            )

    def present_search(params, token, what, category, sort, limit, offset):
        page = operations.search(token, what, category, sort, limit, offset)
        previous, following = page.previous, page.following
        if previous is not None:
            item = runtime.list_item(label=runtime.localized(30206))
            item.setArt({"icon": "DefaultAddonsSearch.png"})
            _add_item(
                runtime,
                _listing_url(runtime, params, offset=previous),
                item,
                True,
            )

        displayed_files = 0
        for entry in page.files:
            file_data = dict(entry.data)
            queue_url = _listing_url(runtime, params, toqueue=file_data["ident"])
            commands = [
                (
                    runtime.localized(30214),
                    "Container.Update({0})".format(queue_url),
                )
            ]
            _add_file(runtime, file_data, commands)
            displayed_files += 1

        if not displayed_files:
            item = runtime.list_item(label=runtime.localized(30440))
            item.setArt({"icon": "DefaultAddonsSearch.png"})
            _add_item(runtime, "", item)

        if following is not None:
            item = runtime.list_item(label=runtime.localized(30207))
            item.setArt({"icon": "DefaultAddonsSearch.png"})
            _add_item(
                runtime,
                _listing_url(runtime, params, offset=following),
                item,
                True,
            )

    def search(params):
        runtime.set_category(
            "{0} / {1}".format(runtime.addon_info("name"), runtime.localized(30201))
        )
        token = None

        def lazy_token():
            nonlocal token
            if token is None:
                token = token_or_notify()
            return token

        update_listing = False
        if "remove" in params:
            remove_search(params["remove"])
            update_listing = True
        if "toqueue" in params:
            token = lazy_token()
            if not token:
                return DirectoryResult(succeeded=False)
            to_queue(params["toqueue"], token)
            update_listing = True

        what = params.get("what")
        if what is None and "ask" not in params:
            what = runtime.ask("", runtime.localized(30007))
            if what is None:
                update_listing = True
            else:
                store_search(what)

        if what is not None:
            runtime.set_setting(
                "slast", _BROWSING_SENTINEL if "offset" in params else what
            )
            if "offset" in params:
                update_listing = True
            category = params.get("category", operations.default_category())
            sort = params.get("sort", operations.default_sort())
            limit = int(params.get("limit", 500))
            offset = int(params.get("offset", 0))
            token = lazy_token()
            if not token:
                return DirectoryResult(succeeded=False)
            present_search(params, token, what, category, sort, limit, offset)
        else:
            runtime.set_setting("slast", _BROWSING_SENTINEL)
            search_menu()
        return DirectoryResult(update_listing=update_listing)

    def queue(params):
        runtime.set_category(runtime.localized(30202))
        token = token_or_notify()
        if not token:
            return DirectoryResult(succeeded=False)
        update_listing = False
        if "dequeue" in params:
            if operations.dequeue_file(token, params["dequeue"]):
                runtime.notify(runtime.localized(30106))
            else:
                runtime.notify(runtime.localized(30107))
            update_listing = True

        files = operations.queue(token)
        if files is None:
            runtime.notify(runtime.localized(30107))
        else:
            for entry in files:
                file_data = dict(entry.data)
                commands = [
                    (
                        runtime.localized(30215),
                        "Container.Update({0})".format(
                            _url(runtime, action="queue", dequeue=file_data["ident"])
                        ),
                    )
                ]
                _add_file(runtime, file_data, commands)
        return DirectoryResult(update_listing=update_listing)

    def history(params):
        runtime.set_category(runtime.localized(30203))
        token = token_or_notify()
        if not token:
            return DirectoryResult(succeeded=False)
        update_listing = False
        xml = None
        if "remove" in params:
            xml = client._post("history", {"wst": token})
            ids = []
            if notify_api_result(xml, None):
                for element in xml.iter("file"):
                    download_id = (element.findtext("download_id") or "").strip()
                    if element.findtext("ident") == params["remove"] and download_id:
                        ids.append(download_id)
            if ids:
                notify_api_result(
                    client._post("clear_history", {"ids[]": ids, "wst": token}),
                    runtime.localized(30104),
                )
                xml = None
            update_listing = True
        if "toqueue" in params:
            to_queue(params["toqueue"], token)
            update_listing = True

        if xml is None:
            xml = client._post("history", {"wst": token})
        if notify_api_result(xml, None):
            files = (
                _to_dict(element, ("ended_at", "download_id", "started_at"))
                for element in xml.iter("file")
            )
            files = _deduplicate_history(
                file_data
                for file_data in files
                if _valid_file_data(runtime, file_data)
            )
            for file_data in files:
                commands = [
                    (
                        runtime.localized(30213),
                        "Container.Update({0})".format(
                            _url(runtime, action="history", remove=file_data["ident"])
                        ),
                    ),
                    (
                        runtime.localized(30214),
                        "Container.Update({0})".format(
                            _url(runtime, action="history", toqueue=file_data["ident"])
                        ),
                    ),
                ]
                _add_file(runtime, file_data, commands)
        return DirectoryResult(update_listing=update_listing)

    def settings(params):
        runtime.open_settings()
        return ActionResult()

    def info(params):
        token = token_or_notify()
        if not token:
            return ActionResult(handled=False)
        try:
            xml = client.get_info(params["ident"], token)
        except WebshareError:
            runtime.notify(runtime.localized(30107))
            return ActionResult(handled=False)
        runtime.show_text(runtime.addon_info("name"), _info_text(_to_dict(xml)))
        return ActionResult()

    def play(params):
        token = token_or_notify()
        if not token:
            return PlaybackResult(False, runtime.list_item(label=params.get("name", "")))
        try:
            link = client.get_link(params["ident"], token)
        except WebshareError:
            runtime.notify(runtime.localized(30107))
            return PlaybackResult(False, runtime.list_item(label=params.get("name", "")))
        if not link or "?error=" in link:
            runtime.notify(runtime.localized(30107))
            return PlaybackResult(False, runtime.list_item(label=params.get("name", "")))
        headers = dict(getattr(runtime.session, "headers", {}))
        headers.update({"Cookie": "wst={0}".format(token)})
        path = "{0}|{1}".format(link, urlencode(headers))
        item = runtime.list_item(label=params.get("name", ""), path=path)
        item.setProperty("mimetype", "application/octet-stream")
        return PlaybackResult(True, item)

    def download(params):
        where = runtime.get_setting("dfolder")
        file_ops = runtime.file_ops_for(where) if where else runtime.file_ops
        if not where or not file_ops.exists(where):
            runtime.notify("Set download folder!")
            runtime.open_settings()
            return ActionResult(handled=False)

        normalize = runtime.get_setting("dnormalize") == "true"
        notify_progress = runtime.get_setting("dnotify") == "true"
        try:
            interval = int(re.sub(r"[^\d]+", "", runtime.get_setting("dnevery") or "10"))
        except ValueError:
            interval = 10
        display_name = _download_name(
            (params.get("name"), params.get("ident")), normalize
        )
        destination = _destination(where, display_name)
        operation = _MediaDownloadOperation(
            worker_client_factory=worker_client_factory,
            ident=params["ident"],
            requested_name=params.get("name"),
            folder=where,
            file_ops=file_ops,
            normalize=normalize,
            notify_progress=notify_progress,
            interval=interval,
            notify=notify,
            logger=runtime.logger,
            downloading_label=runtime.localized(30302),
            downloaded_label=runtime.localized(30303),
            failed_label=runtime.localized(30304),
        )
        if download_jobs is None or not download_jobs.submit(
            media_job_key(destination), operation
        ):
            runtime.notify(
                "{0} {1}".format(runtime.localized(30437), display_name)
            )
            return ActionResult(handled=False)
        if notify_progress:
            runtime.notify("{0} {1}".format(runtime.localized(30433), display_name))
        return ActionResult()

    def menu(params):
        runtime.set_category(runtime.addon_info("name"))
        entries = (
            (runtime.localized(30201), "search", "DefaultAddonsSearch.png"),
            (runtime.localized(30202), "queue", "DefaultPlaylist.png"),
            (runtime.localized(30203), "history", "DefaultAddonsUpdates.png"),
        )
        for label, action, icon in entries:
            item = runtime.list_item(label=label)
            item.setArt({"icon": icon})
            _add_item(runtime, _url(runtime, action=action), item, True)
        item = runtime.list_item(label=runtime.localized(30204))
        item.setArt({"icon": "DefaultAddonService.png"})
        _add_item(runtime, _url(runtime, action="settings"), item)
        return DirectoryResult()

    return {
        "menu": menu,
        "search": search,
        "queue": queue,
        "history": history,
        "settings": settings,
        "info": info,
        "play": play,
        "download": download,
    }
