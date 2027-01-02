"""Window-local, bounded delivery and closure for Nocturne read operations."""

import copy
from dataclasses import dataclass, fields, is_dataclass, replace
import threading
import time
from types import MappingProxyType

from yawsp_app.netflix_data import Card, Rail


NOTIFICATION_CONTROL_ID = 59999
MAX_ACTIVE_WORKERS = 2
MAX_PENDING_REGISTRATIONS = 4
MAX_PRESENTED_HISTORY = 32
CLOSE_DRAIN_BUDGET_MS = 500
CLOSE_IN_PROGRESS = "CLOSE_IN_PROGRESS"
WORKER_LIFECYCLE_TIMEOUT = "WORKER_LIFECYCLE_TIMEOUT"

_ALLOWED_KINDS = frozenset((
    "previews",
    "watchlist",
    "watchlist_open",
    "watchlist_refresh",
    "watchlist_open_manual",
    "discovery",
    "seasons",
    "episodes",
    "local_library",
    "local_seasons",
    "local_episodes",
    "webshare_search",
    "webshare_collection",
    "webshare_action_play", "webshare_action_mutate", "webshare_history_mutate", "tmdb_action_watched",
))
_ACTION_KINDS = frozenset((
    "webshare_action_play", "webshare_action_mutate", "webshare_history_mutate", "tmdb_action_watched",
))
_SYMBOLIC_FAILURES = frozenset((
    "TMDB", "Webshare", "SMB", "configuration", "storage", "unsupported",
))
_PRIMITIVES = (type(None), bool, int, float, str, bytes)
_WATCHLIST_PAIR_KINDS = frozenset((
    "watchlist_open", "watchlist_open_manual", "watchlist_refresh",
))


def presentation_domain(kind, source_key):
    """Return the primitive presentation owner shared by window and coordinator."""
    if kind in _WATCHLIST_PAIR_KINDS:
        return "watchlist_pair", "watchlist"
    return kind, _primitive_key(source_key)


@dataclass(frozen=True)
class Intent:
    sequence: int
    generation: int
    kind: str
    source_key: object


@dataclass(frozen=True)
class Outcome:
    intent: Intent
    payload_or_symbolic_failure: object
    terminal_identity: object


@dataclass(frozen=True)
class RailChunk:
    rail: Rail
    offset: int
    final: bool
    single: bool = False


def coalesce_rail_chunks(outcomes):
    """Reassemble only complete fragment sets before presentation."""
    grouped = {}
    result = []
    for outcome in outcomes:
        chunk = outcome.payload_or_symbolic_failure
        if type(chunk) is not RailChunk:
            result.append(outcome)
            continue
        group = grouped.setdefault(
            (outcome.intent, outcome.terminal_identity),
            {"rails": {}, "intent": outcome.intent, "identity": outcome.terminal_identity, "single": chunk.single},
        )
        rail_parts = group["rails"].setdefault(chunk.rail.key, [])
        rail_parts.append(chunk)
    for group in grouped.values():
        rails = []
        complete = True
        for parts in group["rails"].values():
            parts.sort(key=lambda part: part.offset)
            last = parts[-1]
            expected_offset = 0
            for part in parts:
                if part.offset != expected_offset or part is not last and part.final:
                    complete = False
                    break
                expected_offset += len(part.rail.cards)
            if not last.final:
                complete = False
            rails.append(Rail(
                last.rail.key, last.rail.title,
                tuple(card for part in parts for card in part.rail.cards),
                status=last.rail.status, error=last.rail.error,
            ))
        if complete:
            payload = rails[0] if group["single"] and len(rails) == 1 else tuple(rails)
            result.append(Outcome(group["intent"], payload, group["identity"]))
    return result


@dataclass(frozen=True)
class LifecycleEvidence:
    code: str
    detail: str = ""


class TMDBPendingReadLifecycle:
    """Adapt the nonblocking Task-5 client without losing handle identity."""

    def __init__(self, client):
        self._client = client

    def consume_terminal(self, pending):
        return self._client.poll_if_terminal(pending)

    def acknowledge_terminal(self, pending):
        return self._client.acknowledge_terminal(pending)

    def close(self):
        self._client.close(wait=False)


class _Entry:
    def __init__(self, key, intent, operation, epoch):
        self.key = key
        self.intent = intent
        self.operation = operation
        self.epoch = epoch
        self.queued = True
        self.active = False
        self.worker = None
        self.cancel = threading.Event()
        self.outcome = None
        self.pending_outcomes = []
        self.terminal_claimed = False
        self.terminal_cleaned = False


