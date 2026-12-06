# Nocturne Remote Router Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Replace fragmented Nocturne remote decisions with one deterministic router and fix all 14 audited navigation, focus, event, retry, restore and feedback defects without changing the visual renderer or direct file playback contract.

**Architecture:** Add a pure Python router that normalizes native input and returns explicit navigation commands. `NativeNetflixWindow` remains the Kodi adapter: it supplies visible targets and presentation identity, executes router commands, performs provider operations, and keeps the existing grid renderer and private playback handoff.

**Tech Stack:** Python, `unittest`, Kodi WindowXML, existing Nocturne grid/session/operation-coordinator modules, PowerShell on Windows.

**Spec:** `docs/superpowers/specs/2026-12-06-nocturne-remote-router-design.md`

## Global Constraints

- No push, tag or GitHub release; create a local test ZIP only after all implementation and documentation checks pass.
- Keep existing visual geometry, `NativeGridRenderer`, virtual grid document, bounded slot pool and resolved-playback handoff.
- First new action-only Enter on a file-row must start one resolved playback and preserve exact presentation restore.
- One Click → SELECT echo must never activate the destination screen; never use a deferred-file-activation exception.
- SELECT correlation starts at `0.250` seconds with injected monotonic clocks, no timer thread, and immediate reset on independent input; treat this as a tunable value, not measured Kodi behavior.
- Notification `59999` drains work but never becomes stable user focus.
- Loading is inert; retry reloads only its failed source/rail with the original parameters.
- Settings restarts only pending/invalidated reads needed by the current screen; independently successful rails are not needlessly reloaded.
- Existing dependencies and supported Kodi/Python compatibility remain unchanged; production code and comments stay in English.
- Preserve user-modified `2026-11-26-netflix-alternative-ui*.md`, existing untracked plans and old ZIPs.
- Unit/mock success is not native Kodi proof; the final report must state the TV acceptance boundary explicitly.

## Review Focus

- Native SELECT echo can be absent or delayed beyond `250 ms`; prove bounded recovery and never claim universal native timing. Covered by Task 1 clock/expiry tests and final TV checklist.
- Notification/reentrant callbacks can arrive during initialization, drain and close; never resurrect focus or start operations after close. Covered by Task 2 lifecycle tests.
- Async refresh can remove the selected card or shorten a partial row; choose the nearest visible target without mismatching controller, hero and slot identity. Covered by Task 3 replacement tests.
- Retry must preserve empty queries, offset/category/sort and collection identity without duplicate intents. Covered by Task 4 parameter and count assertions.
- Settings can change credentials and callbacks can be reentrant; return must schedule exactly one replacement read per invalidated source and no stale result may be applied. Covered by Task 6 lifecycle tests.

---

### Task 1: Pure Remote Event Router and Atomic SELECT Handling

**Files:**
- Create: `yawsp_app/nocturne_remote_router.py`
- Create: `tests/test_nocturne_remote_router.py`
- Modify: `yawsp_app/netflix_window.py:2276-2323,2480-2516`
- Modify: `tests/test_netflix_webshare.py` (native Click → SELECT and action-only scenarios)

**Interfaces:**
- Produces `RemoteRouter(clock, select_echo_window=0.250)` with mutable correlation state only.
- Produces `note_click(control_id, screen, epoch)` returning an opaque click token.
- Produces `should_suppress_select(screen, epoch)` returning `True` only for the one unexpired echo, consuming it exactly once.
- Produces `cancel_select_echo()` for every independent directional/page/wheel/back/click event.
- Produces `RouteCommand(kind, target=None)` values consumed by later directional tasks: `FOCUS`, `ACTIVATE`, `BACK`, `SCROLL`, `NOP`.

- [ ] **Step 1: Write failing pure-router and WindowXML tests**

