"""Authenticated SMB configuration and recursive Kodi VFS scanning."""

from dataclasses import dataclass, field
import hashlib
import posixpath
from urllib.parse import quote, unquote, urlsplit, urlunsplit

from yawsp_app.local_media import parse_media_path


_VIDEO_EXTENSIONS = frozenset((
    ".mkv", ".mp4", ".avi", ".m4v", ".mov", ".wmv", ".mpg", ".mpeg",
    ".ts", ".m2ts", ".webm",
))


class LocalSourceError(Exception):
    """The configured source could not be read without exposing credentials."""


class LocalScanAborted(LocalSourceError):
    """The current scan was cancelled by Kodi or its owning UI."""


@dataclass(frozen=True)
class LocalSource:
    root: str
    username: str = field(default="", repr=False)
    password: str = field(default="", repr=False)

    @property
    def source_id(self):
        return hashlib.sha256(self.root.encode("utf-8")).hexdigest()

    @property
    def authenticated_root(self):
        if not self.username and not self.password:
            return self.root
        userinfo = quote(self.username, safe="") + ":" + quote(self.password, safe="") + "@"
        return "smb://" + userinfo + self.root[len("smb://"):]

    def file_id(self, relative_path):
        relative_path = _relative_path(relative_path)
        return self.source_id + ":" + quote(relative_path, safe="")

    def relative_path(self, file_id):
        if not isinstance(file_id, str) or not file_id.startswith(self.source_id + ":"):
            raise ValueError("Local file identity belongs to another source")
        return _relative_path(unquote(file_id[len(self.source_id) + 1:]))


@dataclass(frozen=True)
class LocalFile:
    relative_path: str
    parsed: object


@dataclass(frozen=True)
class ScanResult:
    files: tuple
    complete_directories: tuple
    incomplete: bool


def _relative_path(value):
    if not isinstance(value, str) or not value or "\0" in value:
        raise ValueError("Local file identity has an invalid relative path")
    value = value.replace("\\", "/")
    if value.startswith("/") or urlsplit(value).scheme:
        raise ValueError("Local file identity must be relative")
    normalized = posixpath.normpath(value)
    if normalized in ("", ".", "..") or normalized.startswith("../"):
        raise ValueError("Local file identity escapes its source")
    if normalized != value.rstrip("/"):
        raise ValueError("Local file identity is not normalized")
    return normalized


def configure_local_source(path, username, password):
    if not isinstance(path, str) or not path.strip():
        return None
    raw = path.strip()
    if raw.startswith("\\\\"):
        raw = "smb://" + raw[2:].replace("\\", "/")
    try:
        parts = urlsplit(raw)
    except ValueError:
        raise ValueError("server") from None
    if parts.scheme.lower() != "smb":
        raise ValueError("scheme")
    host = parts.netloc.rpartition("@")[2]
    if not host or not parts.hostname:
        raise ValueError("server")
    if not parts.path.strip("/"):
        raise ValueError("share")
    if parts.query:
        raise ValueError("query")
    if parts.fragment:
        raise ValueError("fragment")
    if not username and not password:
        username = unquote(parts.username or "")
        password = unquote(parts.password or "")
    root = urlunsplit(("smb", host, parts.path.rstrip("/"), "", ""))
    return LocalSource(root, username or "", password or "")


def _join_url(directory, name):
    name = name.rstrip("/")
    if not name or "/" in name or "\\" in name or "\0" in name:
        raise ValueError("Invalid VFS entry")
    return directory.rstrip("/") + "/" + name


def _visit_key(url):
    parts = urlsplit(url)
    path = posixpath.normpath(parts.path)
    normalized = urlunsplit((parts.scheme, parts.netloc, path, "", ""))
    return normalized.rstrip("/").casefold()


def _listdir(vfs, path):
    try:
        directories, files = vfs.listdir(path)
    except Exception as error:
        raise LocalSourceError("SMB directory could not be listed") from error
    if directories or files:
        return directories, files
    try:
        if not vfs.exists(path):
            raise OSError("VFS path does not exist")
        vfs.stat(path)
    except Exception as error:
        raise LocalSourceError("SMB directory status is ambiguous") from error
    return directories, files


def scan_vfs(vfs, source, current_year, abort=None):
    files = []
    complete_directories = []
    incomplete = False
    visited = set()

    def walk(relative_directory):
        nonlocal incomplete
        if abort is not None and abort():
            raise LocalScanAborted("Local library scan was cancelled")
        directory = source.authenticated_root if not relative_directory else source.authenticated_root + "/" + relative_directory
        key = _visit_key(directory)
        if key in visited:
            return
        visited.add(key)
        try:
            directories, names = _listdir(vfs, directory)
        except LocalSourceError:
            if not relative_directory:
                raise
            incomplete = True
            return
        complete_directories.append(relative_directory)
        for name in sorted(names, key=lambda item: item.casefold()):
            try:
                relative_path = relative_directory + "/" + name if relative_directory else name
                _relative_path(relative_path)
            except ValueError:
                continue
            if posixpath.splitext(name)[1].lower() not in _VIDEO_EXTENSIONS:
                continue
            files.append(LocalFile(relative_path, parse_media_path(relative_path, current_year)))
        for name in sorted(directories, key=lambda item: item.casefold()):
            try:
                child = relative_directory + "/" + name.rstrip("/") if relative_directory else name.rstrip("/")
                _relative_path(child)
                _join_url(directory, name)
            except ValueError:
                continue
            walk(child)

    walk("")
    return ScanResult(
        tuple(sorted(files, key=lambda entry: entry.relative_path.casefold())),
        tuple(sorted(complete_directories, key=lambda value: (value.count("/"), value.casefold()))),
        incomplete,
    )
