# Nocturne Full Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Resolve every RA-UX issue, validate/fix RA-VIS-01 when evidence identifies it, prevent GUI-blocking I/O without lifecycle loss, and repeat native functional, visual, memory and timing verification.

**Architecture:** Preserve current launch/lifecycle behavior, replace direct interactive waits with bounded window-owned jobs and a generation-scoped notification-focus dispatcher. Reuse detached immutable cards/rails and one-shot read contexts; no root shared as a mutable cache and no worker-driven UI or generic selector wakeups.

**Tech Stack:** Kodi 21.2 Python/WindowXML, dataclasses/frozen storage, bounded stdlib queue/thread coordination, unittest fakes, real portable Kodi/native DWM-PrintWindow verification.

**Spec:** `docs/superpowers/specs/2026-11-28-nocturne-full-remediation-design.md`, including the builder-check resolutions.

## Global Constraints

- Existing linked worktree and all previous uncommitted changes preserved. No commit, merge, push, tag, release or installer without separate authorization.
- Clone and external assist scripts are allowed only in the approved external audit directory; production edits are limited to files named below. Main profile/host firewall are never edited.
- Preserve immutable `Card`/`Rail`, deep detachment, refresh deadlines, peer validation, binary/service revision checks, normal ACTIVATION/font cleanup and client-close behavior.
- Worker threads never obtain or call WindowXML controls. Production synthetic completion must not use `Action(Select)` or call primary media. It uses a drain-only notification focus; close-lifetime fencing wins over any enqueued input.
- New UI async work is read/read-refresh only (`previews`, ordinary/maual watchlist, discovery, seasons, episodes, Webshare search/collection). `mark_watched`, queue/dequeue/remove-history, settings, search-history and direct `RunPlugin` remain synchronous.
- Exactly one consume+ACK for each terminal, including stale/closed/failed results. Send token/generation/operation identity to compare; a stale result is not silently discarded.
- Shared root document is confined to one bounded, pure render phase and per-category results remain detached. No reuse after service/mutation/identity change.
- Cap own workers/pending jobs; no new resident global service or bundled third-party thread library. Worker lifecycle failure cannot be green merely because daemon may linger.
- The new nonblocking TMDB `poll_if_terminal` must not call private blocking `_read_result` and must preserve metadata/digest/1 MiB checks and ACK once behavior.
- Full native I/O always exercises the ordinary production handoff and one real 15-second playback + stop, not harness `PlayMedia` bypass.
- Full suite/negative unit tests and native matrix are mandatory. Count results rather than assert them in advance. Old evidence is preserved rather than renamed into fresh proof.

## Review Focus

1. **Genuine user select overlapping a notification-control wakeup.** A worker continuance cannot consume or duplicate that real action; Task 6 adds proof using one real click and no ghost select.
2. **Object close or window activation change before a wakeup arrives.** Late delivery may terminate still owned lifecycle only; it must never redraw another window or submit/Prewatched another result; Task 6 tests close/lifetime-winning/no-active-owner branches and worker join.
3. **First and later categories may learn the account at different times.** Sharing must not decode the second category prematurely; Task 3 probes both warm/preinitialized and unresolved/missing-account exact sequential fallback. Task 4 adds post-service watched validation freshness.
4. **New immutable state hidden by the same card/rail identity.** Locale, retry flag, detail origin, placeholder, pagination and in-place queue membership changes must rebuild only relevant content—never preserve empty/stale pixels; Task 4 pins the full computed outputs and None transitions.
5. **Termination during uncancellable provider behavior.** A forbidden-daemon escape does not manufacture completed lifecycle; Task 6 tests deadline failure, `is_alive()==False` for real pool ownership and preserved ACK, with state emitted instead of a false clean exit.
6. **Nonblack but corrupted glyph frame.** Improved renderer is no substitute for source/local pixel analysis. Task 9 requires geometry-bounded and shadow/control diagnostic evidence before any font modification; Task 10 requires a clear unresolved explanation if the diagnosis stays open.

---

