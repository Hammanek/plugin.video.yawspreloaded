# Nocturne Functional and Performance Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Repair four Nocturne event/focus defects and remove seven measured performance risks without weakening playback ownership, secrets handling, bounded lifecycle or snapshot restoration.

**Architecture:** Work in small TDD commits on current `main`. Correct the event state machine and SELECT ownership first; then batch presentation and native updates, reduce detached copies, move accepted Webshare actions into the existing coordinator using a separate memory-only Play handoff, and finally bound retention, cancel stale reads and coalesce wakeups. Controlled fakes measure work, while Kodi/native acceptance is a separate evidence layer.

**Tech Stack:** Python 3.8-compatible standard library, `unittest`, Kodi Python/XML API, existing Nocturne immutable models and bounded operation coordinator.

**Spec:** `docs/superpowers/specs/2026-11-30-nocturne-functional-performance-remediation-design.md`

## Global Constraints

- Preserve the existing same-`Player` direct resolved playback, one window owner, 2 active + 4 pending reads, 36 card + 12 file native slots and one-consume/one-ACK lifecycle.
- No Timer, media polling, second viewport, autoplay, new executor/dependency, extra plugin playback hop, real account mutation, network load test or unapproved Kodi run.
- Public payloads/history never contain stream destinations, tokens, Cookie headers, exceptions or Kodi objects; the private Play handoff is single-owner and single-use.
- Accepted Play/mutations execute at most once and conflicting B is ignored while A is pending; Back/close removes only GUI eligibility. P6 cancellation applies only to reads.
- Protect unrelated modified/untracked user documents and ZIPs. No push, tag or GitHub release. Python 3.8 syntax remains valid.
- Every task has RED→GREEN evidence; run affected suites plus `python -B -m unittest discover -s tests` at integration gates. Native UI latency/P95 and real network claims remain `not measured` unless separately authorized.

## Review Focus

1. **Terminal callback sequences:** immediate/duplicate/reordered events must preserve their first terminal cause and Kodi abort must win; Task 1 tests exact sequences and waits.
2. **Mixed native input:** click/SELECT pairs and deferred CTA focus must neither duplicate nor swallow activation; Task 2 tests focus-sensitive suppression.
3. **Structural presentation changes:** cached documents/native states must not leave stale controls after card↔file/status/removal transitions; Tasks 3–4 compare complete visible state.
4. **Sensitive/stale async Play:** late or replayed receipts must never expose a token, close a replacement window or start a different selection; Task 6 tests handoff destruction and invocation snapshots.
5. **Wakeup/close races:** new arrivals near a drain snapshot must not be lost and close must not schedule native focus; Task 9 tests lock ordering, dispatcher failure and shutdown.

---

### Task 1: Deterministic playback completion

**Files:**
- Modify: `yawsp_app/nocturne_playback.py`
- Test: `tests/test_nocturne_playback.py`, `tests/test_netflix_home.py`

**Interfaces:**
- Preserves: `wait_for_playback_return(destination, start_playback, monitor_factory=None, start_timeout=60.0, clock=None) -> str` returning only `restore` or `exit`; `playback_transition(state, event)` remains absorbing.

- [x] Add focused RED tests for synchronous `started→ended` (`restore`), `ended→stopped` (`[0.1, 0.5]`), `stopped→ended` (`[0.1]`), `ended→error` (ended pump retained) and abort during `0.5` (`exit`). Add a `netflix_home` regression proving that abort creates no replacement window and publishes only exit.
- [x] Run `python -B -m unittest tests.test_nocturne_playback tests.test_netflix_home -v`; record each new failure and preserve all pre-existing tests.
- [x] Initialize `wait_for_abort` before `start_playback`; under the condition lock capture `restore_cause` only on the first `waiting→restore` transition. Use that cause, not last raw event, for the sole extra `wait_for_abort(0.5)`. Return `exit` directly if that wait reports abort. Do not add a worker/Timer/ordinary media poll.
- [x] Re-run focused tests and then the full suite; require OK with only documented platform skips.
- [x] Commit only Task 1 files: `fix(nocturne): preserve terminal playback cause`.

### Task 2: Focus-sensitive native SELECT deduplication

**Files:**
- Modify: `yawsp_app/netflix_window.py` `onAction()`/`onClick()`
- Test: `tests/test_netflix_webshare.py`

**Interfaces:**
- Preserves existing `_primary(card)`, `SetFocus(1005)` deferred file-detail focus and one activation handoff.

