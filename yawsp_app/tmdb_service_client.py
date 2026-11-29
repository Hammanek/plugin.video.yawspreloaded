"""Nonblocking submissions and abort-aware interactive TMDB service waits."""

import copy
import hashlib
import logging
import re
import secrets
import threading
import time
from typing import NamedTuple

from yawsp_app import tmdb_service_protocol as protocol
from yawsp_app.tmdb_youtube import valid_youtube_id
from yawsp_app.tmdb import (
    ShowRepository,
    TMDBAbortError,
    TMDBError,
    TMDBServiceBackpressuredError,
    TMDBServiceResultExpiredError,
    TMDBServiceShuttingDownError,
    TMDBServiceUnavailableError,
    TrailerLookup,
    TrailerRepository,
)


_LOGGER = logging.getLogger(__name__)
_WAIT_SLICE = 0.05
_IDENTIFIER = re.compile(r"^[0-9a-f]{32}$")
_INTERACTIVE_OPERATIONS = frozenset(
    (
        "watchlist.refresh",
        "watchlist.watched",
        "discovery.catalog",
        "details.seasons",
        "details.episodes",
        "identity.invalidate",
    )
)
_ERRORS = {
    "FAILED": (TMDBError, "TMDB operation failed"),
    "ABORTED": (TMDBAbortError, "TMDB operation aborted"),
    "UNAVAILABLE": (TMDBServiceUnavailableError, "TMDB service unavailable"),
    "BACKPRESSURED": (TMDBServiceBackpressuredError, "TMDB service backpressured"),
    "SHUTTING_DOWN": (
        TMDBServiceShuttingDownError,
        "TMDB service shutting down",
    ),
    "RESULT_EXPIRED": (
        TMDBServiceResultExpiredError,
        "TMDB service result expired",
    ),
}


class _EmptyCache:
    def load(self):
        return {}

    def save(self, _mapping):  # pragma: no cover - read-only repositories never call it
        raise protocol.ProtocolError("parent metadata cache is read-only")

    def save_merged(self, _updates, prefer_update=None):
        raise protocol.ProtocolError("parent metadata cache is read-only")


class PendingRead(NamedTuple):
    """Literal ownership of one service job/waiter registration."""

    job_id: str
    waiter_id: str
    state: str


class DecodedRead(NamedTuple):
    """A detached terminal value or its protocol-sanitized error document."""

    job_id: str
    outcome: str
    value: object
    error: object