Test names and required assertions:
- `test_click_select_echo_is_consumed_once_and_cannot_cross_epoch`
- `test_action_only_select_activates_current_file_once`
- `test_every_independent_scroll_cancels_pending_echo` for IDs `5`, `6`, `104`, `105`
- `test_missing_echo_never_suppresses_select_after_250ms`
- `test_missing_echo_before_250ms_is_natively_ambiguous_but_bounded` using fake clock values `0.0`, `0.249`, `0.250`
- `test_queue_history_click_select_never_plays_first_file`
- `test_retry_click_select_never_plays_first_file`
- `test_movie_results_first_new_action_only_enter_still_plays_once`

Use a `FakeClock`; do not sleep. Model the paired native callbacks explicitly in paired-event tests and use no prior click in action-only tests.

- [ ] **Step 2: Run the focused tests and verify the regressions fail**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare.NetflixWebshareTests.test_queue_history_click_select_never_plays_first_file tests.test_netflix_webshare.NetflixWebshareTests.test_retry_click_select_never_plays_first_file -v`

Expected: missing router plus existing deferred-file activation failures. Keep an unchanged action-only direct-play control test green; never manufacture a failure for the preservation case.

- [ ] **Step 3: Implement the pure router and replace the legacy SELECT gate**

Inject `time.monotonic` through the constructor. `note_click` replaces any previous token; directional/page/wheel/back and a new click cancel the token before handling. A suppressed echo returns `NOP` without dispatch. Remove `_native_select_screen` remnants and `deferred_file_activation`; route native action translation through one method. Do not add timers or worker threads.

- [ ] **Step 4: Verify focused behavior and related Window/Webshare tests**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q`

Expected: `OK`; compare provider call counts so no duplicate query/play occurs.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/nocturne_remote_router.py yawsp_app/netflix_window.py tests/test_nocturne_remote_router.py tests/test_netflix_webshare.py
git commit -m "fix(nocturne): route native select events atomically"
```

### Task 2: Notification Focus Lease and Lifecycle-Safe Drain

**Files:**
- Modify: `yawsp_app/nocturne_remote_router.py`
- Modify: `yawsp_app/netflix_window.py:440-446,2255-2274`
- Modify: `tests/test_netflix_window.py` (WindowXML focus double)
- Test: `tests/test_nocturne_remote_router.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Consumes router `RouteCommand` and existing operation drain.
- Produces `note_focus(control_id)` that records only valid stable focus, never `59999`.
- Produces `restore_focus_after_notification(current_focus_id, resolve_valid_focus)` returning the last still-valid stable control or router fallback.
- Window method `_drain_and_restore_remote_focus()` must drain once and restore only when native focus is still `59999`.

- [ ] **Step 1: Make the native double perform real `setFocusId(59999)` and write failing tests**

Add tests `test_empty_and_error_collections_restore_focus_after_sentinel_for_all_arrows`, `test_failed_playback_restores_file_after_sentinel`, `test_notification_during_init_and_after_close_is_safe`, and `test_user_focus_during_drain_wins_over_stale_lease`. Drive actual `setFocusId(59999)`, not merely `onFocus(59999)`. Assert focus/target/selected identity after Up/Down/Left/Right.

- [ ] **Step 2: Verify failure before implementation**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare.NetflixWebshareTests.test_empty_and_error_collections_restore_focus_after_sentinel_for_all_arrows tests.test_netflix_webshare.NetflixWebshareTests.test_failed_playback_restores_file_after_sentinel -v`

Expected: focus remains `59999` and arrows are inert; closed-window test must not reopen work.

- [ ] **Step 3: Implement stable focus tracking and post-drain restoration**

Store the last valid focus separately from transient native notification focus. Drain before restoring; do not overwrite a newer user focus acquired during drain. Revalidate control ID/target identity after async presentation changes. Never call back into closed controls and never start an operation from notification focus.

- [ ] **Step 4: Run the complete Window interaction scope**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q`

