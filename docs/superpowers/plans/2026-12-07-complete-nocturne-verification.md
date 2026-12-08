# Complete Nocturne Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete real-provider playback, remaining software-GUI observations, isolated font/environment checks and controlled mutation workflows, then produce accurately bounded release artifacts without destructive user-account actions or unapproved publication.

**Architecture:** Sequence independently reviewed native acceptance gates against the existing final Nocturne source. Keep real provider, fixture, fault, input-service and isolated-environment evidence separate; use writable disposable Kodi profiles for protected-font/native-input experiments. Native failures enter evidence-owned TDD only when they are proven product defects; dependency failures remain environment-limited results.

**Tech Stack:** Kodi 21.2 Microsoft Store plus isolated writable Kodi, Python 3.11-compatible addon, Python 3.12/standard library/pywinauto/Pillow harnesses along established external patterns, official Kodi JSON-RPC v13.5 `Input` API, unittest and ZIP/XML/hash tools.

**Spec:** `docs/superpowers/specs/2026-12-07-complete-nocturne-verification-design.md`

## Global Constraints

- Start from detached HEAD `b362129d946861606d2b06b1fd4cc13bf875fa73`; preserve the existing final ZIP and externally managed worktree. No merge, push, tag, PR, release or worktree removal without a separate user decision at that stage.
- No real Watchlist/queue/history/watched/download/search-history/account deletion or mutation. Ordinary real playback is authorized; report any standard provider/Kodi playback-history effect. Mutations are synthetic-provider-only.
- Never log/persist tokens, credentials, account values, raw titles/queries, settings values or private media/stream URLs. Redact private application/video frames immediately; use operation states, public IDs/counts and numeric frame statistics.
- Real provider playback must use the unchanged normal resolver→list item→production starter path: **no `LOCAL_MEDIA_FIXTURE`, forced stream path or simulated success** in Tasks 1–2.
- Fixture/fault/pending/forced environment results require their exact labels and may not establish provider or ordinary-device behavior.
- One GUI operator per Kodi instance. No real-profile debug web service; Kodi JSON-RPC input is allowed only on loopback in an isolated profile with test-only credentials, which are never retained, then disabled.
- Production defect fixes need RED→GREEN regressions and independent source review. No manual `onInit`, fabricated native callbacks, forced focus, closed-owner reuse, silent continuation after mutation or aggregation of repeated attempts into one operation.
- `0.250` is a configurable correlation boundary, not measured universal Kodi timing. Native measurements retain their quantization and actual delivery order.
- Limit alternative compatibility work to at most one additional officially compatible Kodi release and one additional compatible skin in isolation. An unavailable artifact is a documented blocker, not a PASS.
- Restore the real profile's accepted runtime, original logging and `advancedsettings.xml`; remove only this project's diagnostic markers without deleting whole user logs. Every test ends with quiescent player/workers/handoff/resources.
- Final full tests retain combined stdout/stderr, command/HEAD/timing/exit-code metadata. Final archive byte/member/CRC/safety comparisons are independently checked against final committed HEAD and the installed runtime.

## Review Focus

- **Fixture leakage:** a local/synthetic frame must never be accepted as provider-hosted playback. Task 1 asserts no substitution plus actual native remote-play provenance/render events in `validate_provider_stop()`.
- **Newer input target loss:** late reads and SELECT echo must preserve the current user's valid target and operate once. Task 3 uses `verify_target_retention()` and Task 4 `verify_select_sequence()` over actual `PRESENT`, focus, epoch and activation counters.
- **Protected-profile mutation:** normal font activation must happen only in isolation through the real font scope. Task 5 asserts `production_scope_used=1`, `store_profile_writes=0`, `NetflixFontsetHome.xml` and previous-font restoration.
- **Synthetic mutation leakage:** no controlled enqueue/dequeue/history/watched action may invoke a real provider. Task 7 counts real-provider calls as zero and validates one owned terminal per operation plus current membership.
- **Environment versus product failure:** an unavailable provider, Kodi installer/font or alternate skin is not automatically a Nocturne defect. Tasks 1, 2, 5 and 6 store a bounded attempt plus generic class/status; only reproduced application ownership errors enter the source-fix workflow.

---

### Task 1: Real provider playback and Stop