class TMDBServiceClient:
    """A parent invocation's read-only cache adapter and service waiter set."""

    def __init__(
        self,
        store,
        settings,
        trailer_cache,
        show_cache,
        locale_mapper,
        snapshot_store=None,
        clock=time.time,
        abort=None,
        wait_for_abort=None,
        logger=None,
        id_factory=None,
    ):
        self.store = store
        self.settings = settings
        self.trailer_cache = trailer_cache
        self.show_cache = show_cache
        self.snapshot_store = snapshot_store
        self.locale_mapper = locale_mapper
        self.clock = clock
        self.abort = abort or (lambda: False)
        self.wait_for_abort = wait_for_abort
        self.logger = logger or _LOGGER
        self._id_factory = id_factory or secrets.token_hex
        self._lock = threading.RLock()
        self._waiters = {}
        self._closed = False
        self._trailer_repository = None
        self._show_repository = None
        self._trailer_reader = TrailerRepository(
            None,
            trailer_cache if trailer_cache is not None else _EmptyCache(),
            clock=clock,
            logger=self.logger,
            _read_only=True,
        )
        self._show_reader = ShowRepository(
            None,
            show_cache if show_cache is not None else _EmptyCache(),
            clock=clock,
            logger=self.logger,
            _read_only=True,
        )

    @staticmethod
    def _raise_code(code):
        try:
            error_type, message = _ERRORS[code]
        except (KeyError, TypeError) as error:
            raise protocol.ProtocolError("unknown TMDB service error code") from error
        raise error_type(message)

    def _store_call(self, operation, *args):
        try:
            return operation(*args)
        except OSError:
            # Store I/O details are not protocol messages and never authorize a
            # parent transport or closure fallback.
            raise TMDBServiceUnavailableError("TMDB service unavailable") from None

    @staticmethod
    def _row_job(row, request):
        if type(row) is not dict:
            raise protocol.ProtocolError("service admission row must be an object")
        status = row.get("status")
        if status == "backpressured":
            if set(row) != {"status", "request", "code"}:
                raise protocol.ProtocolError("invalid rejected service admission")
            TMDBServiceClient._raise_code(row["code"])
        if status not in ("accepted", "joined"):
            raise protocol.ProtocolError("unknown service admission status")
        expected = {"status", "job_id", "request"}
        if status == "accepted":
            expected.add("reservation")
        if set(row) != expected:
            raise protocol.ProtocolError("invalid accepted service admission")
        job_id = row["job_id"]
        if type(job_id) is not str or _IDENTIFIER.fullmatch(job_id) is None:
            raise protocol.ProtocolError("service returned a noncanonical job ID")
        returned_request = protocol.validate_job(row["request"])
        if returned_request != request:
            raise protocol.ProtocolError("service admission returned another request")
        if status == "accepted" and type(row["reservation"]) is not bool:
            raise protocol.ProtocolError("accepted reservation must be boolean")
        return job_id

    def _new_waiter_id(self):
        with self._lock:
            for _attempt in range(128):
                waiter_id = self._id_factory(16)
                if (
                    type(waiter_id) is str
                    and _IDENTIFIER.fullmatch(waiter_id) is not None
                    and waiter_id not in self._waiters
                ):
                    return waiter_id
            raise protocol.ProtocolError("could not allocate a unique waiter ID")

    def _register(self, request):
        with self._lock:
            if self._closed:
                raise TMDBAbortError("TMDB operation aborted")
            waiter_id = self._new_waiter_id()
            self._waiters[waiter_id] = {
                "job_id": None,
                "acknowledged": False,
                "joining": True,
                "store_registered": True,
                "pending": None,
                "authoritative_read_required": True,
                "terminal_consumed": False,
                "polling": False,
                "acknowledging": False,
            }
        try:
            row = self._store_call(self.store.join, request, waiter_id)
            job_id = self._row_job(row, request)
        except BaseException:
            with self._lock:
                self._waiters[waiter_id]["joining"] = False
            try:
                # A committed join may be followed by a validation error or any
                # BaseException. Reconcile by waiter ID without losing the first
                # exception or inventing a replacement request.
                self._acknowledge(waiter_id)
            except BaseException:
                self.logger.warning(
                    "Unable to reconcile TMDB service waiter", exc_info=True
                )
            raise
        with self._lock:
            self._waiters[waiter_id]["job_id"] = job_id
            self._waiters[waiter_id]["joining"] = False
            closed = self._closed
        if closed:
            self._acknowledge(waiter_id)
            raise TMDBAbortError("TMDB operation aborted")
        return job_id, waiter_id

    @staticmethod
    def _read_request(operation, arguments):
        if type(operation) is dict:
            if arguments is not None:
                raise protocol.ProtocolError(
                    "a complete service request cannot have separate arguments"
                )
            return protocol.validate_job(operation)
        if type(operation) is not str or type(arguments) is not dict:
            raise protocol.ProtocolError("read requires an operation and argument object")
        if "params" in arguments:
            document = copy.deepcopy(arguments)
            if "operation" in document and document["operation"] != operation:
                raise protocol.ProtocolError("read operation disagrees with its request")
            document["operation"] = operation
            return protocol.validate_job(document)
        arguments = copy.deepcopy(arguments)
        try:
            if operation == "metadata.trailer":
                return protocol.trailer_request(
                    arguments["media"], arguments["media_id"]
                )
            if operation == "metadata.show":
                return protocol.show_request(arguments["show_id"])
            if operation == "discovery.catalog":
                return protocol.catalog_request(
                    arguments["source"],
                    arguments["language"],
                    arguments.get("retry_generation", 0),
                )
            if operation == "watchlist.refresh":
                return protocol.watchlist_request(
                    arguments["scope"],
                    arguments["generation"],
                    arguments["force"],
                    arguments["allow_missing_account"],
                    arguments["session_binding"],
                )
            if operation == "watchlist.watched":
                return protocol.watched_request(
                    arguments["scope"],
                    arguments["media_id"],
                    arguments["session_binding"],
                )
            if operation == "details.seasons":
                return protocol.seasons_request(
                    arguments["show_id"],
                    arguments["language"],
                    arguments["session_binding"],
                )
            if operation == "details.episodes":
                return protocol.episodes_request(
                    arguments["show_id"],
                    arguments["season"],
                    arguments["language"],
                    arguments["session_binding"],
                )
            if operation == "identity.invalidate":
                return protocol.invalidate_identity_request(
                    arguments["account_id"], arguments["session_binding"]
                )
        except protocol.ProtocolError:
            raise
        except (KeyError, TypeError, ValueError) as error:
            raise protocol.ProtocolError("invalid TMDB read arguments") from error
        raise protocol.ProtocolError("unknown TMDB service operation")

    def begin_read(self, operation, arguments=None):
        """Register a normal service job and return only its literal read handle."""
        request = self._read_request(operation, arguments)
        job_id, waiter_id = self._register(request)
        pending = PendingRead(job_id, waiter_id, "pending")
        with self._lock:
            record = self._waiters.get(waiter_id)
            if self._closed or record is None:
                raise TMDBAbortError("TMDB operation aborted")
            record["pending"] = pending
            # A validated registration pins its job until this waiter detaches.
            # New nonblocking callers can therefore use only the path probe while
            # pending; the compatibility reader retains its first authority read.
            record["authoritative_read_required"] = False
        return pending

    @staticmethod
    def _validate_pending(pending):
        if type(pending) is not PendingRead or pending.state != "pending":
            raise protocol.ProtocolError("invalid TMDB pending read handle")

    def _record_for_pending(self, pending):
        self._validate_pending(pending)
        with self._lock:
            if self._closed:
                raise TMDBAbortError("TMDB operation aborted")
            record = self._waiters.get(pending.waiter_id)
            if (
                record is None
                or record["pending"] is not pending
                or record["job_id"] != pending.job_id
            ):
                raise protocol.ProtocolError("stale or foreign TMDB pending read")
            if record["terminal_consumed"]:
                raise protocol.ProtocolError("TMDB terminal result was already consumed")
            if record["polling"]:
                raise protocol.ProtocolError("TMDB pending read is already being polled")
            record["polling"] = True
            return record

    def _require_authoritative_read(self, pending):
        self._validate_pending(pending)
        with self._lock:
            record = self._waiters.get(pending.waiter_id)
            if record is None or record["pending"] is not pending:
                raise protocol.ProtocolError("stale or foreign TMDB pending read")
            record["authoritative_read_required"] = True

    def _assert_poll_owner_locked(self, pending, record):
        if self._closed:
            raise TMDBAbortError("TMDB operation aborted")
        current = self._waiters.get(pending.waiter_id)
        if (
            current is not record
            or current["pending"] is not pending
            or current["job_id"] != pending.job_id
            or current["acknowledged"]
            or current["acknowledging"]
        ):
            raise protocol.ProtocolError("stale or detached TMDB pending read")

    def _assert_poll_owner(self, pending, record):
        with self._lock:
            self._assert_poll_owner_locked(pending, record)

    def poll_if_terminal(self, pending):
        """Return only an actually decoded terminal, never wait for one to arrive."""
        record = self._record_for_pending(pending)
        try:
            if self.abort():
                raise TMDBAbortError("TMDB operation aborted")
            try:
                candidate_probe = getattr(self.store, "result_candidate", None)
                if (
                    not record["authoritative_read_required"]
                    and candidate_probe is not None
                    and not self._store_call(candidate_probe, pending.job_id)
                ):
                    document = None
                else:
                    # An ACK/close may have detached and allowed ID reuse while a
                    # candidate probe was outside the lock. Never read with stale
                    # ownership; the final check also covers detachment during IO.
                    self._assert_poll_owner(pending, record)
                    document = self._store_call(
                        self.store.read_wait_result,
                        pending.job_id,
                        pending.waiter_id,
                    )
                    record["authoritative_read_required"] = False
            except protocol.ProtocolError as error:
                with self._lock:
                    closed = self._closed
                if closed and str(error) == (
                    "waiter is not registered for this terminal result"
                ):
                    raise TMDBAbortError("TMDB operation aborted") from None
                raise
            if document is None:
                self._assert_poll_owner(pending, record)
                return None
            self._assert_poll_owner(pending, record)
            validated = protocol.validate_result(document)
            if validated["job_id"] != pending.job_id:
                raise protocol.ProtocolError("result belongs to another waiter job")
            if validated["outcome"] == "succeeded":
                decoded = DecodedRead(
                    pending.job_id,
                    "succeeded",
                    copy.deepcopy(validated["value"]),
                    None,
                )
            else:
                decoded = DecodedRead(
                    pending.job_id,
                    validated["outcome"],
                    None,
                    copy.deepcopy(validated["error"]),
                )
            with self._lock:
                self._assert_poll_owner_locked(pending, record)
                record["terminal_consumed"] = True
                return decoded
        finally:
            with self._lock:
                record["polling"] = False

    def _acknowledge(self, waiter_id, pending=None):
        with self._lock:
            record = self._waiters.get(waiter_id)
            if (
                record is None
                or record["acknowledged"]
                or record["acknowledging"]
            ):
                return False
            if pending is not None and (
                record["pending"] is not pending or record["job_id"] != pending.job_id
            ):
                raise protocol.ProtocolError("stale or foreign TMDB pending read")
            job_id = record["job_id"]
            if job_id is None and record["joining"]:
                # close() cannot ACK before join reveals the exact job ID. Keep
                # this pending handoff registered without joining its invocation.
                return False
            # Claim this record before releasing the lock for transport IO. A
            # concurrent caller is a duplicate, never a second fresh ACK owner.
            record["acknowledging"] = True
        try:
            if not record.get("store_registered", True):
                matched_job_id = job_id
            elif job_id is None:
                matched_job_id = self.store.reconcile_waiter(waiter_id)
            else:
                self.store.acknowledge(job_id, waiter_id)
                matched_job_id = job_id
        except Exception:
            with self._lock:
                if self._waiters.get(waiter_id) is record:
                    record["acknowledging"] = False
            # ACK is reconciliation after the validated outcome. Its failure can
            # neither revoke a valid result nor authorize another submission.
            self.logger.warning("Unable to acknowledge TMDB service waiter", exc_info=True)
            return False
        except BaseException:
            # SystemExit/other legacy unwinds retain the established close/retry
            # handoff rather than leaving a permanently in-flight record.
            with self._lock:
                if self._waiters.get(waiter_id) is record:
                    record["acknowledging"] = False
            raise
        with self._lock:
            current = self._waiters.get(waiter_id)
            if current is not record:
                return False
            if matched_job_id is not None:
                current["job_id"] = matched_job_id
            current["acknowledged"] = True
            self._waiters.pop(waiter_id, None)
            return True

    def acknowledge_terminal(self, pending):
        """Detach this waiter once; duplicates are visibly not fresh ACKs."""
        self._validate_pending(pending)
        return self._acknowledge(pending.waiter_id, pending=pending)

    def _wait_slice(self):
        if self.abort():
            return True
        if self.wait_for_abort is None:
            time.sleep(_WAIT_SLICE)
        elif self.wait_for_abort(_WAIT_SLICE):
            return True
        return self.abort()

    def _pending_for_legacy_read(self, job_id, waiter_id):
        with self._lock:
            record = self._waiters.get(waiter_id)
            if record is None:
                pending = PendingRead(job_id, waiter_id, "pending")
                self._waiters[waiter_id] = {
                    "job_id": job_id,
                    "acknowledged": False,
                    "joining": False,
                    "store_registered": False,
                    "pending": pending,
                    "authoritative_read_required": True,
                    "terminal_consumed": False,
                    "polling": False,
                    "acknowledging": False,
                }
                return pending
            if record["job_id"] not in (None, job_id):
                raise protocol.ProtocolError("waiter belongs to another service job")
            pending = record["pending"]
            if pending is None:
                pending = PendingRead(job_id, waiter_id, "pending")
                record["pending"] = pending
            elif pending.job_id != job_id:
                raise protocol.ProtocolError("pending read belongs to another job")
            record["job_id"] = job_id
            # Preserve legacy unknown/tombstone classification on the first read.
            record["authoritative_read_required"] = True
            return pending

    @staticmethod
    def _legacy_document(decoded):
        if decoded.outcome == "succeeded":
            return {
                "job_id": decoded.job_id,
                "outcome": decoded.outcome,
                "value": copy.deepcopy(decoded.value),
            }
        return {
            "job_id": decoded.job_id,
            "outcome": decoded.outcome,
            "error": copy.deepcopy(decoded.error),
        }

    def _read_result(self, job_id, waiter_id):
        # Established private callers that only have IDs still share the exact
        # nonblocking one-step implementation, with its original blocking loop.
        pending = self._pending_for_legacy_read(job_id, waiter_id)
        try:
            while True:
                decoded = self.poll_if_terminal(pending)
                if decoded is not None:
                    return self._legacy_document(decoded)
                if self._wait_slice():
                    raise TMDBAbortError("TMDB operation aborted")
        finally:
            self._acknowledge(waiter_id)

    def _execute(self, request):
        pending = self.begin_read(request)
        try:
            # The legacy path's first authoritative read distinguishes an
            # unknown/expired job. Public begin_read registrations do not need it.
            self._require_authoritative_read(pending)
            while True:
                decoded = self.poll_if_terminal(pending)
                if decoded is None:
                    if self._wait_slice():
                        raise TMDBAbortError("TMDB operation aborted")
                    continue
                if decoded.outcome == "succeeded":
                    return copy.deepcopy(decoded.value)
                self._raise_code(decoded.error["code"])
        finally:
            self.acknowledge_terminal(pending)

    @staticmethod
    def _scope_value(scope, name):
        if isinstance(scope, dict):
            return scope.get(name)
        return getattr(scope, name, None)

    def _session_binding(self):
        session_id = str(self.settings.get("tmdb_access_token") or "").strip()
        try:
            digest = hashlib.sha256(session_id.encode("utf-8")).hexdigest()
        except UnicodeError as error:
            raise protocol.ProtocolError("session binding must be scalar text") from error
        return "v1:" + digest

    @staticmethod
    def _decode_trailer(value):
        if type(value) is not dict or set(value) != {"status", "youtube_id"}:
            raise protocol.ProtocolError("trailer service result has invalid fields")
        status = value["status"]
        youtube_id = value["youtube_id"]
        if status == "hit":
            if not valid_youtube_id(youtube_id):
                raise protocol.ProtocolError("trailer hit requires a YouTube ID")
        elif status in ("missing", "error"):
            if youtube_id is not None:
                raise protocol.ProtocolError(
                    "missing/error trailer result cannot have a YouTube ID"
                )
        else:
            raise protocol.ProtocolError("unknown trailer result status")
        return TrailerLookup(status, youtube_id)

    @staticmethod
    def _decode_show(value):
        if type(value) is not dict or set(value) != {"value", "succeeded"}:
            raise protocol.ProtocolError("show service result has invalid fields")
        if type(value["succeeded"]) is not bool:
            raise protocol.ProtocolError("show succeeded must be boolean")
        episode = value["value"]
        if episode is not None and type(episode) is not dict:
            raise protocol.ProtocolError("show value must be an object or null")
        return copy.deepcopy(episode), value["succeeded"]

    def attach_repositories(self, trailer_repository, show_repository):
        """Route lookups through the service and make both parent caches read-only."""
        self._trailer_repository = trailer_repository
        self._show_repository = show_repository
        for repository in (trailer_repository, show_repository):
            with repository._lock:
                repository._coordinator = self
                repository._read_only = True
                repository._save_pending = False
                repository._dirty_entries.clear()
                repository._changes_since_flush = 0

    def run_shared(self, key, operation):
        """Decode a metadata result; *operation* is deliberately never invoked."""
        del operation
        try:
            family = key[0]
            if family == "trailer" and len(key) == 3:
                media = str(key[1]).strip()
                media_id = int(key[2])
                request = protocol.trailer_request(media, media_id)
            elif family == "show" and len(key) == 2:
                media_id = int(key[1])
                request = protocol.show_request(media_id)
            else:
                raise protocol.ProtocolError("unknown TMDB shared metadata key")
        except (TypeError, ValueError, IndexError) as error:
            raise protocol.ProtocolError("unknown TMDB shared metadata key") from error

        try:
            value = self._execute(request)
            if family == "trailer":
                return self._decode_trailer(value)
            return self._decode_show(value)
        except TMDBError:
            if family == "trailer":
                self.logger.exception("TMDB trailer service lookup failed")
                return TrailerLookup("error", None)
            if self._show_repository is not None:
                return self._show_repository._service_failure(media_id)
            raise

    def run_operation(self, request):
        request = protocol.validate_job(request)
        if request["operation"] not in _INTERACTIVE_OPERATIONS:
            raise protocol.ProtocolError("operation is not an interactive service request")
        value = self._execute(request)
        if type(value) is not dict:
            raise protocol.ProtocolError("interactive service result must be an object")
        return value

    def run_watchlist(self, request):
        request = protocol.validate_job(request)
        if request["operation"] != "watchlist.refresh":
            raise protocol.ProtocolError("run_watchlist requires watchlist.refresh")
        value = self.run_operation(request)
        if set(value) != {"scope", "revision", "generation"}:
            raise protocol.ProtocolError("watchlist service result has invalid fields")
        return {"scope": copy.deepcopy(value["scope"]), "revision": value["revision"]}

    def _submit_requests(self, requests):
        accepted = 0
        for start in range(0, len(requests), 50):
            batch = requests[start : start + 50]
            rows = self._store_call(self.store.submit, batch)
            if type(rows) is not list or len(rows) != len(batch):
                raise protocol.ProtocolError("service returned an invalid admission batch")
            for row in rows:
                if type(row) is not dict:
                    raise protocol.ProtocolError("service admission row must be an object")
                status = row.get("status")
                if status in ("accepted", "joined"):
                    accepted += 1
                elif status != "backpressured":
                    raise protocol.ProtocolError("unknown service admission status")
        return accepted

    def submit_metadata(
        self, media, trailer_ids=(), show_ids=(), missing_known=False
    ):
        with self._lock:
            if self._closed:
                return 0
        requests = []
        seen = set()
        normalized_media = str(media).strip()
        for media_id in trailer_ids:
            try:
                normalized_id = int(media_id)
                if not missing_known and not self._trailer_reader.needs_lookup(
                    normalized_media, normalized_id
                ):
                    continue
                request = protocol.trailer_request(normalized_media, normalized_id)
                key = protocol.dedup_key(request)
                if key not in seen:
                    requests.append(request)
                    seen.add(key)
            except (TypeError, ValueError, protocol.ProtocolError):
                continue
        for show_id in show_ids:
            try:
                normalized_id = int(show_id)
                if not missing_known and not self._show_reader.needs_lookup(
                    normalized_id
                ):
                    continue
                request = protocol.show_request(normalized_id)
                key = protocol.dedup_key(request)
                if key not in seen:
                    requests.append(request)
                    seen.add(key)
            except (TypeError, ValueError, protocol.ProtocolError):
                continue
        return self._submit_requests(requests)

    def submit_trailers(self, media, media_ids, missing_known=False):
        return self.submit_metadata(
            media, media_ids, (), missing_known=missing_known
        )

    def submit_shows(self, show_ids, missing_known=False):
        return self.submit_metadata("tv", (), show_ids, missing_known=missing_known)

    def submit_watchlist(
        self,
        scope,
        force=False,
        allow_missing_account=False,
        refresh_due=None,
        generation=None,
    ):
        if self.snapshot_store is None:
            return 0
        session_id = str(self.settings.get("tmdb_access_token") or "").strip()
        account_id = str(self.settings.get("tmdb_account_id") or "").strip()
        scope_account = str(self._scope_value(scope, "account_id") or "").strip()
        if not session_id or not (
            account_id == scope_account or (allow_missing_account and not account_id)
        ):
            return 0
        if self.locale_mapper() != self._scope_value(scope, "language"):
            return 0
        if not force:
            if refresh_due is None:
                refresh_due = self.snapshot_store.refresh_due(scope, self.clock())
            if not refresh_due:
                return 0
        if generation is None:
            generation = self.snapshot_store.generation(scope)
        request = protocol.watchlist_request(
            scope,
            generation,
            bool(force),
            bool(allow_missing_account),
            self._session_binding(),
        )
        with self._lock:
            if self._closed:
                return 0
        return self._submit_requests([request])

    def close(self, wait=False):
        """Detach this invocation only; never join or stop the global service."""
        del wait
        with self._lock:
            if self._closed and not self._waiters:
                return
            self._closed = True
            waiter_ids = list(self._waiters)
        for waiter_id in waiter_ids:
            self._acknowledge(waiter_id)