class _EmptyLifecycle:
    def consume_terminal(self, terminal_identity):
        return terminal_identity

    def acknowledge_terminal(self, terminal_identity):
        return True

    def close(self):
        pass


class NocturneOperationCoordinator:
    """Own at most six read registrations and two real local worker threads."""

    def __init__(
        self, owner, operations=None, lifecycle=None, wakeup=None,
        gui_thread=None, close_drain_budget_ms=CLOSE_DRAIN_BUDGET_MS,
    ):
        self.owner = owner
        self.gui_thread = gui_thread or threading.current_thread()
        self._operations = {
            kind: operations[kind]
            for kind in _ALLOWED_KINDS
            if operations is not None and kind in operations and callable(operations[kind])
        }
        self._lifecycle = lifecycle if lifecycle is not None else _EmptyLifecycle()
        self._wakeup = wakeup
        self._budget = close_drain_budget_ms / 1000.0
        self._lock = threading.RLock()
        self._condition = threading.Condition(self._lock)
        self._entries = {}
        self._seen_keys = set()
        self._workers = []
        self._closed = False
        self._close_started = False
        self._detach_complete = False
        self._current_key = None
        self._current_registrations = {}
        self._epochs = {}
        self._presented_history = []
        self._wakeup_pending = False
        self._lifecycle_evidence = []
        self.lifecycle_state = "OPEN"

    @property
    def workers(self):
        with self._lock:
            return tuple(self._workers)

    @property
    def active_count(self):
        with self._lock:
            return sum(1 for entry in self._entries.values() if entry.active)

    @property
    def pending_count(self):
        with self._lock:
            return sum(1 for entry in self._entries.values() if not entry.active)

    @property
    def current_intent(self):
        with self._lock:
            entry = self._entries.get(self._current_key)
            if entry is not None:
                return entry.intent
            return getattr(self, "_current_intent", None)

    @property
    def presented_history(self):
        with self._lock:
            return tuple(_clone_outcome(item) for item in self._presented_history)

    @property
    def lifecycle_evidence(self):
        with self._lock:
            return tuple(self._lifecycle_evidence)

    def set_wakeup(self, wakeup):
        with self._lock:
            if self._closed:
                return False
            if wakeup is not None and not callable(wakeup):
                raise TypeError("notification wakeup must be a primitive dispatcher")
            self._wakeup = wakeup
            return True

    def set_epoch(self, kind, value):
        if kind not in _ALLOWED_KINDS or not _is_primitive(value):
            raise ValueError("invalid operation epoch")
        with self._lock:
            self._epochs[kind] = value

    def has_inbound(self):
        with self._lock:
            return not self._closed and any(
                entry.outcome is not None for entry in self._entries.values()
            )

    def retire_stale_reads(self, cancel_playback=False):
        """Fence reads; optionally cancel only abandoned playback preparation."""
        with self._lock:
            if self._closed:
                return
            for entry in self._entries.values():
                if entry.intent.kind in _ACTION_KINDS:
                    if cancel_playback and entry.intent.kind == "webshare_action_play":
                        entry.cancel.set()
                    continue
                entry.cancel.set()
                registration = presentation_domain(entry.intent.kind, entry.intent.source_key)
                if self._current_registrations.get(registration) == entry.key:
                    self._current_registrations.pop(registration, None)
            self._launch_available_locked()

    def start(self, intent):
        if not self._valid_intent(intent):
            return False
        with self._lock:
            if self._closed:
                return False
            key = self._key(intent)
            if key in self._entries or key in self._seen_keys:
                return False
            if len(self._entries) >= MAX_ACTIVE_WORKERS + MAX_PENDING_REGISTRATIONS:
                return False
            operation = self._operations.get(intent.kind)
            if operation is None:
                return False
            registration = presentation_domain(intent.kind, intent.source_key)
            previous = self._entries.get(self._current_registrations.get(registration))
            if previous is not None and intent.kind not in _ACTION_KINDS:
                previous.cancel.set()
            entry = _Entry(key, intent, operation, self._epochs.get(intent.kind))
            self._entries[key] = entry
            self._seen_keys.add(key)
            self._current_key = key
            self._current_intent = intent
            self._current_registrations[registration] = key
            self._launch_available_locked()
            return True

    def submit(self, outcome):
        """Unbound values are inert; only _run can submit through its exact entry."""
        # Intents are external values and therefore cannot serve as capabilities.
        # Keep this boundary for lifecycle callers, but never accept an unbound
        # equal-valued or foreign worker outcome through it.
        del outcome
        return None

    def _submit_bound(self, entry, outcome):
        """Reconcile one genuine terminal in its owner before making it visible."""
        if (
            not isinstance(outcome, Outcome)
            or outcome.intent != entry.intent
            or not self._valid_intent(outcome.intent)
        ):
            return False
        with self._condition:
            if self._entries.get(entry.key) is not entry:
                return False
            if entry.outcome is not None or entry.terminal_claimed or entry.terminal_cleaned:
                return False
            entry.terminal_claimed = True
            # Closing owns invalidate -> detach. A terminal arriving during that
            # handoff cooperatively waits here; neither the GUI nor closer joins
            # this worker to make detach finish.
            while self._closed and not self._detach_complete:
                self._condition.wait()
        payload = outcome.payload_or_symbolic_failure
        try:
            fragments = _rail_fragments(payload)
            values = fragments if fragments else (payload,)
            detached = []
            invalid = False
            for value in values:
                if not _valid_payload(value):
                    value = "unsupported"
                    invalid = True
                detached.append(Outcome(outcome.intent, _clone(value), outcome.terminal_identity))
            if invalid and fragments:
                detached = [Outcome(outcome.intent, "unsupported", outcome.terminal_identity)]
        except Exception:
            invalid = True
            detached = [Outcome(outcome.intent, "unsupported", outcome.terminal_identity)]
        if invalid:
            self._lifecycle_evidence.append(LifecycleEvidence("INVALID_PAYLOAD"))
        try:
            self._lifecycle.consume_terminal(outcome.terminal_identity)
        except Exception:
            self._lifecycle_evidence.append(LifecycleEvidence("CONSUME_ERROR"))
        try:
            acknowledged = self._lifecycle.acknowledge_terminal(outcome.terminal_identity)
            if acknowledged is False:
                self._lifecycle_evidence.append(LifecycleEvidence("ACK_REJECTED"))
        except Exception:
            self._lifecycle_evidence.append(LifecycleEvidence("ACK_ERROR"))
        with self._condition:
            entry.terminal_cleaned = True
            registration = presentation_domain(entry.intent.kind, entry.intent.source_key)
            if (
                self._closed or self._entries.get(entry.key) is not entry
                or self._current_registrations.get(registration) != entry.key
                or entry.epoch != self._epochs.get(entry.intent.kind)
            ):
                # Reconciliation is complete, but a drain-only wakeup would move
                # native focus even though there is nothing presentable to apply.
                return True
            entry.outcome = detached[0]
            entry.pending_outcomes.extend(detached[1:])
            wakeup = self._wakeup
            if wakeup is not None and not self._wakeup_pending:
                self._wakeup_pending = True
                # Keep close from crossing the registration check and the one
                # primitive SetFocus schedule. No window/control enters here.
                try:
                    wakeup()
                except Exception as error:
                    self._wakeup_pending = False
                    self._lifecycle_evidence.append(
                        LifecycleEvidence("WAKEUP_ERROR", type(error).__name__)
                    )
        return True

    def drain(self):
        if threading.current_thread() is not self.gui_thread:
            raise RuntimeError("Nocturne outcomes drain only on their owning GUI thread")
        return self._drain_inbound(presentable=not self._closed)

    def close(self):
        with self._lock:
            if self._close_started:
                if self.lifecycle_state in ("CLOSED", WORKER_LIFECYCLE_TIMEOUT):
                    return self.lifecycle_state
                # Only the original closer runs detach/drain/join/finalization.
                # No lock is held across lifecycle adapter or worker IO below.
                return CLOSE_IN_PROGRESS
            self._close_started = True
            self._closed = True  # presentation/lifetime fence precedes all cleanup
            self._detach_complete = False
        # This one owner runs the entire remainder of close through final state.
        try:
            close = getattr(self._lifecycle, "close", None)
            if close is not None:
                close()
        except Exception:
            self._lifecycle_evidence.append(LifecycleEvidence("DETACH_ERROR"))
        finally:
            with self._condition:
                self._detach_complete = True
                self._condition.notify_all()
        with self._lock:
            for entry in self._entries.values():
                entry.cancel.set()
        self._drain_inbound(presentable=False)
        deadline = time.monotonic() + self._budget
        for worker in self.workers:
            worker.join(max(0.0, deadline - time.monotonic()))
            self._drain_inbound(presentable=False)
            if time.monotonic() >= deadline:
                break
        self._drain_inbound(presentable=False)
        alive = any(worker.is_alive() for worker in self.workers)
        with self._lock:
            if alive or self.lifecycle_state == WORKER_LIFECYCLE_TIMEOUT:
                self.lifecycle_state = WORKER_LIFECYCLE_TIMEOUT
            else:
                self.lifecycle_state = "CLOSED"
                self._entries.clear()
            return self.lifecycle_state

    def _drain_inbound(self, presentable):
        with self._lock:
            ready = [entry for entry in self._entries.values() if entry.outcome is not None]
            if ready:
                self._wakeup_pending = False
            entries = []
            for entry in ready:
                pending = (entry.outcome,) + tuple(entry.pending_outcomes)
                entry.outcome = None
                entry.pending_outcomes = []
                entry.terminal_cleaned = True
                entries.extend((entry, outcome) for outcome in pending)
        return self._drain_entries(entries, presentable)

    def _drain_entries(self, entries, presentable):
        # Workers have already reconciled every accepted terminal. This owning
        # GUI/close path only fences and applies detached values; never store I/O.
        presented = []
        for entry, outcome in entries:
            registration = presentation_domain(entry.intent.kind, entry.intent.source_key)
            current = (
                presentable and not self._closed
                and self._current_registrations.get(registration) == entry.key
                and entry.epoch == self._epochs.get(entry.intent.kind)
            )
            if current:
                self._presented_history.append(outcome)
                del self._presented_history[:-MAX_PRESENTED_HISTORY]
                presented.append(_clone_outcome(outcome))
            with self._lock:
                if not entry.active and self._entries.get(entry.key) is entry:
                    self._entries.pop(entry.key, None)
                    worker = entry.worker
                    if worker is not None and not worker.is_alive():
                        self._workers = [item for item in self._workers if item is not worker]
        return presented

    @staticmethod
    def _valid_intent(intent):
        return (
            type(intent) is Intent
            and type(intent.sequence) is int
            and type(intent.generation) is int
            and intent.sequence >= 0
            and intent.generation >= 0
            and intent.kind in _ALLOWED_KINDS
            and _is_primitive(intent.source_key)
        )

    def _key(self, intent):
        return (
            intent.sequence,
            intent.generation,
            intent.kind,
            _primitive_key(intent.source_key),
        )

    def _launch_available_locked(self):
        if self._closed:
            return
        active = sum(1 for entry in self._entries.values() if entry.active)
        for entry in self._entries.values():
            if active >= MAX_ACTIVE_WORKERS:
                break
            if not entry.queued:
                continue
            entry.queued = False
            entry.active = True
            worker = threading.Thread(
                target=self._run,
                args=(entry,),
                name="Nocturne-{0}-{1}".format(entry.intent.kind, entry.intent.sequence),
                daemon=False,
            )
            entry.worker = worker
            self._workers.append(worker)
            active += 1
            worker.start()

    def _run(self, entry):
        try:
            if entry.cancel.is_set() and entry.intent.kind not in _ACTION_KINDS:
                outcome = Outcome(entry.intent, "configuration", ())
            else:
                outcome = entry.operation(entry.intent, entry.cancel)
            if not isinstance(outcome, Outcome):
                self._lifecycle_evidence.append(LifecycleEvidence("INVALID_OUTCOME"))
            else:
                self._submit_bound(entry, outcome)
        except Exception as error:
            self._lifecycle_evidence.append(
                LifecycleEvidence("WORKER_ERROR", type(error).__name__)
            )
        finally:
            with self._lock:
                entry.active = False
                if self._entries.get(entry.key) is entry and (
                    not entry.terminal_claimed
                    or entry.terminal_cleaned and entry.outcome is None
                ):
                    # Reclaim failure or cleanup-only entries. A cleaned open
                    # outcome remains owned until its one GUI presentation fence.
                    # _seen_keys still prevents replay after failure cleanup.
                    self._entries.pop(entry.key, None)
                self._launch_available_locked()