### Task 1: Interactive watchdogs, empty focus and search-icon semantics

**Files:**
- Modify: `yawsp_app/netflix_window.py:613-615,953-966,1070-1105`
- Modify paired layouts: `resources/skins/default/720p/NetflixFontsetHome.xml`, `NetflixHome.xml`

**Interfaces:**
- Existing: `_handle_click(controlId)`, `_focus_after_actions(previous_focus)`, `_primary(card)` and `_update_action_buttons()`.
- New protocol: Refresh opens existing `self._show_watchlist(manual_refresh=True)` with no hero; play icon `control_id=1013` is visible only when actual file is playable.

- [ ] **Step 1: Create failing interactive/navigation tests**

Add to `tests/test_netflix_webshare.py` and `tests/test_netflix_window.py`:

- `test_empty_watchlist_refresh_is_actionable_without_card`: remove personal files, enter watchlist, assert visible+focusing `1008`; record `_show_watchlist` call with `manual_refresh=True` and verify call occurs despite `hero is None`.
- `test_original_detail_survives_webshare_back`: movie detail -> `_handle_click(1005)` for Webshare -> `Action(Back)` and assert restored detail card/original screen/focus not top-level Home.
- `test_init_with_only_empty_rails_uses_action_navigation`: asserts `onInit` final `getFocusId()==2001` rather than disabled 5001.
- `test_webshare_primary_uses_search_except_real_file_play`: for movie/episode/saved query vs file, evaluate control `1013.visible == (card.media == "file")`, without altering labels/onClick action.

- [ ] **Step 2: Run only these new tests and observe correct RED**

Run: `python -m unittest tests.test_netflix_webshare tests.test_netflix_window.NativeWindowTests -v`

Expected: missing/no refresh, Back returns Home, missing startup action focus, current primary icon also shows on non-file search cards.

- [ ] **Step 3: Apply narrow UX edits**

Update Refresh placement only; preserve detail before `_show_webshare_results` for `screen == "detail"` in addition to existing `search/files`; force `_focus_after_actions(5001)` after initial rendered `onInit` routing instead of the later unconditional 5001 alone. Gate 1013 exactly by play-capable media, without suppressing primary labels/callbacks.

- [ ] **Step 4: Verify all affected native interactive suites**

Rerun Step 2 and `python -m unittest tests.test_netflix_home tests.test_netflix_webshare tests.test_nocturne_fontset_home -v`. Expect zero failures and unchanged playback/no-extra-click APIs.

- [ ] **Step 5: Document checkpoint, no commit**

Create `docs/verification/2026-11-28-nocturne-full-remediation.md` with RED/GREEN command outputs. Do not claim initial render or synchronization performance yet.

### Task 2: Guarded loading/error rail installation

**Files:**
- Modify: `yawsp_app/netflix_window.py:114-200,285-343,825-840,931-942,390-407`

**Interfaces:**
- Produces: safe `_build_read_rail(source, read)` existing Rail shape; `status="loading"` set before local workers allowed in Tasks 5–7. Existing `_load_rail` completion/focus ordering is canonical.

- [ ] **Step 1: Write failing startup-exception and first-loading tests**

For each initial preview, public discovery and season opener, inject provider-fake raising `TMDBError`, then assert a localized actual/classified error rail with `status="error"`/`"configuration"` and `error=labels.text(30402)` rather than propagating from `onInit`. Test queue/readiness state still includes a useful public rail. Add cases proving a meaningful Loading rail is installed before start, in contrast with provider-success flat result afterwards. Test no wrong nonblocking claim: onInit is still synchronous at this stage and must return composed rails.

- [ ] **Step 2: Demonstrate RED with fallible preview/read tests**

Run: `python -m unittest tests.test_netflix_window.NativeWindowTests -v`

Expected: unhandled exception and missing appropriate loading-start payload.

- [ ] **Step 3: Use safe local builders with current failure mapping**

