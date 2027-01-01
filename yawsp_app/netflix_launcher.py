"""Opt-in Netflix launcher and process-scoped GUI reentry protection."""

from contextlib import contextmanager
import ntpath
import os
import posixpath
import re
import uuid

from yawsp_app.runtime import DirectoryResult


LIFECYCLE_PROPERTY = "yawspreloaded.netflix.lifecycle"
PENDING_TIMEOUT_MS = 15000
NETFLIX_WINDOW_ID = 13000
_SCRIPT_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")
_ACTIVATION_ID = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


def netflix_requested(runtime):
    return runtime.get_setting("ui_mode") in ("netflix", "1")


def should_use_netflix(runtime, params):
    params = params or {}
    return "action" not in params and netflix_requested(runtime)


def next_lifecycle_action(value, now_ms):
    if value is None or value == "":
        return "launch"
    if value == "running" or value.startswith("running:"):
        return "restore"
    if isinstance(value, str) and value.startswith("pending:"):
        parts = value.split(":", 2)
        if len(parts) < 2:
            return "consume"
        raw_timestamp = parts[1]
        if raw_timestamp.isdigit():
            if now_ms - int(raw_timestamp) < PENDING_TIMEOUT_MS:
                return "wait"
            return "launch"
    if value == "exited":
        return "launch"
    return "consume"


def launch_command(addon_path, script_name="netflix_home.py", activation_id=None):
    if not isinstance(script_name, str) or not _SCRIPT_NAME.fullmatch(script_name):
        raise ValueError("Netflix launcher accepts a local script basename only")
    addon_path = os.fspath(addon_path)
    path_module = ntpath if "\\" in addon_path else posixpath
    path = path_module.join(addon_path, script_name)
    if activation_id is not None:
        if not isinstance(activation_id, str) or not _ACTIVATION_ID.fullmatch(activation_id):
            raise ValueError("Netflix activation identity must be a safe local token")
        return 'RunScript("{0}",{1})'.format(path, activation_id)
    return 'RunScript("{0}")'.format(path)


@contextmanager
def netflix_lifecycle_lock(profile):
    """Serialize only lifecycle read/write state, never GUI or remote work."""
    from yawsp_app.tmdb_service_store import (
        _ensure_directory,
        _new_lock,
        _process_lock,
    )

    _ensure_directory(profile)
    path = os.path.join(profile, "netflix_ui_lifecycle.lock")
    process_lock = _process_lock(path)
    with process_lock:
        lock = _new_lock(path)
        lock.acquire()
        try:
            yield
        finally:
            lock.release()


def build_netflix_root(runtime, lock_factory=None, activation_id=None):
    now_ms = int(runtime.clock() * 1000)
    lock = (
        lock_factory()
        if lock_factory is not None
        else netflix_lifecycle_lock(runtime.profile)
    )
    with lock:
        action = next_lifecycle_action(
            runtime.get_window_property(LIFECYCLE_PROPERTY), now_ms
        )
        if action == "launch":
            if activation_id is None:
                activation_id = uuid.uuid4().hex
            launch_command(runtime.addon_info("path"), activation_id=activation_id)
            runtime.set_window_property(
                LIFECYCLE_PROPERTY, "pending:{0}:{1}".format(now_ms, activation_id)
            )
        elif action == "consume":
            runtime.set_window_property(LIFECYCLE_PROPERTY, "")

    if action == "launch":
        def post_complete():
            runtime.execute_builtin(launch_command(runtime.addon_info("path"), activation_id=activation_id))

        return DirectoryResult(cache_to_disc=False, post_complete=post_complete)
    if action == "restore":
        def post_complete():
            runtime.execute_builtin("ActivateWindow({0})".format(NETFLIX_WINDOW_ID))

        return DirectoryResult(cache_to_disc=False, post_complete=post_complete)
    if action == "wait":
        return DirectoryResult(cache_to_disc=False)

    runtime.add_item(
        "", runtime.list_item(label=runtime.localized(30449)), False
    )
    return DirectoryResult(cache_to_disc=True)