Expected: `OK`, including queue/history errors, empty states and failed direct playback.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/nocturne_remote_router.py yawsp_app/netflix_window.py tests/test_nocturne_remote_router.py tests/test_netflix_window.py tests/test_netflix_webshare.py
git commit -m "fix(nocturne): restore stable focus after notification drain"
```

### Task 3: Directional Route Map and Identity-Preserving Async Focus

**Files:**
- Modify: `yawsp_app/nocturne_remote_router.py`
- Modify: `yawsp_app/netflix_window.py:562-623,685-759,1031-1074,1284-1533`
- Modify: `tests/test_netflix_window.py` (multi-row fixtures and controlled intent completion)
- Modify: `tests/test_netflix_webshare.py`

**Interfaces:**
- Router consumes `PresentationRouteState(screen, epoch, focus_id, selected_target, navigation_targets, action_targets, grid_targets, more_targets, status_roles)`; lightweight immutable value objects are allowed.
- Produces `route_direction(direction, state) -> RouteCommand` and `reconcile_focus(state, preferred_target=None) -> RouteCommand`.
- Window supplies visible target maps and applies `FOCUS`, `ACTIVATE`, `SCROLL`, `NOP`; pure grid movement continues via `move_grid_target`.

- [ ] **Step 1: Add failing async, directional and replacement tests**

Use at least 8 unique cards per rail. Deliver lower `top_rated_*` before upper `popular_*`; assert the focused slot target equals controller target and hero after every completion. Add:
- `test_reverse_rail_completion_preserves_visible_selection`
- `test_navigation_focus_survives_movies_series_search_and_watchlist_load`
- `test_cta_focus_survives_load_when_action_remains`
- `test_removed_card_and_short_last_row_choose_nearest_visible_identity`
- `test_first_empty_status_up_skips_to_navigation`
- `test_utility_card_without_cta_up_reaches_navigation`
- `test_first_visible_card_still_reveals_hero_then_cta_then_navigation`.

- [ ] **Step 2: Run focused tests against old fragmented focus logic**

Run:
`python -B -m unittest tests.test_netflix_webshare.NetflixWebshareTests.test_reverse_rail_completion_preserves_visible_selection tests.test_netflix_webshare.NetflixWebshareTests.test_navigation_focus_survives_movies_series_search_and_watchlist_load tests.test_netflix_webshare.NetflixWebshareTests.test_first_empty_status_up_skips_to_navigation -v`

Expected: model/slot mismatch, stolen top-nav focus, or inert Up exactly as audited.

- [ ] **Step 3: Centralize directional routing and reconciliation**

Move `_step_navigation`, `_step_actions`, `_step_rail`, `_step_grid_horizontal`, More navigation and focus fallback decisions behind the router API. Keep renderer calls in the Window adapter. Supply `loading`, `error`, `empty-actionable`, and `empty-inert` status roles. Reconcile model → scroll/render → slot target → native focus atomically; do not retain the old correction that simply gives up when a selected target has no slot.

- [ ] **Step 4: Verify both layout families and directional scope**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q`

Expected: `OK`; parse both `NetflixHome.xml` and `NetflixFontsetHome.xml` in existing metadata/UI tests without hard-coded test-only focus IDs in production routing.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/nocturne_remote_router.py yawsp_app/netflix_window.py tests/test_nocturne_remote_router.py tests/test_netflix_window.py tests/test_netflix_webshare.py
git commit -m "refactor(nocturne): centralize directional focus routing"
```

### Task 4: Inert Loading, Scoped Retry and Recoverable Search Errors

**Files:**
- Modify: `yawsp_app/nocturne_remote_router.py`
- Modify: `yawsp_app/netflix_window.py:837-905,1535-1574,2022-2171`
- Modify: `tests/test_netflix_webshare.py`

**Interfaces:**
- Router distinguishes `LOADING`, `RETRY`, `EMPTY_QUERY`, `EMPTY_INERT`; activation of `LOADING` returns `NOP`.
- Window keeps restart descriptors `(kind, source_key, indices)` per failed rail; a single-rail retry starts only that descriptor.
- Search error presentation uses a retry rail/section separate from a content utility rail/section, so utility activation never inherits another section's error status.

- [ ] **Step 1: Write failing loading/error/retry tests**

Add:
- `test_enter_on_file_loading_does_not_open_dialog_or_start_search`
- `test_search_menu_error_has_working_retry_and_live_utility_cards`
- `test_retry_preserves_query_offset_category_sort_and_collection`
- `test_retry_reloads_only_failed_rail_preserving_successful_rails`
- `test_empty_query_and_empty_collection_follow_distinct_activation_roles`.

Block workers with events as in the audit; assert `ask_calls`, started workers and `searches` before release.

- [ ] **Step 2: Verify failures and count exactly one unintended second search**

Run:
`python -B -m unittest tests.test_netflix_webshare.NetflixWebshareTests.test_enter_on_file_loading_does_not_open_dialog_or_start_search tests.test_netflix_webshare.NetflixWebshareTests.test_search_menu_error_has_working_retry_and_live_utility_cards -v`

Expected: loading starts a second query; search error utility activation is a no-op or retry is unreachable.

- [ ] **Step 3: Implement role-based activation and independent restart descriptors**

Classify status before activation. Wire retry branches for `search`, discovery, watchlist, files, queue/history, seasons and episodes without repeating successful sources. Represent Search error retry separately from utilities while retaining current visual renderer capabilities. Keep existing localized errors and generic notifications.

- [ ] **Step 4: Run search, async and window suites**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q`