Refactor source installation into read builders that catch **only** the same produced exception classes admitted by `_call_rail` (and current storage failures already explicit in upstream conversion), emit known localized retry/error rail without raw transport/token text. No background thread yet. Preserve public failure state if only private preview fails. Insert `_reset_rails` before read operations such that task 5 can find its loading intents rather than first blocking to discover data.

- [ ] **Step 4: Run window/webshare suites and full project suite**

Run: `python -m unittest tests.test_netflix_window tests.test_netflix_webshare -v` and `python -m unittest discover -s tests`. Read all counts; preserve the current expected skip count except actual new additions.

- [ ] **Step 5: Append checkpoint, no commit**

Append exact covered exception labels/read-before-load ordering. Do not claim asynchronous readiness before Task 5.

### Task 3: Pure invocation-scoped share of root and metadata reads

**Files:**
- Modify: `yawsp_app/json_cache.py`, `yawsp_app/watchlist_snapshot.py`, `yawsp_app/netflix_providers.py`
- Modify: `tests/test_json_cache.py`, `tests/test_watchlist_snapshot.py`, `tests/test_netflix_providers.py`, `tests/test_netflix_window.py` where read counts are observed.

**Interfaces:**
- `snapshot_root = snapshotStore.read_document()` returns the already loaded/document shape from current `AtomicJsonCache`.
- Helpers split current root via `Snapshot` scoped validation/record verification and return detached `snapshot.results`, never root itself.
- Preserve current store `refresh_state()`/`load()` in fakes via fallback in providers.

- [ ] **Step 1: Write failing exact-one-read and lifecycle-invalidations tests**

For two concrete categories track root JSON loads for warm previews = 1. Compare distinct generation/media keys, refresh deadlines, filtered rows, card normalization and per-category snapshots. Mutate the returned rows and verify shared root/other category independence.

Add: missing-account preserving original movie->show resolution sequence, current-document invalidation outside movies expected; service/manual/watched/revision interactions demand fresh reads. Include trailer/show/genre scope where read counts are available; strict genre cache behavior cannot merge with generic raw dict parsing.

- [ ] **Step 2: Run these upfront tests and observe RED ignorance**

Run: `python -m unittest tests.test_json_cache tests.test_watchlist_snapshot tests.test_netflix_providers -v`

Expected: duplicate watchlist root/document loads and premature shared category eager resolution.

- [ ] **Step 3: Implement only bounded read-context scope**

`read_document()` uses the current loader contract/defensive copies while only reading once per phase. For previews, provide a provider-compatible snapshot look-up using exact scope keys+validation records and per-call detached outputs. Fast-path full category open only if both scopes already concrete and valid. Else fall back to current code. Own local metadata read context per phase but do not publicize global root persistence or partial completed revisions.

- [ ] **Step 4: Run affected provider/snapshot/suite tests, then full suite**

Run: focused Step 2, `python -m unittest tests.test_netflix_window tests.test_netflix_webshare -v`, then full `python -m unittest discover -s tests`. Confirm failure-on-write/detachment/revision tests unchanged.

- [ ] **Step 5: Append measurements, no commit**

Record root load before/after and exact cases that must remain sequential, never market them as immutable global cache.

### Task 4: Identity-safe rail presentation and hero/action memoization

