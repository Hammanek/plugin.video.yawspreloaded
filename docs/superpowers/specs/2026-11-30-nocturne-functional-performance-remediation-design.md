# Nocturne functional + performance remediation design

**Status:** approved by the user; implemented according to verification and ruling records
**Base:** `main` at `2fb09de`, following the read-only audit approved by “Udelej vse”

## Intent

Close all four reproducible playback/focus defects and investigate/remediate all seven performance candidates without weakening Nocturne's single-owner lifecycle, bounded reads, memory-only playback secrets, exact snapshot semantics, or truthful native acceptance.

This is a project rather than a single patch. Functional correctness precedes optimization. Every production change has its own failing regression and before/after evidence.

## Approaches

### Selected — staged, bounded, test-first remediation

First repair the state/event boundaries. Then change synchronous action work into the existing generation-fenced operation coordinator, batch presentation transactions, remove redundant payload copies, bound diagnostic/reaped history, signal cancellation to older readers, and coalesce wakeups. Preserve one window owner, two active and four pending reads, existing immutable card/rail models, and the actual resolved-stream `Player` boundary.

### Rejected — parallel rewrite of GUI, networking and coordinator

A broad simultaneous rewrite makes before/after attribution impossible and risks replacing the verified native playback contract with new queues or GUIs. No second native list/viewport, Timer, service, autoplay, unbounded executor, new TMDB endpoint, or alternative plugin playback hop will be introduced.

### Rejected — counters and small latency estimates without behavioral proof

Static call counts are not a user-latency budget. Optimization will not remove required reads, validation, authorisation, detachment or cancellation semantics merely to lower counters. Every candidate keeps a control/correctness fixture and an explicitly limited performance result.

## Mandatory constraints

- Work on current `main`; do not alter or stage protected `2026-11-26-netflix-alternative-ui*.md` documents or other users' work.
- No push, Git tag or GitHub release without another explicit instruction. Local atomic commits per completed task are allowed.
- Runtime credentials, stream headers/tokens and sensitive stream destinations never enter logs, general coordinator outcome/history payloads, Window Properties or durable snapshots. They may exist only in a single-owner, memory-only private handoff defined in P4.
- Python 3.8-compatible standard library implementation; existing `unittest` fixtures; no new runtime dependency.
- No real account mutation, paid download, network load test or uncontained production profiling. Offline/disposable fakes and counting/median benchmarks are the default. Kodi/native acceptance is reported separately from mock proof.
- README/release metadata follow the repository checklist only if a release is actually prepared. No release is implied by this work.

## Task F1 — deterministic playback terminal and abort handling

**Scope:** `yawsp_app/nocturne_playback.py`, `netflix_home.py`, focused tests.

1. Resolve `wait_for_abort` before starting playback so a synchronous terminal result cannot reference an uninitialised local. Synchronous `started → ended` must return `restore`; `started → stopped` must remain restored without an extra ended pump.
2. Record the event that causes the first transition from `waiting` to `restore` while holding the condition lock. Do not let duplicate terminal events replace this cause.
3. Only a first terminal cause of `ended` schedules the single 0.5 native GUI-teardown pump. `ended → stopped` preserves `[0.1, 0.5]`; `stopped → ended` preserves `[0.1]`.
4. If the additional pump reports Kodi abort, return `exit` immediately rather than feeding abort through the absorbing terminal state. No restored window or new activation may be created.
5. Preserve same-Player start/callback ownership, 0.1 native callback pump outside the condition lock, false/silent start exit, no replay, and latest-snapshot repeat behavior.

**RED scenarios:** immediate ended; both terminal orders; abort during 0.5; error after ended; repeated playback and abort resources in `netflix_home`.

## Task F2 — native click versus future SELECT ownership

**Scope:** `yawsp_app/netflix_window.py`, Webshare/native click regressions.

When `onAction(SELECT)` arrives, consume `_native_select_control` exactly once. Suppress only the duplicate event when it still names the currently focused control. If deferred detail focus moved to CTA, an old file-control marker cannot suppress the new CTA action.