def _is_primitive(value):
    if isinstance(value, _PRIMITIVES):
        return True
    if type(value) in (tuple, frozenset):
        return all(_is_primitive(item) for item in value)
    return False


def _primitive_key(value):
    if type(value) in (tuple, frozenset):
        return type(value).__name__, tuple(_primitive_key(item) for item in value)
    return type(value).__name__, value


# Shape-specific limits retain recursion/cycle and allocation protection while
# admitting the provider's complete 500-file page (512 entries with headroom).
# A 32K-node graph holds 512 normal media Cards (14 fields plus artwork/genres)
# and its Rail/SearchResult metadata; it is deliberately independent of the
# six-operation registration bound.
_PAYLOAD_MAX_DEPTH = 12
_PAYLOAD_MAX_NODES = 32768
_PAYLOAD_MAX_OUTCOME_ITEMS = 64
_PAYLOAD_MAX_RECORD_ITEMS = 512
_PAYLOAD_MAX_MAP_ITEMS = 64
_PAYLOAD_MAX_RECORD_FIELDS = 64


def _payload_node_allowed(depth, budget):
    if depth > _PAYLOAD_MAX_DEPTH or budget[0] <= 0:
        return False
    budget[0] -= 1
    return True


def _is_frozen_record(value):
    if not is_dataclass(value) or isinstance(value, type):
        return False
    parameters = getattr(type(value), "__dataclass_params__", None)
    return bool(parameters and parameters.frozen)