**Files:**
- Modify: `yawsp_app/netflix_window.py` around `_render_rail_controls`, `_update_hero`, `_update_action_buttons`.
- Optional pure helper: `yawsp_app/nocturne_view_state.py` for value/signature types.
- Tests: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`.

**Interfaces:**
- Per-control strong Rail reference; compare with `is`. Never hash Card art, cache by Rail.key, transfer ListItems across controls or cache localized placeholders.
- Full computed hero/action outputs; card is `detail_card` only on detail, otherwise `controller.hero`. Selection remains selected by logical `rail.key` and clamped every render.

- [ ] **Step 1: Add failing renewal/invalidation tests**

Instrument reset/addItems/setLabel/setText/setImage/scales:

- same exact `Rail` -> reuse populated `ListItem`s when position computed, while clamping selection only if target changed; no `addItems`/newCardArtwork writes.
- replacements by new Rail sharing the same `Rail.key`/count -> must rebuild; loading->content/content->empty/unbound/slot swap must not leak prior content.
- repeat same hero inputs -> no redundant hero writes. Locale change, retry generated by `_tmdb_matches` change, detail-origin change, ordered visible actions next/previous appearance, in-place queue add/discard, and card→None change must each force proper new output and source text/icon state.
- Require screen/detail effective card matches current implementation and select first usable ordering always remains original. When a placeholder becomes visible its localized content must never be masked by type-key reuse.

- [ ] **Step 2: Run focused render invalidation tests and watch RED**

Run: `python -m unittest tests.test_netflix_window tests.test_netflix_webshare -v`

Expected: complete reset/card rebuilds, unused `_herofocus`, stale membership/paging/placeholder/initial None behavior not guarded.

- [ ] **Step 3: Implement tightly scoped value caches**

Use actual current rail object identity with strong refs per physical slot. Hold required items at least as strongly as retained rail lifetime, but do not bind content across two controls. Always maintain slot-to-index mapping, title/more positions/visibility and clamped selection; avoid `selectItem` only if computed position already equals native selection. All unbound caches are dropped during resource close.

Compute existing native action output first; suppress native write only if the entire current compound value/output remains identical. Include:

- effective card identity and screen;
- current service language/rating formatting;
- TMDB operation and computed match, not just bool flag;
- selected placeholder/error/status/locale and effective source key;
- detail origin/screen effective origin;
- effective file queue-membership bool value (not set object identity);
- previous/next offsets, search error/partonomy and empty-webshare state, as needed for computed action visibility/positions/focus targets.

`None` must have its own signature and always clear stale text/image on transition to it; close/reset drops rendered refs and signatures.

- [ ] **Step 4: Run state/lifecycle tests and then full suite**

Run: focused suites plus `python -m unittest tests.test_netflix_home tests.test_nocturne_fontset -v`, finishing with full project suite. Read total additions/skip counts before checkpoint.

- [ ] **Step 5: Record read/write ratios before/after, no commit**

Document examples of an exact reused rail and a membership-origin/pagination/cache identity miss. Label these counted operations, not guesses of native GPU savings.

### Task 5: Nonblocking TMDB `begin_read` / `poll_if_terminal` lifecycle

**Files:**
- Modify: `yawsp_app/tmdb_service_client.py`
- Modify: `tests/test_tmdb_service_client.py`, `tests/test_service_client_data_pipeline.py`
- Leverage existing only: `yawsp_app/tmdb_service_protocol.py`, `tmdb_service_store.py`.

**Interfaces:**
- `begin_read(operation, arguments) -> PendingRead` literal `(job_id, waiter_id, state)`.
- `poll_if_terminal(PendingRead) -> Optional[DecodedRead]`, no sleeps or blocking `_read_result`. None means pending validly, not failure.
- `acknowledge_terminal(PendingRead)`: current per-waiter semantic exactly once; second call raises/records rejected duplicate rather than double-acking it.
- Modal-side `_add_worker_result(outcome)` only owns closed-generation cleanups and detached typed payload.

- [ ] **Step 1: Write failing client-only lifecycle tests**

Test that pending `result_candidate()` with no terminal returns `None` immediately (no `_read_result`, no monitor sleep, no 50ms loop). Use a service store fixing terminal surrogate bytes/digest and canonical code. Decode a terminal result and verify deep detachment/typed failure rather than font-style provider cancellation leaking. Acknowledge updates only one owner record and is exactly once/nonduplicative. Headers must keep job IDs in roles but no arbitrary callable callback or token URL in log.

Prove that close detaches this pending waiter but does not stop a transport worker, and an end-reader handles exact error/timeout codes without claiming completed read.

- [ ] **Step 2: Run these tests to establish RED**

Run: `python -m unittest tests.test_tmdb_service_client tests.test_service_client_data_pipeline -v`

Expected: private-blocking-only API and independent begin/poll/ack primitives unavailable.

- [ ] **Step 3: Split current `_execute` semantics without changing helpers/service behavior**

New begin obtains validated registration without joining worker. Poll uses existing candidate/meta digest and canonical bounds, returning deep detached value/error only on valid terminal outcome, retains known exception classification and keeps registration until terminal ACK/close. Bound terminal read/decode on its own measured metadata, not ad-hoc unknown latency. Existing `_execute()` remains a compatibility blocking wrapper composed from these operations, retaining retry, ACK cleanup and `AbortRequested` behavior.

- [ ] **Step 4: Run complete client/service lifecycle tests, then project suite**

Run: focused Step 2 again, `python -m unittest tests.test_tmdb_service_integration tests.test_tmdb_service_worker -v`, then `python -m unittest discover -s tests`.

- [ ] **Step 5: Document actual primitive evidence, no commit**

Record explicit pending/no-terminal/no-loop evidence, decode/ACK once evidence, recorder bounds, wait detachment and current host-service joins unchanged.

### Task 6: Notification-control coordinator and frappe worker lifecycle

**Files:**
- Create: `yawsp_app/nocturne_operation_coordinator.py`
- Modify: `yawsp_app/netflix_window.py` notification hook and `close_resources()` calls.
- Modify Nocturne XML layouts: add one zero-impact notification control, **not an interactive `<button>` charmed user CTA**.
- Create: `tests/test_nocturne_operation_coordinator.py`.

**Interfaces:**
- `Intent(sequence, generation, kind, source_key)` frozen; `Outcome(intent, payload / failure)` typed.
- `start(intent) -> bool`; `submit(outcome) -> None`; bounded local two active workers/four queue entries.
- `drain() -> list[Outcome]` happens in `onFocus` for local notification ID only, consume/ACK exactly once from lifecycle storage.
- `close()` detaches current modal waiters before the budget `CLOSE_DRAIN_BUDGET_MS=500`, then **proves** no owned workers left.

- [ ] **Step 1: Create failing dispatcher/worker termination scenarios**

Use a fake instant readiness pump, not actual network or sleeps as a fixture:

1. `start` supports allow-listed operation intents only and rejects unknown/download/generic functions.
2. Inject one genuine `SendClick` before `drain()` and assert it calls original real action once, while posted result wakes up only the notification and there is no second select/PlayMedia effect.
3. `drain()` applies current-generation result once; stale guard skips render but produces exactly one terminal consume/ACK; late duplicate cannot replay a new presentation or ACK twice.
4. Alternate title/current `Intent(source_key)`, `_queue_epoch`, object lifetime and close means another modal receives nothing and no new onInit/render/primary selection occurs.
5. Two destinations queued behind proper native ID do not forward `Action(Select)` and do not affect `native_select_control`.
6. Worker shutdown after timeout raise `WORKER_LIFECYCLE_TIMEOUT`, never normal completed lifecycle. Finished worker returns `is_alive() == False`; no wakeups can post while `resources_closed`.

- [ ] **Step 2: Run coordinator scenarios and see RED**

Run: `python -m unittest tests.test_nocturne_operation_coordinator -v`

Expected: class/API and focus notification topic do not exist yet; default output cannot safely guarantee no real user overlap/close-resident worker.

- [ ] **Step 3: Implement bounded notification-focus/data threads**

Register identity consisted of `object_lifetime/generation/intent.kind/source_key`, never use job title/media URL as compare key. Keep at most two local workers/four pending results; excess yields actionable error for the latest user intent without unbounded queue growth.

The notification control returns through a known `onFocus(notification_id)` forwarded only on the owning `WindowXML`; it drains result/ack consequences on the UI thread, then maps/revalidates before applying. On close, invalidate object lifetime first, block new submits/wakeups, then drain using existing client close while local current jobs finish cooperatively. Guarantee rejection rather than fake daemon success if still alive after 500 ms.

- [ ] **Step 4: Run these lifecycle tests plus a real native prove-safe smoke**

Run: `python -m unittest tests.test_nocturne_operation_coordinator tests.test_netflix_window -v`; optionally run an external awake/close probe preserving verified GUI-thread identity. Expected: queued native notification is received at expected handler/owner while no synthetic primary action is invoked. Record thread identities outside secret logs only if needed to distinguish UI from worker.

- [ ] **Step 5: Append lifecycle proof/no-singleton claims, no commit**

Document result ACK/stale result numbers and actual worker absence after join, not just the face of window close.

### Task 7: Offload Nocturne reads while preserving conservative presentation

**Files:**
- Modify: `yawsp_app/netflix_window.py`, `yawsp_app/netflix_providers.py`.
- Reuse: `yawsp_app/nocturne_operation_coordinator.py`, TMDB begin/poll API.
- Tests: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`, `tests/test_nocturne_operation_coordinator.py`.