**Files:**
- Reference: `netflix_home.py`, `yawsp_app/netflix_window.py`, `yawsp_app/nocturne_playback.py`.
- Create externally: `C:\Users\jkrat\AppData\Local\Temp\opencode\complete-nocturne\provider_playback_harness.py` and `provider-playback-evidence\`.
- Reference for source fixes only: the defect-owning production module and corresponding focused tests.

**Interfaces:**
- Consumes: the currently installed accepted 2.3.3 archive and unchanged normal `webshare_action_play`/owned-starter handoff.
- Produces: sanitized provider evidence and `validate_provider_stop(events: Sequence[dict], state: dict) -> None`, asserting single resolve/start, native rendering and exact original-row restoration. Later tasks use the same recorder and quiescence guards, not its live provider path.

- [ ] Record HEAD, baseline ZIP SHA-256/size, full installed-runtime inventory/hash and original `advancedsettings.xml`. Save the real-profile snapshot outside the repo. Use existing retained primary full-suite output from `4004583`; run the relevant playback/window scope if source changed rather than an unnecessary concurrent full suite.
- [ ] Verify Kodi is closed, every installed runtime byte matches the accepted ZIP and no fixture/fault/forced-scope/log marker is active. Save only numeric/public proof. Build any additional observation through backed-up, compiled, installed-only hooks; do not alter provider resolution or player behavior.
- [ ] Through an existing saved Search, select one available current file row once without creating/deleting history. Record only its control/index/offset. Request actual playback using the unchanged provider resolver and let native Kodi handle the returned item; no synthetic path or local player substitution.
- [ ] Require one resolve/starter, Started and AVStarted, `is_video=1`, native fullscreen and positive media time. Measure at least two numeric rendered-frame states showing nonblank/changing video; discard original private frame pixels. Keep private player callbacks/log arguments/URLs out of all output artifacts.
- [ ] Stop once through visible Kodi input and run `validate_provider_stop()`. It must assert the same original object/file/index/offset, working arrows/Back, no second search/play/modal/rebind/deferred destination, no premature resource close and exactly one final close at quiescent exit.
- [ ] On no-start/failure, stop the success sequence and produce a generic categorized result: resolver/network/player/silent-start/renderer/Nocturne-lifecycle/automation-unknown. Never substitute fixture media or convert external failure into product fault. Any proven product defect gets a separate RED→GREEN task before release acceptance.
- [ ] Restore real runtime/log/advancedsettings state after traces, retain sanitized argv/monotonic-time/counts/hashes and write an independent-review package. Result is `PASS`, `FAIL` or `BLOCKED/INCONCLUSIVE` with direct evidence, not a blanket provider-reliability claim.

### Task 2: Real provider natural Ended

**Files:**
- Extend externally: `provider_playback_harness.py` and `provider-playback-evidence\` only.
- Reference: same real provider/persistent-player production modules as Task 1.

**Interfaces:**
- Consumes: Task 1's unmodified real resolver→player provenance and positive actual-playback gate. Does not consume any fixture result.
- Produces: `validate_provider_ended(events: Sequence[dict], state: dict) -> None`, requiring one genuine `onPlayBackEnded`, no Stop-triggered substitute and no replay/search.

- [ ] Choose an existing playable provider item only after real rendering and finite numeric player duration are established. Never choose it from private title/path metadata in logs and never trim/replace the stream.
- [ ] Through visible Kodi player controls, seek sufficiently close to the end that natural completion is bounded and safe. Record numeric before/after player positions and the visible input route. Do not invoke private addon methods, fabricate `Ended` or force the player directly from the harness.
- [ ] If the native seek cannot be established reliably, stop after a bounded observation and report the remote-Ender limitation; Task 1 Stop evidence does not prove Ended. Do not repeat attempts until an aggregate falsely appears natural.
- [ ] Allow the existing playback to finish without Stop. `validate_provider_ended()` asserts one real Ended after AVStarted/progress, original file identity/index/offset, working subsequent arrows/Back and no autoplay, new query, restore modal or resource leak.
- [ ] Distinguish `Player.Seek`/visible-seek effects from Ended, and report any ordinary playback-history effect without assuming watched/account changes. Restore and quiesce the runtime and independently review the evidence separately from Task 1.

### Task 3: CTA/focus, scrollbar and stable-empty UI

**Files:**
- Reference: `yawsp_app/netflix_window.py`, `yawsp_app/nocturne_operation_coordinator.py`, `resources/skins/default/720p/NetflixHome.xml` and `resources/skins/default/720p/NetflixFontsetHome.xml`.
- Create externally: `ui_edge_case_harness.py`, `public_fixture_providers.py` and `ui-edge-evidence\` under the approved external root.

**Interfaces:**
- Consumes: Task 1 recorder, public-ID action/focus/read/PRESENT observation and read-only cancellation waits.
- Produces: `verify_target_retention(trace: dict) -> list[str]` and `verify_scroll_target(trace: dict) -> list[str]`; empty-list failures mean all detailed invariants pass. `public_fixture_providers` contains only public synthetic identities and never invokes real providers.

- [ ] Back up and compile a bounded `SIMULATED_PENDING_READ` hook limited to existing read intents and one `cancel.wait(3.0)` per selected intent; no mutation/play action is delayed. Keep the original invocation, cancellation and provider response semantics intact.
- [ ] For Home, Movies and one additional cold-discovery read, seek an actual stable visible CTA before the relevant NEW `PRESENT`. Record pre-PRESENT `1005–1011`, current focus revision/generation and final real focus after drain. Where a cold-screen reset has not supplied its first hero, keep those cases explicitly INCONCLUSIVE; a separate clearly labelled existing-screen public fixture must use ordinary directions to trigger one new cold read while preserving its already-established CTA during the same bounded pending interval. Do not relabel the supporting existing-screen case as the original cold-entry case. `verify_target_retention()` rejects focus established only after PRESENT, notification-only final state, target activation and forced-focus shortcuts. Retain existing successful top-nav evidence as separate support.
- [ ] Use the visible scrollbar itself (drag and trough click), wheel and PageUp/PageDown to produce distinct nonzero offsets. `verify_scroll_target()` asserts the exposed current slot identity matches the selected target and one activation reaches it, without stale-slot action/lost focus. Dragging must be measured, not inferred from PageDown.
- [ ] Through `SYNTHETIC_FIXTURE` providers/reversible installed injection, render one stable empty inert rail plus usable other rails, one partial final row, long synthetic labels and localized missing-title fallback. Exercise delivered Up and Down **skipping across** the intentionally inert empty rail in both directions, retaining the corresponding actionable identity without landing on/activating that status. Prove no autoplay/query/account call, no overlaps or identity/slot mismatch; do not redefine intentional inertness as required focusability.
- [ ] Capture public/redacted screenshots and public control/index/read/generation traces per case. Empty/partial/provider-fixture presentations never count as provider data achievements.
- [ ] If instrumentation cannot create the required native condition, report that exact limitation instead of forcing focus or declaring results. Restore installed runtime/settings, ensure `active=0 pending=0 live=0`, and independently review each scenario's `PASS/FAIL/INCONCLUSIVE` separately.

### Task 4: Isolated native Click/SELECT input

**Files:**
- Create externally: `isolated_kodi_environment.py`, `native_input_harness.py` and `native-input-evidence\` under the approved external root.
- Reference: existing correlation in `yawsp_app/nocturne_remote_router.py` and `yawsp_app/netflix_window.py` plus official Kodi JSON-RPC `Input` v13.5 documentation.

**Interfaces:**
- Consumes: accepted addon ZIP, harmless public synthetic destination and an isolated writable Kodi 21.2/Estuary environment. `isolated_kodi_environment.py` also supplies the disposable runtime for Tasks 5–6.
- Produces: `verify_select_sequence(events: Sequence[dict], expectation: dict) -> None`; environment manifest with exact Kodi build, loopback-only service state and closed/quiescent cleanup.

- [ ] Set up an official writable Kodi 21.2 64-bit installation under the external test root, without modifying Microsoft Store, global services or the real profile. Verify artifact origin/hash and use a new portable profile. If installation is unavailable, preserve exact blocker rather than changing the real profile.
- [ ] Install the accepted ZIP with public synthetic destinations. Enable the documented JSON-RPC input service only on `127.0.0.1` and a free high port using test-only generated credentials. Keep it out of logs/evidence, verify local-only binding, and supply `Input.ExecuteAction({"action":"select"})`; `Input.Select` may be used as an explicitly different supported method.
- [ ] On a safe read-only destination generate a direct action-only SELECT with no preceding Nocturne `onClick` and prove exactly one `ACTIVATE`, no usable click-token consumption, one intended navigation and no echo fallback. Use actual response IDs/order only; no private onAction calls.
- [ ] Using genuine raw mouse/keyboard/native-input sequences, seek one missing-echo case where the click token remains usable across the configured boundary, then issue fresh Enter and prove one intended action. Keep click-handler token time distinct from physical input, record actual age/time quantization and characterize any platform inability after bounded attempts.
- [ ] `verify_select_sequence()` separately judges click-only, matching echo `NOP` with unchanged activation count, direct action-only SELECT, missing/expired token and fresh independent non-SELECT cancellation. Early fresh Enter during a valid token remains intentionally ambiguous; it is not a product-failure assertion.
- [ ] Disable the input service, close Kodi/workers, restore/dispose isolated profile settings while retaining public sanitized evidence. Prove real Store profile and `advancedsettings.xml` unchanged. Independently review these software/native API results without physical-remote claims.

### Task 5: Real Nocturne font and XML in writable isolation

**Files:**
- Reference: `yawsp_app/nocturne_fontset.py`, `netflix_home.py`, `resources/skins/default/720p/NetflixFontsetHome.xml` and provider fixture seam from Task 3.
- Extend externally: `isolated_kodi_environment.py`, `public_fixture_providers.py` and create `fontscope-evidence\`.

**Interfaces:**
- Consumes: disposable writable Estuary from Task 4 and exact accepted addon ZIP; real production `NocturneFontScope`, not `run(fontset_scope=forcedNoOp)`.
- Produces: environment/font manifest with `layout_filename`, `production_scope_used`, `store_profile_writes`, font alias registration and previous-font restoration checks plus typography screenshots using public fixture content only.

- [ ] Record writable Estuary Font.xml/prior font-selection/backup manifests before activation. Confirm no real credentials/settings exist in the isolated profile and real Store Kodi is closed. Missing prerequisites remain an environment blocker.
- [ ] Enter the normal production scope and require successful Nocturne alias registration. Record `production_scope_used=1` and selected `NetflixFontsetHome.xml` for one entire activation; no old classic retained owner, mid-activation layout change, unsupported font substitution or no-op forced scope.
- [ ] Navigate Home, media/grid, Search/files and available detail using public synthetic providers. Verify readable font aliases, expected hero/CTA fallback, visible focus, no overlap at synthetic long labels and normal control/action behavior. Label the typography result `ISOLATED_ENVIRONMENT`, not Store typography evidence.
- [ ] After close, verify previous font selection restored and managed block/profile-backup behavior matches production. Compare the entire disposable manifest with baseline plus intended font-scope artifacts; prove `store_profile_writes=0` and no Webshare/TMDB calls.
- [ ] Restore the isolated prepared baseline between experiments and validate final processes/runtime. Independently review ordinary writable-fontscope versus prior forced structural XML versus ordinary Store Noto fallback outcomes.

### Task 6: One alternate Kodi release and one compatible skin

**Files:**
- Extend externally: `isolated_kodi_environment.py`, `native_input_harness.py`, `public_fixture_providers.py` and create `alternate-environment-evidence\`.
- Reference: `addon.xml` compatibility declarations, accepted runtime and both Nocturne XMLs.

**Interfaces:**
- Consumes: reusable isolated install/public fixture and safety checks from Tasks 4–5.
- Produces: per-environment manifest with exact version/skin ID, accepted ZIP hash, selected layout, constructor/read/native navigation/close results and explicit `PASS/FAIL/BLOCKED/INCONCLUSIVE`.

- [ ] Select at most one additional officially compatible Kodi release and one alternate compatible skin based on inventory and official requirements. Use separate disposable profiles/installed copies, no real account import or global installation. Record source, integrity/version checks and exact unsatisfied prerequisites if unavailable.
- [ ] Install the accepted archive and drive public fixture Nocturne through actual WindowXML creation, Home/media/search/current-card focus and Back. Record native initialization, selected layout/fontscope fallback, focus/control identity, readable layout and no active operations after close.
- [ ] Run the native direct-input smoke on the isolated environment if supported; do not extrapolate timing or physical-remote conclusions across versions/skins.
- [ ] Attempt real font activation only if that environment satisfies its normal prerequisites without protected writes; otherwise prove and document its normal functional fallback. Do not use unsupported forks or patch protected system skin files.
- [ ] Preserve per-environment evidence/hash/process state and restore the disposable baseline. Submit each environment as its own review row; success elsewhere never generalizes Kodi 21.2/Estuary or real-provider results.

### Task 7: Controlled mutation, identity and stale-result workflows

**Files:**
- Reference: action dispatch in `yawsp_app/netflix_window.py`, `yawsp_app/nocturne_operation_coordinator.py` and focused existing window/webshare/provider tests.
- Extend externally: `public_fixture_providers.py`, create `mutation_workflow_harness.py` and `mutation-evidence\`.
- Modify only if actual product tests need strengthening: focused existing `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`, or tightly related provider tests.

**Interfaces:**
- Consumes: actual native WindowXML callbacks and exclusively synthetic queue/history/watchlist providers. Provider network-request counters prove real-account calls are zero.
- Produces: `verify_mutation_workflow(case: dict, trace: dict) -> list[str]`, validating one owned operation, one terminal, exact action kind/current epoch, expected membership and zero real-provider invocations.

- [ ] Inject a synthetic fixture queue containing public test identities. In actual Nocturne, focus a queue row, compare visible generic action mapping with the one dispatched removal operation and current membership; record no mutation on focus/navigation. Repeat after Settings and persistent synthetic-playback return, which do not use provider-hosted evidence.
- [ ] Exercising only synthetic state, validate enqueue/dequeue, history removal, watched success/error, bounded retry and empty/inert results. `verify_mutation_workflow()` checks exact action kind (`webshare_action_mutate` or `tmdb_action_watched`), one resolver/terminal, safe notification, refreshed generation/membership and no duplicate/replayed action. No watched write may occur from browsing/playback alone.
- [ ] Hold one mutation through a current lifecycle/epoch transition, issue only allowed later intent and verify late stale outcome cannot overwrite new membership or replay a completion. Confirm coordinator terminals/workers/ACK counts, private handoff closure, one wakeup and quiescent resources. Account-action ownership must not be removed merely to make presentation retirement pass.
- [ ] Add focused pure tests only for concrete gaps found by these real fixture cases. If production behavior is wrong, create a failing regression first and implement a scoped reviewed fix. Never weaken an assertion or introduce real provider requests to make the scenario pass.
- [ ] Restore synthetic-only installed fixtures and prove no account mutation, open dialog, worker or network provider call remains. Independently review label/action identity, stale-result, safe-error and cleanup semantics; do not call this live-account testing.

### Task 8: Final documentation, complete tests and release preparation

**Files:**
- Modify: `docs/verification/2026-12-07-nocturne-remote-router.md`, `README.md` if user-visible support/results changed.
- Create: `docs/verification/2026-12-07-comprehensive-nocturne-evidence.md` and `docs/verification/2026-12-07-nocturne-manual-tv-checklist.md`.
- Regenerate if source changed: local `plugin.video.yawspreloaded-2.3.3.zip` using the release script (unless an actual version change is separately approved).
- Reference: project release checklist `AGENTS.md` and `scripts/verify_release.py`.

**Interfaces:**
- Consumes: accepted final committed source and per-stage reviewed results, including all unresolved limits.
- Produces: verifiable documentation, manual TV checklist and uniquely identified final archive; no remote publication.

- [ ] Update verification with each Task 1–7 PASS/FAIL/BLOCKED/INCONCLUSIVE evidence and source fix history. Replace transitional text whose Task 5/final-branch reviews have already completed. Distinguish current outcomes from historic bugs and never turn real-provider failure into fixture success or synthetic mutation into live-account acceptance.
- [ ] Update README version badge 2.3.3, release/download/setup instructions and exact supported environment/playback statements. Add durable pointers to primary transcripts and final artifacts. Commit appropriate documentation and any independently reviewed runtime/test changes only.
- [ ] Write a manual physical-TV/remote checklist covering arrows/OK/Back, repeats/held keys, CTA/scroll, readable fonts, real-provider playback/Stop/Ended and recovery. Every result box starts unchecked for the user's target device.
- [ ] Run focused relevant tests and `python -B -m unittest discover -s tests -q` at the final HEAD, `git diff --check`, and retain full untouched stdout/stderr/command/HEAD/time/exit/hash evidence. Failures stop release preparation and enter a single coordinated fix/review wave.
- [ ] Obtain independent task and whole-branch reviews including all bounded/unknown results. Move obsolete candidate ZIP safely outside the repo, rebuild the accepted release via `scripts.verify_release.verify_release` and report exact committed HEAD, version, member count, bytes and SHA-256. Check archive-only safe runtime members, CRC and all source bytes independently.
- [ ] Restore the real profile from accepted baseline before final package install. Install the final ZIP via ordinary GUI and compare every installed runtime file, permitted generated file and original advancedsettings against final archive/HEAD; no instrumentation/fault/fixture/web-service/credential setting or Nocturne diagnostic marker may remain. Verify Kodi/processes/workers closed and quiescent.
- [ ] Present source/test/ZIP/native limitations and intended tag/attachment for a separate publication decision. Do not merge, push, create a PR, tag, publish, delete user data or remove the externally managed worktree.