- [x] Add RED tests for mouse `onClick(file)` without paired SELECT followed by Enter on focused CTA (exactly one resolution and close), matching native file click+SELECT (one detail open, no play), and a subsequent deduplicated input (no second handoff).
- [x] Run the focused test class and confirm the mixed-input test fails on the swallowed first Enter while native duplicate tests still pass.
- [x] Consume `_native_select_control` only when it equals the control currently selected by the SELECT action; clear stale markers without returning early when deferred focus has moved to `1005`. Keep existing reentrancy guards.
- [x] Run `tests.test_netflix_webshare` and full suite; commit `fix(nocturne): scope native select deduplication`.

### Task 3: Transactional presentation and reusable grid geometry

**Files:**
- Modify: `yawsp_app/netflix_window.py` `_show_loading`, `_present_rail`, `_finish_read_group`, `_reset_rails`, `_render_rail_controls`
- Test: `tests/test_netflix_window.py`, `tests/test_nocturne_grid.py`, focused Webshare restore tests

**Interfaces:**
- Produces internal render suppression/group transaction semantics and a structural-signature-based `GridDocument` reuse path; no public API change.

- [x] Instrument existing transitions with RED counter/equality tests: home start/completion renders once per coordinated transaction, snapshot restore once, focus-only unchanged structure does not rebuild the document, and changed rail identity/order/status/count/mode rebuilds it. Compare final focus, scroll, visible targets and lazy-read order.
- [x] Run focused tests to prove current extra renders/rebuilds fail the new assertions.
- [x] Let grouped model updates suppress intermediate rendering and render once at the boundary. Cache a document only with an explicit immutable structural signature covering screen/file mode and ordered block-defining rail data; invalidate on any mismatch or structural reset. Keep scroll clamping/focus reveal and lazy registration unchanged.
- [x] Run presentation/grid/Webshare tests and full suite; measure before/after render/document counts and commit `perf(nocturne): batch presentation transactions`.

### Task 4: Semantic bounded native-slot reconciliation

**Files:**
- Modify: `yawsp_app/netflix_grid_view.py`
- Test: `tests/test_nocturne_grid_view.py` (create if no equivalent renderer suite exists), `tests/test_netflix_window.py`

**Interfaces:**
- Preserves `NativeGridRenderer.render(...)`, bounded pools, target maps and `_hide_cards()` as full reset reference.

- [x] Add RED instrumented-control tests for first render, unchanged focus-only render, pure scroll, card↔file/status/removal/layout transitions and hidden slots. Assert exact visible labels/images/geometry/visibility and that unchanged committed setters are not repeated; a raising setter must be retried rather than falsely cached.
- [x] Run focused renderer tests and record current unconditional setter behavior.
- [x] Add per-slot committed setter-state caches with initially unknown values. Clear old kind/target content only before incompatible reuse; issue every required current value but skip only identical committed values; rebuild target maps each render and invalidate individual cache entries on setter exceptions. Keep explicit full reset paths behavioral-equivalent.
- [x] Run renderer/window/full tests, measure setter counts by transition and commit `perf(nocturne): reconcile native grid slots`.

### Task 5: Remove the redundant diagnostic payload clone

**Files:**
- Modify: `yawsp_app/nocturne_operation_coordinator.py` `_drain_entries`
- Test: `tests/test_nocturne_operation_coordinator.py`

**Interfaces:**
- Preserves detached `Outcome` handouts and defensively cloned `presented_history` property.

- [x] Add RED alias/mutation/count tests: provider, delivered GUI payload and retained historical payload remain independent, stale results stay out of history, and a 500-card current delivery creates at most 1,000 `Card` clones total and 500 on GUI.
- [x] Run the focused test and confirm the third copy violates the new bound.
- [x] Keep the worker's detached outcome in private diagnostic history and create the GUI handout from it; eliminate the extra history clone without weakening defensive property reads or ACK ordering.
- [x] Run coordinator/full tests and commit `perf(nocturne): remove redundant outcome clone`.

### Task 6: Asynchronous accepted Webshare actions and private Play handoff

**Files:**
- Modify: `yawsp_app/netflix_window.py`, `yawsp_app/nocturne_operation_coordinator.py`
- Modify if required for typed non-sensitive service results: `yawsp_app/netflix_providers.py`
- Test: `tests/test_netflix_webshare.py`, `tests/test_nocturne_operation_coordinator.py`, `tests/test_netflix_home.py`
- Create if separation improves ownership: `yawsp_app/nocturne_actions.py` for frozen public receipts/private handoff only.

**Interfaces:**
- Produces frozen `ActionReceipt` (action identity, kind, typed status/reason; no sensitive fields), explicit allowlisted action intents, and private single-use handoff keyed by exact intent. GUI alone constructs `PlaybackResult`/`ListItem`; existing providers retain endpoint/revalidation order.