**Interfaces:**
- Window interactive APIs invoke `start(Intent)`/`drain()` immediately after guarded loading presentation. Local worker maps pure normalized operation values/typed error outcomes.
- `_load_rail()` default completion mapping orders remains replacement→slots→selection→hero/focus recovery.
- `previews/open discovery/watchlist/open seasons/open episodes/Webshare_*` only read transitions. Keep synchronous `mark_watched` and queue/dequeue/history actions; direct RunPlugin routes remain outside worker routing boundary.

- [ ] **Step 1: Create failing immediate-loading/no-extra-selection tests**

Use the readiness pump in delayed-then-current mode:

- start discovery/seasons/episodes/Webshare and assert operator entry returns an installed Loading rail before result. Validate actual `screen`, `selected` and `media` only after posted outcomes.
- invoke worker outcome and assert handler notifies existing owner, builds native cards once with correct localized labels and does not create one further selection or `_update_hero` call for a finished rail.
- Start slow current intent, change Back/query/offset/account epoch, then deliver first result. Assert old outcome is only ACKed—not repopulating current frame or stealing new focus.
- For two pure concrete previews share current root through Task 3. Verify service-called manual refresh/typed data commits follow original post-load-refresh validation and never use old read root.
- Verify marker/native `close_resources()` detaches remaining clients even while user input/modal returns before terminal service response.

