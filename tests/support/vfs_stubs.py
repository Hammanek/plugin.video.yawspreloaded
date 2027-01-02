"""Kodi VFS doubles with real write/close/rename/delete semantics."""

import os
import time
from urllib.parse import urlsplit


class LocalFilesystemVFS:
    """Map deterministic VFS URLs to files; os.replace mimics replacing backends."""

    def __init__(self, root, gate_destination=None, ready_path=None, release_path=None):
        self.root = root
        self.gate_destination = gate_destination
        self.ready_path = ready_path
        self.release_path = release_path
        self.gated = False

    def local_path(self, url):
        relative = urlsplit(url).path.lstrip("/")
        path = os.path.abspath(os.path.join(self.root, *relative.split("/")))
        if os.path.commonpath((self.root, path)) != os.path.abspath(self.root):
            raise ValueError("test VFS path escaped its root")
        return path

    def write(self, url, data):
        path = self.local_path(url)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "wb") as output:
            output.write(data)

    def read(self, url):
        with open(self.local_path(url), "rb") as source:
            return source.read()

    def exists(self, url):
        present = os.path.exists(self.local_path(url))
        if not self.gated and url == self.gate_destination:
            self.gated = True
            with open(self.ready_path, "w") as output:
                output.write("ready")
            deadline = time.monotonic() + 20
            while not os.path.exists(self.release_path) and time.monotonic() < deadline:
                time.sleep(0.01)
            if not os.path.exists(self.release_path):
                raise RuntimeError("test VFS release gate timed out")
        return present

    def rename(self, source, destination):
        os.replace(self.local_path(source), self.local_path(destination))
        return True


class RecordingVFS:
    def __init__(self, folders=()):
        self.files = {}
        self.folders = set(folders)
        self.open_files = []
        self.renames = []
        self.deleted = []
        self.fail_writes = False
        self.fail_renames = False

    def exists(self, path):
        return path in self.folders or path in self.files

    def File(self, path, mode="r"):
        output = VFSFile(self, path)
        self.open_files.append(output)
        return output

    def rename(self, source, destination):
        self.renames.append((source, destination))
        if self.fail_renames or source not in self.files:
            return False
        self.files[destination] = self.files.pop(source)
        return True

    def delete(self, path):
        self.deleted.append(path)
        if path not in self.files:
            return False
        del self.files[path]
        return True


class VFSFile:
    def __init__(self, vfs, path):
        self.vfs = vfs
        self.path = path
        self.closed = False
        self.writes = []
        self.vfs.files.setdefault(path, b"")

    def write(self, data):
        self.writes.append(bytes(data))
        if self.vfs.fail_writes:
            return False
        self.vfs.files[self.path] += bytes(data)
        return True

    def close(self):
        self.closed = True