**Required proofs:**

- file keyboard/native `onClick` followed by matching SELECT opens detail once and does not play;
- mouse `onClick(file)` with no matching SELECT followed by CTA SELECT performs exactly one stream resolution and close;
- subsequent deduplicated input cannot cause a second close/play;
- navigation and deferred `SetFocus(1005)` semantics are unchanged.

Native mixed mouse→keyboard acceptance remains a separate gate after mocks are green.

## Task P1 — presentation transactions and grid geometry reuse

**Scope:** `netflix_window.py`, `netflix_grid_view.py`, grid/presentation tests.

1. Apply all rails belonging to one loading/completion group before the final render. `_finish_read_group()` must not render after every `_present_rail()` and then render once more through `_reset_rails()`.
2. Loading starts and snapshot restore use the same transaction principle: no cross-callback partial intermediate GUI rebuild; boundary/focus application and lazy registration remain deterministic.
3. Cache/reuse `GridDocument` only for a matching explicit structural signature (screen/file mode, rail/section identity and ordering, statuses, card counts/virtual heights). Every stale/invalid signature rebuilds it.
4. Preserve viewport clamp, visible-row identities, lazy source registration order, hero metadata/action signatures and all focused targets.

**Baseline:** current group start/completion/restore render counts and block construction counts. **Target:** one coordinated render per group/restore and no document rebuild on a pure focus-only path with an unchanged structural signature. Regression checks compare full presentation state, not only call counts.

## Task P2 — semantic native-slot updates

**Scope:** `NativeGridRenderer`, renderer/window tests.

Replace unconditional blank-and-refill with bounded semantic per-slot reconciliation. Cached setter state is internal to the renderer and initially unknown, so the first render performs every required update. Existing `_hide_cards()` remains available as a correctness reference for new-type/layout resets.

Only native slots whose kind/target/content changed have old visuals cleared. Every visible slot then receives its exact required state. Position/size/label/image/visibility setters are deduplicated only when the previous committed value is identical; retained slot target maps are rebuilt each render. A failed setter invalidates the corresponding cache entry rather than pretending success.

**Invariants:** maximum 36 card + 12 file slots, no visual leftovers on type change/removal, correct hidden and partial placements, sound focus-frame/scrollbar updates, no image churn for unchanged slot state. Test a full render, focus-only render, scroll, reused identity, card↔file/status transitions, empty rails and close/clear paths.

**Baseline:** one unconditional hide = 442 setters plus visible updates. Report committed setter counts before/after by operation; no frame-rate claim from setter counts alone.

## Task P3 — detached immutable model without redundant third copy

**Scope:** `nocturne_operation_coordinator.py`, payload tests.

Keep provider→worker detachment. On GUI drain, retain that already detached outcome in read-only diagnostic history and create the independent GUI handout clone from it. Delete the extra history clone. Reading `presented_history` still clones defensively.

Provider/worker history, GUI-applied payload and history returned to callers must remain independently detached. Stale outcomes never enter presentation history. Preserve one-consume/one-ACK, reverse completion ordering and close behavior.

**Baseline:** 500 cards produce 1,500 Card clones, 1,000 of them two GUI copies. **Target:** 1,000 total, 500 GUI copies, with alias/mutation tests proving boundaries. History limits belong to Task P5 and stay separate from this semantic change.

## Task P4 — generation-fenced asynchronous Webshare actions and watched mutation

**Scope:** `netflix_window.py`, `netflix_providers.py`, `webshare_operations` only if needed for detached results, `nocturne_operation_coordinator.py` intent allowlist, focused action tests.

Move direct Play resolution, Webshare queue/history mutations and watched mutation out of the GUI callback into window-owned bounded operations. Do not start another executor, remove necessary revalidation, or call a plugin play URL.

### Transport to GUI