- [ ] **Step 2: Run all delayed-interaction types and observe RED**

Run: `python -m unittest tests.test_netflix_window tests.test_netflix_webshare tests.test_nocturne_operation_coordinator -v`

Expected: current sync GUI call rather than start/loading->typed notify mapping.

- [ ] **Step 3: Map allowed UI reads to coordinator once each**

Use existing provider values/Rails where already pure and service-side normalize; otherwise preserve exactly current provider API transforms off UI thread. Main callbacks only post intent/drain context and never invoke synchronous `load` directly. Queue/discovery epochs, retry_generation per `_discovery_retries` and search offsets/backrestoration remain independent. Webshare retains 500 limit/order/token revalidation and prior/next pagination.

Install unloading/error/retry conversions locally on owner as indicated by typed failure result; preserve usable other caches if private part fails. Do not call close/wipe media UI from a worker. Preserve `close_resources` lifetime generation and modal `onAction` native callback choices.

- [ ] **Step 4: Run new plus existing full read/navigation/lifecycle suites**

Run: `python -m unittest tests.test_netflix_home tests.test_netflix_window tests.test_netflix_webshare tests.test_nocturne_operation_coordinator tests.test_tmdb_service_client -v`, followed by full suite. Expect no regression in Back cards/store revisions/provider semantics.

- [ ] **Step 5: Append evidence of loading/nonblocking/drain/fencing, no commit**

Record explicit handler fields and data counts. Do not call completed read proof before its real field/index/label is rendered and no pointer to another screen has changed.

### Task 8: Real native functional/profiling instrumentation

**Files:**
- Create external harness extensions only beside `repeat-audit` controllers in approved external audit dir.
- Create external nonsecret event fields for operation IDs, event kind, visible marker, owner worker ID, counter values, per-frame renderer durations, raw result/bytes cardinality, CPU/RSS sampling.