Expected: `OK`; pending loading and Click → SELECT produce no duplicate work.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/nocturne_remote_router.py yawsp_app/netflix_window.py tests/test_netflix_webshare.py
git commit -m "fix(nocturne): make loading inert and retries recoverable"
```

### Task 5: Navigation Identity, Show More Origin and Search Utility Back

**Files:**
- Modify: `yawsp_app/nocturne_remote_router.py`
- Modify: `yawsp_app/netflix_window.py:708-905,1123-1175,1345-1533,1736-1756,2419-2429`
- Modify: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Produces `navigation_for_screen(screen, detail_origin, detail_source_key)` returning `2001–2008`.
- Window `open_show_more(section_index)` forwards the source `rail.key`; category restore accepts an explicit preferred rail key.
- Window utility activation passes `origin="navigation"` or `origin="search"`; only the latter pushes a restorable Search presentation.

- [ ] **Step 1: Add failing identity and Back tests**

Add:
- `test_queue_history_active_navigation_and_cta_up_match_2006_2007`
- `test_popular_show_more_selects_popular_destination_for_movies_and_series`
- `test_top_rated_show_more_still_selects_top_rated`
- `test_search_utility_back_restores_search_selection_then_back_continues`
- `test_navigation_utility_back_retains_top_level_home_convention`.

- [ ] **Step 2: Verify current misrouting**

Run:
`python -B -m unittest tests.test_netflix_webshare.NetflixWebshareTests.test_queue_history_active_navigation_and_cta_up_match_2006_2007 tests.test_netflix_webshare.NetflixWebshareTests.test_popular_show_more_selects_popular_destination_for_movies_and_series tests.test_netflix_webshare.NetflixWebshareTests.test_search_utility_back_restores_search_selection_then_back_continues -v`

Expected: Search instead of Queue/History, top-rated instead of popular, Home instead of Search.

- [ ] **Step 3: Implement explicit origin and route identity**

Update active navigation and its colors together. Replace inherited numeric rail fallback for Show more with preferred rail identity; keep matching-card restoration only within the intended rail. Save one Search history frame for utility-card activation without creating a Back cycle.

- [ ] **Step 4: Run the interaction suite**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q`