def _rail_fragments(payload):
    single = type(payload) is Rail
    rails = (payload,) if single else payload
    if type(rails) is not tuple or not rails or any(type(item) is not Rail for item in rails):
        return ()
    if not any(len(item.cards) > _PAYLOAD_MAX_RECORD_ITEMS for item in rails):
        return ()
    fragments = []
    for rail in rails:
        offsets = range(0, len(rail.cards), 256) if rail.cards else (0,)
        for offset in offsets:
            cards = rail.cards[offset:offset + 256]
            final = offset + len(cards) == len(rail.cards)
            fragments.append(RailChunk(replace(rail, cards=cards), offset, final, single))
    return tuple(fragments)


def _valid_payload(value, depth=0, budget=None):
    if budget is None:
        budget = [_PAYLOAD_MAX_NODES]
    if not _payload_node_allowed(depth, budget):
        return False
    if isinstance(value, str):
        return value in _SYMBOLIC_FAILURES
    if type(value) is tuple:
        return len(value) <= _PAYLOAD_MAX_OUTCOME_ITEMS and all(
            _valid_payload(item, depth + 1, budget) for item in value
        )
    return _valid_record_contents(value, depth, budget)


def _valid_record_value(value, depth=0, budget=None):
    if budget is None:
        budget = [_PAYLOAD_MAX_NODES]
    if not _payload_node_allowed(depth, budget):
        return False
    return _valid_record_contents(value, depth, budget)