**Interfaces:**
- Carry forward actual `screenshots/performance-summary` from repeat-audit baseline; new runs are additional DOT datasets. No source edits to main profile and no readable credentials/URLs in exported fields.
- Public troop metrics include `loading_visible_ms`, `content_ready_ms`, `callback_elapsed_ms`, `operation_wait_ms`, measured `decode_ms`, `preview_root_loads`, `render_resets_by_slot`, `hero_writes`, and owned worker roster close count.

- [ ] **Step 1: Add an instrumentation failing preflight**

Assert current event schema can associate intent, owner-thread identity, result direct kind and typed payload volume/cardo art without URL/title/credentials. Reject any identifier/path matching Tokens/real streams and any tag outside allow-lists. Document optional fields as a contract with skip-if-unavailable markers for native metrics Kodi cannot expose.

- [ ] **Step 2: Implement same-evaluation hooks outside production**

Reuse VM-safe wrappers from `repeat_audit_controller` but observe existing coordinator/public client result APIs rather than altering runtime decisions or enqueuing retry paths. Every observer leaves real WindowXML action order intact. Pure instrument metadata/output becomes separate `repeat-audit/full-remediation/`.

- [ ] **Step 3: Run smoke validation of the schema with real profile only**

Start one clone--production pair; intercept actual generic click event `1005` only after existing dispatch outputs. Validate readiness listener + `onFocus` semantics or keep to regular changed-state/event timeline. Assert only preserving tests emit. No screenshot no `auto-correct` belongs in the acceptance path.

- [ ] **Step 4: Record baseline equivalents for the post-change matrix**

Preserve real Home/discovery/seasoning/Webshare dims and prioritized categories from original summary: 358 file cards where the actual provider allows the same currently returned result, same active process OSL size semantics, real total callback durations vs local operation waiting separate. Document any differences in cache time/download pattern instead of comparing them as if identical.

- [ ] **Step 5: Append profiling contract, no commit**

List every externally meaningful clock field, its allowed skip-for-unavailable reason, and no-global-device-FPS conclusion ticks. No credentials/tokens/profile values in the reports.

### Task 9: RA-VIS-01 diagnostic and evidence-limited render fix

**Files:**
- Create external-only diagnostic helpers (real clone `/repeat-audit/font-probe/` with harness-specific native XML and artifact images).
- Only if evidence justifies it, modify: `yawsp_app/netflix_window.py` or paired Nocturne font/layout entry, initially via TDD.
- Update: `docs/verification/2026-11-28-nocturne-full-remediation.md`.

**Interfaces:**
- Tests first classify all anomalous pos/rows by `getPosition()`+width+height+current `font` before probing. Nothing changes user setup, host firewall or account media files.
- Deferred root cause / document proof required before changing a font measure, shadow, value or control geometry.

- [ ] **Step 1: Local-row analysis and control-identity proof**

Generate CSV/control-local donnees from existing movie-detail and matched Home captures. Use actual coordinates paired source, place in repeat-audit. Check controlling rectangle vs wrapped-row boundary vs glyph-local pattern/frame-wide. Verify runtime hashes, absence of old glyph slots/modules and actual current font while modal is open.

- [ ] **Step 2: Run minimal matched probes**

In a clone-only diagnostic XML unrelated to production layout: equal literal text/font/field/origin/background with generous height; single-line vs wrapped same width; current spacing 1.136 vs increased spacing; shadow enabled vs disabled; duplicate same-text labels at different positions. Capture DWM back-to-back pixels with identical content/genres and state-relevant spans. No font resource/file change or screenshot composition.

Compare errors at control/local row levels. Screenshot proof must be nonblack and owned, just as other native audits; meaningful definition requires manual inspection in addition to hashes.

- [ ] **Step 3: Choose only the demonstrated root cause (or explicitly keep it open)**