Expected: `OK`, including eight-item top-nav Left/Right and Home hero paths.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/nocturne_remote_router.py yawsp_app/netflix_window.py tests/test_netflix_window.py tests/test_netflix_webshare.py
git commit -m "fix(nocturne): preserve navigation and utility origins"
```

### Task 6: Settings Resume for Every Current-Screen Read

**Files:**
- Modify: `yawsp_app/netflix_window.py:634-683,761-905,1993-2171`
- Modify: `yawsp_app/nocturne_operation_coordinator.py` only if restart descriptors cannot be retained in the Window adapter
- Modify: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Produces Window `_restart_invalidated_screen_reads()` returning the number of newly scheduled intents.
- Restart descriptors cover Home previews/discovery, Movies/Series, Watchlist, Search, Webshare, Queue/History, seasons and episodes.
- Settings returns into the same current screen/focus identity and schedules each required replacement once.

- [ ] **Step 1: Add a parameterized failing Settings test for every screen**

Start each read blocked, open Settings, release the old worker, return, and assert: new intent count is exactly one per required source, new result is applied, no `loading` remains, old result is discarded, and the old successful independent rail was not restarted. Include changed fixture tokens/results to prove the new read is used. Add `test_settings_reentrant_callback_does_not_duplicate_restart`.

- [ ] **Step 2: Verify the current terminal-loading failure**

Run:
`python -B -m unittest tests.test_netflix_webshare.NetflixWebshareTests.test_settings_resume_restarts_current_screen_reads -v`

Expected: stale result discarded and current screen remains loading; Queue/History no independent retry exists.

- [ ] **Step 3: Retain restart descriptors and resume after Settings closes**

Keep descriptors only for current-screen unresolved/invalidated reads. `_open_settings()` invalidates first, calls native Settings, then schedules replacement reads in the new epoch if the window is still open. Do not restart successful independent rails or create duplication in reentrant callbacks.

- [ ] **Step 4: Run lifecycle and Window suites**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window tests.test_nocturne_operation_coordinator -q`

Expected: `OK`, including blocked, reentrant, cancelled and late-completion coordinator cases.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/netflix_window.py yawsp_app/nocturne_remote_router.py yawsp_app/nocturne_operation_coordinator.py tests/test_nocturne_remote_router.py tests/test_netflix_window.py tests/test_netflix_webshare.py
git commit -m "fix(nocturne): resume current reads after settings"
```

### Task 7: Playback Feedback, Queue Label Semantics and Public CTA Coverage

**Files:**
- Modify: `yawsp_app/netflix_window.py:1200-1249,1582-1713,1864-1977,2430-2479`
- Modify: `yawsp_app/nocturne_session.py` only if presentation membership metadata must change; prefer deriving Queue semantics from origin
- Modify: `tests/test_netflix_webshare.py`

**Interfaces:**
- Produces one `file_queue_operation(card)` decision used by both label and mutation dispatch.
- Queue + unknown membership resolves to `dequeue` and the existing `30484` label; History/files retain their defined add/remove semantics.
- `link_failure` uses the existing localized `30107` notification without secrets and preserves the file/focus for explicit retry.

- [ ] **Step 1: Add failing semantic tests and remove private-detail shortcuts from public-action tests**

Add:
- `test_link_failure_notifies_and_preserves_focus_for_retry`
- `test_queue_restore_and_settings_label_match_dequeued_mutation`
- `test_file_info_download_and_queue_actions_are_reachable_through_public_cta_routes`
- `test_history_remove_action_is_reachable_without_private_open_detail`
- preservation controls for successful direct playback, exact snapshot and Back after playback recreate.

Assert actual provider mutation tuples, built-in commands, labels, notifications and focus IDs.

- [ ] **Step 2: Verify silent failure, reversed label and public-path gaps**

Run:
`python -B -m unittest tests.test_netflix_webshare.NetflixWebshareTests.test_link_failure_notifies_and_preserves_focus_for_retry tests.test_netflix_webshare.NetflixWebshareTests.test_queue_restore_and_settings_label_match_dequeued_mutation tests.test_netflix_webshare.NetflixWebshareTests.test_file_info_download_and_queue_actions_are_reachable_through_public_cta_routes -v`

Expected: empty notifications, add-label/dequeue mismatch, and no private-detail setup in the new public tests.

- [ ] **Step 3: Unify mutation decision and notify failed links**

Derive both CTA text and operation from a single helper. Treat unknown Queue membership consistently as dequeue without changing real membership facts. Notify `30107` for `link_failure`, then use the Task 2 focus restoration path. Leave successful private resolved playback unchanged.

- [ ] **Step 4: Run all Window and session tests**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window tests.test_nocturne_session -q`

Expected: `OK`; playback success still closes once and private links never enter public history.

- [ ] **Step 5: Commit**