- [x] Add RED fake-session tests proving GUI callbacks are not blocked by Play/mutations/watched I/O; exact POST counts; conflicting B ignored; exactly-once accepted A after Back/close; failure-specific existing localized messages; usable detail on failure; no stale close/play; and successful current Play exactly once.
- [x] Add security/snapshot RED tests: public outcomes/history/logs/snapshots contain no path/Cookie/token; private handoff cannot be replayed or consumed for stale/replaced/closed intents; invocation snapshot preserves original CTA/card/offset and never native control `59999`.
- [x] Run focused suites and record current synchronous-call failures before implementing.
- [x] Implement typed receipts and private handoff ownership, then move resolution and mutation work onto explicit bounded coordinator intents. Capture the invocation snapshot atomically with A. Apply only current receipts, clear exact pending markers, destroy sensitive entries on all stale/terminal paths and preserve existing success/error notifications/reloads. P6 read cancellation must never cancel these accepted actions.
- [x] Run focused security/lifecycle and full suites; perform independent read-only review before commit `perf(nocturne): move webshare actions off gui`.

### Task 7: Bounded completed-worker and diagnostic retention

**Files:**
- Modify: `yawsp_app/nocturne_operation_coordinator.py`
- Test: `tests/test_nocturne_operation_coordinator.py`

**Interfaces:**
- Preserves `workers` observability for live coordination, lifecycle evidence, replay-safe `_seen_keys`, close result values and 500 ms join budget. Presentation history is capped at 32 entries.

- [x] Add RED sequential K=1/32/128 tests for completed-thread roster and retained card/history counts; verify current/pending/concurrent closer identities are not reaped early and replayed accepted intents remain rejected.
- [x] Run focused tests and prove existing historical growth violates the bounds.
- [x] Reap terminal ACKed/joined worker objects when no lifecycle operation still requires them; cap only diagnostic history at 32 with deterministic FIFO eviction. Never truncate `_seen_keys` without an equivalence proof. Keep blocked-worker timeout truthful.
- [x] Run coordinator/full tests, measure retention before/after and commit `perf(nocturne): bound completed operation retention`.

### Task 8: Cooperative retirement of stale reads

**Files:**
- Modify: `yawsp_app/nocturne_operation_coordinator.py`, `yawsp_app/netflix_window.py` generation invalidation
- Test: `tests/test_nocturne_operation_coordinator.py`, `tests/test_netflix_window.py`

**Interfaces:**
- Adds coordinator supersession/cancellation for read registrations only; actions from Task 6 are explicitly excluded. Existing noncooperative operation semantics and capacity remain.

- [x] Add RED tests where pending stale reads never invoke providers, newest read starts when capacity is legitimately released, blocked running reads are not claimed cancelled, every terminal cleans/ACKs once and no stale wakeup/presentation occurs.
- [x] Run focused tests and prove current pending stale work still starts/current C waits unnecessarily.
- [x] On current-registration replacement signal cancellation to superseded read entries and reclaim queued stale entries without provider invocation. Allow active remote work to finish under existing terminal ownership; never exceed 2 active/4 pending or modify accepted actions.
- [x] Run lifecycle/window/full tests and commit `perf(nocturne): retire stale reads`.

### Task 9: Atomic wakeup coalescing and final evidence

**Files:**
- Modify: `yawsp_app/nocturne_operation_coordinator.py`
- Test: `tests/test_nocturne_operation_coordinator.py`
- Create: `docs/verification/2026-11-30-nocturne-functional-performance-remediation.md`

**Interfaces:**
- Preserves dispatcher-based GUI notification and all outcome ordering; exactly one outstanding scheduled wakeup per current ready batch, with a new wakeup for arrivals after drain snapshot.

- [x] Add RED deterministic tests: two ready outcomes before drain produce one schedule and one two-item drain; arrival after snapshot schedules again; dispatcher failure retains outcome without recursive lock dispatch; stale/close events schedule nothing.
- [x] Run focused tests and confirm current duplicate schedules fail.
- [x] Manage the outstanding marker atomically with ready snapshots. Clear it at the defined drain boundary without losing later arrivals; dispatcher exceptions leave a drainable outcome and permit a later notification. Never execute recursive GUI dispatch under the worker lock.
- [x] Run focused/full tests and independent read-only final reviews; resolve every Critical/Important issue test-first before completion.
- [x] Re-run the 500-card geometry guard and controlled setter/copy/render/retention/wakeup measurements. Record before/after counts, medians/ranges where meaningful, invalid fixture attempts and all `not run`/`not measured` native boundaries in the verification document. Do not infer Kodi FPS or real-user latency.
- [x] Verify `git diff`/status includes only intended runtime/tests/new task documents; commit implementation with `perf(nocturne): coalesce outcome wakeups`, then documentation separately if needed. Rebuild ZIPs only if explicitly desired after all checks; do not publish or stage protected user documents.