If clip/spacing/shadow cache issue appears directly under matched variables, add a failing production test before a narrow fix of these metrics and then a matching after capture. If native update churn/cache is implicated, test whether Task 4 signatures remove only the correct redundancy and inspect its before/after paths. If sampling supports deterministic transient repaint/timing, document where and how updates synchronize/submit instead of assuming Total Lock. Never try font-size changes as generic treatment.

- [ ] **Step 4: Match before/after diagnostic and product images**

Run initial/full UI path for same card data/architecture/mode, record both raw capture hash and manual difference. If no method isolates the cause, the spec’s narrow allowed report: RA-VIS-01 open with what was ruled out and a further discriminating experiment; it is not a bug declared fixed or papered over.

- [ ] **Step 5: Append causally scoped evidence, no commit**

Document which input differed, actual cell/grid changes vs no-effect results and whether device.tsx/frame tools solved a class or only demonstrated render mode. No new font artifact maps accessible outside clone/harness.

### Task 10: New full validation, performance comparison and independent review

**Files:**
- New external measured stage: `repeat-audit/full-remediation/` with comparable app + real source deployment records.
- Update: `docs/verification/2026-11-28-nocturne-full-remediation.md`.
- Refer to spec + ledger in the execute step messages.

- [ ] **Step 1: Verify current source and cloned runtime before execution**

Assert expected before-candidate hashes before replacement; deploy only Task 1–7 files. Keep earlier remediators' reports/raw fixtures distinguishable, no masquerade as current build. Confirm font before/clone profile by read-only and clone event active.

- [ ] **Step 2: Run complete new functional/visual/live perf matrix**

Use the same succeeded routes as repeat-audit plus new negative start and notifications close/late BACK:

1. Native Home/movie focus/Movies/Shows/detail/seasons/episodes/watchlist.
2. Origin movie detail flow → files → **Back to original detail** (unlike baseline).
3. File detail → actual ordinary Nocturne CTA → active start/progress in player.
4. One real 15-second playback, mandatory stop not before completion, **accepted only after active-player inactive and all required images valid**.

Read each PNG, filter overlap artifacts and assure no stale list content at new queue generations or second screen windows. Native DWM-and-auto fallback still guards ownership and never coordinates a foreign window PID.

- [ ] **Step 3: Capture comparable performance/responsiveness metrics**

Use identical payload counts if normalized process/provider returned them, construct metrics from real begin/poll/ack decoders rather than approximating execution or GUI frame latency. Explicitly distinguish Nocturne callback wall time from provider elapsed time; keep screenshot overhead separate. Report per-operation p values only with adequate samples; no fake p95 from two samples. Compare `preview_root_loads`, active terminal jobs, render count/resets, per-card redraws, RSS/MiB at defined checkpoints and complete-after-close owned worker count. There is no inference of FPS or definitive native memory-retention leak.

- [ ] **Step 4: Verify project integrity and fresh full suite**

Run `python -m unittest discover -s tests`, all external manager/harness checks, git diff --check and target source/group SHA checks. Count pass/skip tests again. Confirm 7/7 clone-source `quick_check`, original life/generation guard comments, Default source current font, disabled external RPC/no process, real ack-swf worker absence, no queue/history/download/setting mutation outside scope and unchanged primary profile byte/mtime scope from the prior audit.

- [ ] **Step 5: Independent whole-range critic pass**

Generate all relevant diffs while excluding unrelated pre-existing work and private profile data. Dispatch a fresh senior reviewer focused on thread identity/stale generations, conditional share logic, operation allow-list ensuring mutations remain sync, exact ack/freshness story, full input-signature invalidation, evidence-root code of worker shutdown and root visual proof. Treat every Critical/Important as fix-before-completion with its own regression proof; describe any deferred minor verbatim.

- [ ] **Step 6: Finish report from observed measurements, no commit/release**

Declare success only where both behavior and collected numbers support it, including a genuine responsive/nonblocking callback and no resident modal-owned workers. Independent review evidence is never presented as production reproduction it did not individually execute. If RA-VIS-01 remains undiagnosed, retain the real screenshot and next diagnosis step instead of claiming all performance effects are completed. Do not tag, merge, push, release or create an archive.