def _valid_record_contents(value, depth, budget):
    if callable(value):
        return False
    if isinstance(value, _PRIMITIVES):
        return True
    if type(value) in (tuple, frozenset):
        return len(value) <= _PAYLOAD_MAX_RECORD_ITEMS and all(
            _valid_record_value(item, depth + 1, budget) for item in value
        )
    if type(value) is dict or isinstance(value, MappingProxyType):
        return len(value) <= _PAYLOAD_MAX_MAP_ITEMS and all(
            type(key) in (str, int) and _valid_record_value(item, depth + 1, budget)
            for key, item in value.items()
        )
    if _is_frozen_record(value):
        record_fields = fields(value)
        return len(record_fields) <= _PAYLOAD_MAX_RECORD_FIELDS and all(
            _valid_record_value(getattr(value, item.name), depth + 1, budget)
            for item in record_fields
        )
    return False


def _clone(value):
    if isinstance(value, Rail):
        return Rail(
            value.key, value.title,
            tuple(_clone(card) for card in value.cards),
            status=value.status, error=value.error,
        )
    if isinstance(value, Card):
        return Card(
            media=value.media, media_id=copy.deepcopy(value.media_id),
            title=value.title, original_title=value.original_title,
            year=value.year,
            genres=tuple(_clone(item) for item in value.genres), rating=value.rating,
            plot=value.plot,
            art={key: _clone(item) for key, item in value.art.items()}, action=value.action,
            original_action=value.original_action, season=value.season,
            episode=value.episode, duration=value.duration, size_label=value.size_label,
        )
    if _is_frozen_record(value):
        return replace(value, **{
            item.name: _clone(getattr(value, item.name)) for item in fields(value)
        })
    if type(value) is dict or isinstance(value, MappingProxyType):
        return MappingProxyType({
            copy.deepcopy(key): _clone(item) for key, item in value.items()
        })
    if type(value) is tuple:
        return tuple(_clone(item) for item in value)
    if type(value) is frozenset:
        return frozenset(_clone(item) for item in value)
    return copy.deepcopy(value)


def _clone_outcome(outcome):
    return Outcome(
        outcome.intent,
        _clone(outcome.payload_or_symbolic_failure),
        outcome.terminal_identity,
    )