Every action returns a detached, frozen, non-sensitive `ActionReceipt` as its public coordinator outcome: exact action/identity plus a typed success/failure reason. It contains no URL, Cookie, token, header, provider exception text or Kodi/native object. Only that receipt may enter `_presented_history` and P3/P5 cloning/retention.

A successful Play has a separate **single-owner, single-use private handoff** keyed by the exact accepted action intent. It holds the resolved stream path, label and immutable playback metadata in worker/process memory only. It is outside the general outcome payload, presentation history, diagnostic clones, Window Properties and durable snapshots. Only the still-current originating GUI may atomically consume it once after receiving the matching success receipt. Stale completion, Back, replacement/close and terminal cleanup destroy it without logging its contents; failure creates no handoff. A duplicate/out-of-order receipt cannot consume or recreate it.

GUI applies a receipt only after all current intent/lifetime/source/presentation checks pass. For Play it atomically takes the matching private handoff, constructs the same `ListItem` mimetype/path as the current Classic path, restores/captures the initiating presentation context described below, closes once, and hands the same concrete Player the result for playback. No public network payload can bypass the owner allowlist through an arbitrary object or URL.

### Accepted-action, lock and snapshot semantics

**Explicit product decisions:** once the user confirms Play or a queue/history/watched mutation, that operation is attempted exactly once. Back, navigation, focus changes and window close invalidate only its right to affect GUI; they do not silently rescind an accepted account mutation. A queued accepted action remains eligible to run under the bounded worker lifecycle; an already running remote action completes normally. A late result has no presentation effect on a replacement window. P6 cooperative retirement applies only to reads, never these accepted actions. Application/Kodi shutdown remains best-effort bounded cleanup and cannot guarantee a not-yet-started remote action, which must be reported honestly rather than as completed.

While any conflicting Play/mutation is pending, further conflicting Play/mutation requests are ignored until the matching public receipt is handled. They are not replaced or coalesced into two remote operations. Focus movement, Back, navigation and unrelated informational actions do not replace or cancel the accepted action. Successful late Play therefore cannot launch after Back/close or into a replacement window. The pending marker is cleared only by its exact terminal receipt/cleanup identity, never by an unrelated focus event.

The Play snapshot is captured at invocation, before asynchronous resolution: it preserves the originating file/detail presentation, source/card identity, intended CTA focus and current scroll offset, independently of later wakeup control `59999` or subsequent focus changes. Only this invocation snapshot may be used if that exact Play is later eligible for handoff; the late native focus must never be serialized. Repeated playback continues to use the restored latest snapshot as before.

### Public feedback and failures

Receipt reasons preserve today's distinct user-visible outcomes rather than collapsing them into one generic failure: missing/expired token, link/play failure, rejected mutation, other known provider/service failure and operation-specific success. The worker returns only the typed reason; all notifications are produced on GUI using existing localization/message codes. The file detail remains usable on failure and nothing autoplays. Existing generation invalidation and lazy reloads supply fresh queue/history/files after a presentation-eligible mutation result.

The operation coordinator may allow only explicit new intent kinds/source shapes for these actions. `_valid_payload` accepts only detached frozen receipts/primitives, never secrets, Kodi objects or provider results. Private handoff entries have an explicit close/cleanup path and are never cloned. Worker failures become known failure receipts, not false success.

**Proofs:** endpoint counts identical to synchronous baseline; worker thread not GUI; blocked response prevents final handoff until released; no duplicate intent; conflicting B while A pending performs no additional remote operation; Back/close permits exactly-once accepted remote work but no late GUI effect; failure preserves the original localized notification and usable detail; token/sensitive destination never enters public payload, history, snapshots, logs or report; stale private completion is destroyed without playback; invocation snapshot does not contain `59999`; exact one close/play and resource cleanup for current success.

## Task P5 — bounded diagnostic and worker retention

**Scope:** coordinator internals and lifecycle tests.

After terminal cleanup and ACK, reap completed thread objects when they are no longer needed for joining or observable lifecycle coordination. Keep currently active/referenced workers and exact close ordering.