```powershell
git add -- yawsp_app/netflix_window.py yawsp_app/nocturne_session.py tests/test_netflix_webshare.py
git commit -m "fix(nocturne): align playback feedback and queue actions"
```

### Task 8: End-to-End Remote Matrix, Documentation and Test Archive 2.3.3

**Files:**
- Modify: `tests/test_nocturne_remote_router.py`, `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`
- Create: `docs/verification/2026-12-06-nocturne-remote-router.md`
- Modify: `addon.xml`, `README.md`, `TECHNICAL.md`, `tests/test_documentation.py`
- Create locally, do not commit: `plugin.video.yawspreloaded-2.3.3.zip`

**Interfaces:**
- Consumes all previous router/window behavior.
- Produces reproducible test evidence, a native TV checklist and an offline verified installation ZIP; no claim of native success before the user performs it.

- [ ] **Step 1: Add deterministic full-navigation scenario coverage**

Run seeded sequences over Home, Movies, Series, Watchlist, Search, Queue, History, detail, seasons, episodes and files with arrows, OK, Back, page/wheel, loading/error, empty/partial rails and sentinel focus. Assert no hidden stable focus, target/selected mismatch, looped Back, duplicate query/play/mutation, or no-op actionable control. Include no-echo/early/late SELECT cases with fake clocks, while recording native timing as unverified.

- [ ] **Step 2: Run focused plus complete project verification**

Run:
`python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q`
`python -B -m unittest discover -s tests -q`
`git diff --check`

Expected: every command exits `0`; full suite reports `OK (skipped=3)` unless a separately explained legitimately changed skip count exists. Release must not be described as verified on TV.

- [ ] **Step 3: Perform independent read-only review of the full router branch**

Dispatch a fresh reviewer with the approved spec, plan and complete diff. Require findings with exact file/line and reproduction; address every Critical/Important issue through new failing tests before release. Record reviewer limitations and verification evidence in `docs/verification/2026-12-06-nocturne-remote-router.md`.

- [ ] **Step 4: Update release-facing documentation to actual behavior and version 2.3.3**

Update `addon.xml` version/news, README badge/features/install link/version/archive name, TECHNICAL router/event/focus/retry semantics and documentation version tests. Keep native timing explicitly unverified in verification docs. Review all user-visible changes since the previous release, not only the router headline.

- [ ] **Step 5: Verify documentation/release contracts and commit**

Run:
`python -B -m unittest tests.test_documentation tests.test_metadata tests.test_release_verification -q`
`python -B -m unittest discover -s tests -q`
`git diff --check`

Commit only reviewed implementation/docs files:
`git commit -m "docs(nocturne): document remote router verification"`

- [ ] **Step 6: Build and inspect the offline test ZIP**

Run the repository `scripts.verify_release.verify_release` entry point from Python, then independently assert CRC, unique members, `addon.xml` version `2.3.3`, every archive byte equals its HEAD runtime source, and no tests/docs/cache/private files are included. Record archive size and SHA-256. Ensure `git diff --quiet HEAD -- <runtime paths>` passes before hashing.

- [ ] **Step 7: Deliver native TV checklist without publishing**

Provide the ZIP link, commit, test evidence, checksum and the exact high-risk TV checks: single-open Queue/History without autoplay, first new file Enter direct playback, sentinel/error recovery, Search retry, Settings resume all screens, queue label/action, reverse loading, Show more identity, Page/scroll-select, playback restore and Back. Do not tag, push, or claim a perfect native result until the user confirms those checks.

## Plan Self-Review

- Spec coverage: Tasks 1–7 map every audited defect; Task 8 maps full matrix, docs, independent review, archive and native acceptance.
- Interface consistency: `RemoteRouter`, `RouteCommand`, presentation target maps, notification lease and retry descriptors are introduced before use.
- Preservation controls: direct playback, Movie/TV/episode paths, Back, private playback, renderer and both XML layouts have explicit guard tests.
- Review focus: each of the five risk classes has a named owning task and a test requirement; no empty “handle edge cases” steps remain.
- Proportion and execution: tasks are independently reviewable and committed, while final integration remains one coherent router subproject.