Store a bounded diagnostic snapshot history (default maximum 32) rather than every full historical payload. Eviction is diagnostics-only. `_seen_keys` must not be truncated merely for memory: its replay protection remains unless a separate monotonic proof can establish equivalent identity rejection. Report its primitive-key retention honestly rather than calling it an unbounded-thread or process leak.

Measure cumulative `Card` retention and worker roster before/after K=1/32/128 sequential operations. Close remains single-shot, has the existing 500 ms join budget, and returns the factual lifecycle/timeout state.

## Task P6 — retire stale readers cooperatively

**Scope:** window/coordinator generations and reader lifecycle.

When a newer generation supersedes an older registration, signal cancellation to the stale active/pending operations at that boundary rather than only at coordinator close. Do not claim noncooperative HTTP is interrupted. Queued stale entries may be reclaimed without invoking the provider; running stale readers complete their existing remote work under lifecycle fences. Newest registration gets the next available slot without exceeding current limits.

**Proofs:** pending A/B can be superseded before provider invocation, noncooperative A/B is not falsely reported cancelled, newest C starts after legitimate release, every terminal has at most one cleanup/ACK, no stale wakeup or presentation, shutdown remains bounded.

## Task P7 — coalesced wakeup scheduling

**Scope:** coordinator condition/drain dispatcher, fake wakeup ordering tests.

Maintain an outstanding-wakeup marker atomically with ready entries. The first presentable outcome schedules one native wakeup. A drain consumes every current ready outcome and clears the marker while holding the correct lock; an outcome arriving after the snapshot always schedules another wakeup. Dispatcher failure clears the marker and retains the outcome for a later existing notification/new outcome without recursively dispatching inside the worker lock. Close clears notification state and schedules no new GUI focus call.

**Baseline:** two outcomes before one drain cause two schedules; first drain has two outcomes and the second zero. **Target:** one initial schedule, one two-item drain, no empty duplicate wakeup, and no lost outcome for arrivals near the snapshot boundary. Real Kodi duplicate-focus behavior remains a native verification boundary.

## Verification and evidence requirements

1. Every task begins with its named RED tests, then reaches focused GREEN before moving on. Keep production changes limited to the named task surface.
2. Run relevant suites after each task and the full `python -B -m unittest discover -s tests` after grouped commits and at completion. No success claim from partial output.
3. Keep immutable model, destination allowlist, failed/empty states, Back/search/season/episode behavior, no autoplay, exact stop/ended/abort snapshot semantics and cleanup assertions unchanged.
4. Measure operation/native call/card counts and retained payload sizes using controlled fixtures. Use repeated medians/min–max for CPU measurements on the stated Windows CPython environment; no arbitrary shared-hardware timing pass/fail gate.
5. Re-run 500-card grid geometry as a guard, not as proof of GUI latency. Save concise evidence in `docs/verification/2026-11-30-nocturne-functional-performance-remediation.md`, including discarded/invalid fixture runs rather than presenting them as product failures.
6. Perform independent read-only reviews at the functional boundary and after performance changes. Resolve every Critical/Important finding with its own RED regression and re-review.
7. Rebuild deployment archives only after full verification. Native acceptance of mixed input, Stop, real playback, natural end, abort/shutdown, actual transport fault/retry and UI responsiveness requires a separate safe user-approved run. It is never inferred from mocks.

## Commit boundaries

1. F1/F2 playback and mixed-input correctness.
2. P1 transactional presentation + P2 native reconciliation (kept as separately measured commits if the interaction is too broad).
3. P3 payload cloning separation.
4. P4 asynchronous actions with comprehensive lifecycle regressions.
5. P5/P6/P7 coordinator retention, cancellation and wakeup semantics.
6. Documentation, final verification and exact-source archives after all reviews pass.

No commit includes generated diagnostics, real credentials, benchmark screenshots with private data, or unrelated/protected documents.
