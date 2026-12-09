# Resolve Remaining Nocturne Verification Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair the proven first-trough defect, complete all feasible remaining native verification through corrected bounded harnesses, and produce a reviewed current candidate with truthful external limitations.

**Architecture:** Keep the persistent-owner playback and existing presentation model. Add one interaction-scoped trough receipt tied to the actual click/action ordering and cancel it on unrelated/invalid state. Repair external harness ownership/readiness independently, then run each scenario once through real native APIs with public synthetic data; external source fixes always follow RED→GREEN and independent review.

**Tech Stack:** Python 3.11/Kodi 21.2 Python API and C++ behavior, `unittest`, WindowXML, existing Nocturne window/router, official Kodi JSON-RPC Input on isolated loopback, pywinauto/Win32 in the already provisioned `kodi-live` virtual environment, standard-library ZIP/hash evidence.

**Spec:** `docs/superpowers/specs/2026-12-08-resolve-remaining-nocturne-design.md`

## Global Constraints

- Start in the existing externally managed detached worktree at `9501221c576bb519ec50f319f88dda8e47b00f63`. No merge, push, tag, PR, release publication or worktree removal without a later separate user decision.
- No real Watchlist/queue/history/watched/download/search-history/account mutations or copied credentials. Ordinary playback remains allowed; every mutation is exclusively synthetic public identity data.
- Never record tokens, credentials, raw private titles/queries/URLs or unredacted settings/media frames. Use operation states, public IDs/counts, generic exceptions/classes and numeric frame/layout statistics only.
- Production fixes require exact RED→GREEN behavior regressions, relevant/full tests and independent source review before native acceptance. No private callbacks, forced focus, external pointer-coordinate injection, fabricated terminal/echo/native response or mocked evidence promoted to native proof.
- Use exact labels `SYNTHETIC_FIXTURE`, `SIMULATED_FAULT`, `SIMULATED_PENDING_MUTATION`, `SIMULATED_PENDING_READ`, `ISOLATED_ENVIRONMENT` and synthetic playback return; fixture evidence never establishes provider evidence.
- One GUI operator at a time. The already provisioned `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-live\venv\Scripts\python.exe` is the known `pywinauto` interpreter; if another dependency is unavailable, stop with a precise blocker rather than starting a repeated setup series.
- Loopback input service is allowed only in an isolated writable profile with disposable generated test-only credentials, verified `127.0.0.1` listener, no LAN exposure and full disable/removal. No service on the real profile.
- At most one fresh native attempt per scenario/environment row after its corrected offline path is reviewed. Do not repeat the previously exhausted provider item, pointer cache experiments or import/interpreter errors. One real/provider defect fix can restart only its own scoped acceptance after review.
- Retain prior final runtime/ZIP and full current installed inventory before instrumentation. Restore real original settings/logging, remove only this project's diagnostic markers and generated fixture files (not user logs/data), and require normal close/quiescent owners/workers/handoffs/processes after every trial.
- Previous final ZIP hash `e517e844f195d6a7a2e6f46209ea33950910a5e866014ccd7c05f6108b9020b9` is a historical checkpoint until new final packaging. Do not use it as evidence for a newly changed runtime.
- Every domain ends PASS, FAIL, BLOCKED or INCONCLUSIVE on direct evidence; unavailable provider/media/physical TV cannot be converted into success. Final README/version badge/setup/install instructions must agree with final committed HEAD and final artifact.

## Review Focus

- **Click-before-action and inverse ordering:** a single physical trough action must cause exactly one current-coordinate scroll, neither stale immediate scroll nor duplicate ACK scroll. Task 1 pins both orders and Task 2 measures the real host order.
- **Retirement during a pending interaction:** new read/document/lifecycle, unrelated input or close must consume/invalidate without scrolling. Task 1 tests every cancellation path and Task 2 requires zero residual pending states.
- **Public fixture versus actual outcomes:** a service error, missing write, wrong visible queue row, replay or late ACK must not satisfy a verifier. Task 7 checks generated candidate outcomes and real membership across each mutation.
- **Isolated credentials/window ownership:** no loopback credential or native navigation may escape the intended process/profile. Task 4 tests listener binding and Task 6 tests foreign-PID rejection/window focus.
- **Environment versus product failure:** import/foreground/provider failure cannot be called a Nocturne regression or compatibility PASS. Tasks 5, 6 and 8 preserve primary errors, independent finalizers and unreachable prerequisites with explicit outcomes.

---

### Task 1: Trough interaction ownership and inverse-order deduplication

**Files:**
- Modify: `yawsp_app/netflix_window.py` initialization, `_handle_click`, `onAction`, pointer state only.
- Test: `tests/test_netflix_window.py` and inherited `tests/test_netflix_webshare.py` behavior.

**Interfaces:**
- Consumes: existing finite `getAmount2()` conversion using `self.getHeight()/System.ScreenHeight`, cached `_grid_pointer_y`, `_scroll_grid_pointer`, `onFocus` and current focus/read revision state.
- Produces: a private interaction-scoped trough click receipt and scalar input/receipt serials; no provider/API/schema changes. Native callbacks retain `onClick(int)` and `onAction(Action)` signatures.

- [ ] Record current HEAD, runtime/ZIP evidence and clean process state. Add failing tests in `NativeWindowTests` for exact click-before-action: a drag leaves cached logical 386, real `onClick(5703)` occurs while focus is on a card and must not scroll stale Y, later action100 amount2=990 with window/screen heights720/1080 must perform exactly one clamp-to-max scroll and clear the receipt.
- [ ] Add inverse-order test where action100 acts at focused 5703 and the linked click acknowledges it without a second scroll. Add two-cycle, unrelated click/action, changed focus/read identity, invalid pointer, keyboard and close cancellation cases. Require zero pending state and zero `_primary` media activation.
- [ ] Run only the new pointer/trough tests against unchanged source and retain literal RED: click-before-action remains stale while the others fail for their intended reason, not setup errors.
- [ ] Implement one minimal receipt owner: pending correlated `onClick(5703)` captures document/read/focus identity without consuming stale Y; action100 refreshes current coordinates once, consumes one eligible receipt, records its scroll serial; inverse-order ACK cannot duplicate. Unrelated/new/closed state invalidates the receipt.
- [ ] Keep existing drag, wheel, Page and legacy fallback behavior unchanged. Do not add sleeping/timers, OS-coordinate access, forced focus or a deferred worker. Tie validity to the captured document/read/focus identity on the GUI thread.
- [ ] Run new tests GREEN, `python -B -m unittest tests.test_netflix_window tests.test_netflix_webshare -q`, then full discovery. Expected previous baseline: 425 relevant and 1275 full tests plus exact new executions. Commit only source/tests after independent source review approves the exact interaction logic.
- [ ] Preserve actual primary native click-before-action report separately; unit GREEN is not native trough acceptance.

### Task 2: Real trough drag and first-click acceptance

**Files:**
- Extend externally under `C:\Users\jkrat\AppData\Local\Temp\opencode\complete-nocturne\resolve-remaining\pointer-harness\`.
- Reference: Task 1 reviewed source and retained targeted public fixture/identity-aware log harnesses.

**Interfaces:**
- Consumes: Task 1 receipt state and numeric getAmount2 traces with public window/screen heights only.
- Produces: native verdict and `verify_pointer_trace()` failures list for first trough, pending=0 and focus/current-slot identity.

- [ ] Before any launch, write candidate-alignment tests proving the reviewed Task 1 methods are exact and no older cached-scroll candidate is deployed. Verify public fixture has no real provider fallback and the candidate has observation only.
- [ ] Back up and hash the current installed runtime, original settings/logs and current final ZIP. Deploy and compile current reviewed source with additive public observation only.
- [ ] With the verified virtualenv, run one aligned activation: ensure real fixture readiness, one physical drag and one first trough click. Record click/action exact sequence, current Y, before/computed/actual offset, receipt consume count/invalidation count and focus/public identity.
- [ ] Require effective drag offsets and independently effective first click to actual current target with one owned scroll, no duplicate, no card/media activation, no lingering receipt, no provider/network/query/account action. Existing native geometry max747 is contextual measurement, not a hard-coded expected unit value.
- [ ] Run the native verifier, normally close and check pending/workers/resources=0. Restore all current runtime bytes/settings/log state and remove fixtures/caches/markers. Test transforms and restoration independently. Otherwise keep exact FAIL/INCONCLUSIVE, make no second attempt.
- [ ] Independently review both the corrected trace and candidate alignment. Do not extend PASS to another resolution, DPI or inverse native order that was not physically observed.

### Task 3: Supporting CTA retention and both-direction empty-inert navigation

**Files:**
- Extend externally: targeted UI harness and `public_fixture_providers.py` under `resolve-remaining\cta-empty\`.
- Reference: reviewed public fixture, identity-aware cursor and `verify_target_retention()` / `verify_empty_skip()`.

**Interfaces:**
- Consumes: focus/PRESENT/read/render predicates and public section/card IDs; original cold-entry construction limitations remain separate.
- Produces: per-scenario traces and validator failure lists without forced focus or omitted read-invariant checks.

- [ ] Write RED tests for readiness/order: no input if native focus is2002,1005/59999 or otherwise wrong, no inert landing, and no reused `PageDown` geometry as Down/Up. Require real Down then Up across the inert rail with exact public identities.
- [ ] Repair only external setup readiness/action delivery using actual focus/render events. Establish one new selected cold read/PRESENT while established CTA1005 predates it; keep `SIMULATED_PENDING_READ` one bounded existing-read wait and no mutation/play route.
- [ ] Review candidate transformation offline and deploy clean observation/public fixtures; do one activation for supporting Movies/existing-screen CTA, independently recording pre-PRESENT1005, current generation/lifetime, final real1005, no activation and quiescence.
- [ ] Separately run one activation for Down above empty rail → actionable below, then Up → actionable above. Verify no inert focus/activation, no card identity mismatch and no operation/query/play/provider call. Never reinterpret missing arrows as product no-trap success or failure.
- [ ] Run unchanged validators, quiescence/restoration checks and independent review. Keep fresh Home/Movies/cold variants INCONCLUSIVE if the required pre-hero condition cannot be constructed; never fill them with supporting case evidence.

### Task 4: Safe loopback configuration and real native Input contracts

**Files:**
- Extend externally: `isolated_kodi_environment.py`, `native_input_harness.py` and tests under `resolve-remaining\native-input\`.
- Reference: official Kodi 21.2 JSON-RPC Input schema/settings and reviewed Task 4 validator fix.

**Interfaces:**
- Consumes: validated disposable portable Kodi, public fixture click/navigation records and `verify_select_sequence(events, expectation)`.
- Produces: loopback bind evidence, public method/request IDs/order and per-variant verdicts with no retained credential.

- [ ] Before service configuration, add ingestion regression for public `RPC_RESPONSE`, `request_id` and `method`, and correct cancellation-derived RIGHT metadata to routeNOP/token_present0/remaining0 from the retained public trace without claiming native cancellation PASS.
- [ ] Resolve the exact official setting names and fresh free high port. Write isolated config only with generated in-memory credentials and explicit no-all-interfaces/local-only binding; verify the listener address before any request and never log secret values.
- [ ] If it cannot bind `127.0.0.1`, stop BLOCKED with exact settings/process class. Otherwise use one activation to exercise supported `Input.ExecuteAction(select)` and separately labelled `Input.Select`, with no private callback echo.
- [ ] Prove direct action-only SELECT has no preceding addon Click and exactly one intended action, match-echo NOP does not add activation, and distinguish missing token from expired retained token for later fresh Enter with actual timing quantization. Independent non-SELECT cancellation must be judged separately from early valid-token ambiguity.
- [ ] Disable and remove service/Credentials, close Kodi/workers, restore isolated and real Store settings/runtime. Independently review only genuine public traces; one missing service cannot be replaced by JSON mocks.

### Task 5: Real fontscope remaining screens and intended fallback

**Files:**
- Extend externally: `fontscope-evidence` copied under `resolve-remaining\fontscope\`, public fixture and native navigation harness.

**Interfaces:**
- Consumes: correct virtualenv, real normal `NocturneFontScope`, stable `NetflixFontsetHome.xml`, public screen/PRESENT/focus identities.
- Produces: per-screen real typography/alias/focus/no-overlap and restoration evidence.

- [ ] Add offline regression that a target is waited for by actual screen identity and visible native focus, not a fixed timeout or an identity only available on another screen/case. Map the intended media-grid fallback to deterministic public media content, not the Home occurrence.
- [ ] Restore the prepared portable baseline, verify real fonts/aliases exist and record pre-manifest without replacing the production font algorithm with no-op or substitution.
- [ ] With one activation, navigate Home, media grid and intended fallback, Search/files and available detail through real controls. Require real 11 aliases/stable layout and public screenshots/readability/visible focus/no measured overlap at every reached screen.
- [ ] If a destination lacks a defined fixture action or is not reached, return its exact INCONCLUSIVE limit rather than changing production semantics or launching another activation to aggregate results.
- [ ] Verify previous-font/managed backup restoration, portable baseline, Store runtime and no provider/service/workers; independently review actual screenshots/traces.

### Task 6: PID-owned alternate launch and native smoke

**Files:**
- Extend externally: `alternate-environment-evidence` under `resolve-remaining\alternate\` and its launcher/helpers/tests.

**Interfaces:**
- Consumes: verified official Kodi 21.3/Estuary4.0.0 and Kodi21.2/Confluence5.0.9 artifacts plus accepted addon source and public fixture.
- Produces: PID-owned launcher traces, preserved primary/finalizer error classes and independent per-row verdicts.

- [ ] Add failing tests: a visible same-class Kodi window belonging to another PID must not be focused or receive F12/navigation; an unused process argument or zero input/callbacks must not imply visible-input support or compatibility.
- [ ] Implement process/process-tree-owned lookup and supported foreground operation only on the disposable target PID. Preserve original primary exception separately from finalizer exceptions and real input/capture delivery fields.
- [ ] Verify official artifact provenance/hash, writable isolated profiles, current candidate source and public fixtures before launch. Keep real Store closed/unchanged.
- [ ] Run one fresh activation for Kodi21.3/Estuary and one for Kodi21.2/Confluence. Each requires actual WindowXML, selected layout, public readability/focus/current slot and attempted Home/media/Search/Back, plus quiescence. Failure before callbacks remains exact INCONCLUSIVE, not unsupported product behavior.
- [ ] Restore both disposable profiles and original prepared baseline; close known PIDs without killing unrelated windows. Independently review each row and no compatibility extrapolation.

### Task 7: Complete actual synthetic mutation workflows

**Files:**
- Extend externally: reviewed `public_fixture_providers.py`, `mutation_workflow_harness.py` and tests under `resolve-remaining\mutations\`.
- Modify production only if real defect evidence creates a separate scoped regression/review assignment.

**Interfaces:**
- Consumes: actual fixture outcomes, generated observer public operation/public ID enums, exact deltas, saved fault descriptor and `verify_mutation_workflow(case, trace) -> list[str]`.
- Produces: independent per-case native proof or exact failure of each queue/history/watched/fault/retry/stale-epoch invariants.

- [ ] Before deployment, correct public recent-file identity `930060` and verify action targets from the actual current UI geometry. Add complete candidate-to-operator mapping tests rather than hand-built positive records alone.
- [ ] Execute offline transforms for each fixture operation: real `PUBLIC_FIXTURE_SUCCESS`, exact `SIMULATED_FAULT`, pending mutation, owner/terminal/ACK/epoch/generation deltas and visible `queue_rail_membership` `[940001] → []`, zero `pending_action` at quiescence.
- [ ] Run one actual WindowXML activation with exclusively synthetic providers: focus/navigation and browse no mutation; queue enqueue/dequeue/action mapping; Settings and explicitly synthetic playback return; history removal; watched success/error/one bounded linked retry/empty-inert; one held mutation across lifecycle transition with safe later intent and no late stale membership/terminal replay.
- [ ] Require per-case public resolver return+fixture outcome, one owned action/terminal/ACK, correct actual write/attempt delta, safe notification, visible membership and no real-provider/network/account invocation. Unestablished prerequisites fail that case closed; no second activation/backfill.
- [ ] Restore runtime/settings/logs, close dialog/player/handoff/workers and independently review every outcome. If a real defect emerges, write failing production regression first, stop its success claim and route a scoped reviewed repair before final closeout.

### Task 8: One new real-provider discriminator

**Files:**
- Extend externally: provider harness under `resolve-remaining\provider\`; production playback source only with a separately proven RED defect.

**Interfaces:**
- Consumes: unchanged normal resolver→list item→production starter, one previously unprobed available row from existing saved results, public numeric player/frame counters.
- Produces: direct hosted-video/render/time/fullscreen evidence or generic provider/transport/response blocker.

- [ ] Prove clean final-package runtime and no fixture/fault/scope/log marker before selection. Use no previous failed item and create no Search history, replacement stream or local media fixture.
- [ ] If such a different playable item is available, make exactly one normal resolve/play attempt. Record resolve/start and native `Started`/`AVStarted`, is_video, fullscreen, positive time and at least two numeric changing/nonblank frame states without retaining private frames/URLs.
- [ ] If rendering succeeds, attempt visible Stop once and verify original object/control/index/offset/input exactness and no duplicate search/play. Natural Ended requires finite duration plus supported visible seek and one natural completion; otherwise keep it NOT_RUN/INCONCLUSIVE.
- [ ] On response failure, preserve generic response/transport/demux class only at a bounded point. Do not retry the original exhausted item or make unrelated production changes. Quiesce and restore runtime/advanced logging exactly.

### Task 9: Documentation, full tests, whole-branch review and final archive/install

**Files:**
- Modify: README and current verification/checklist docs; commit plan/design and all reviewed runtime/test changes.
- Regenerate after final reviewed HEAD: `plugin.video.yawspreloaded-2.3.3.zip`.
- Reference: `AGENTS.md`, `scripts/verify_release.py`, all task reports/evidence.

- [ ] Produce a compact per-task result matrix identifying every PASS/FAIL/BLOCKED/INCONCLUSIVE, new product/scenario fixes, exact environment and remaining external limitations. Do not erase old failed attempts; update current rather than merely appending contradictory transitional statements.
- [ ] Update README badge/version/setup/download/install text, retaining known unresolved requirements and distinction of physical-TV/unavailable-provider/live-account results. Physical checklist boxes remain unchecked for the user's device.
- [ ] Run focused and full tests at the candidate committed HEAD with full stdout/stderr, exact HEAD/command/timing/exit/hash records and `git diff --check`. Commit appropriate source/tests/docs only after actual evidence is recorded.
- [ ] Perform one final whole-branch read-only review, including all new source and external harness findings. Fix any review blocker through one coordinated reviewed wave; no publication without separate user approval.
- [ ] Run full tests again at the final closeout HEAD, preserve the previous final ZIP externally, rebuild through `scripts.verify_release.verify_release` at final reviewed source HEAD and independently ensure 2.3.3, safe unique runtime-only members, valid CRC and byte match to final committed source.
- [ ] Install the final ZIP exactly once through ordinary Store Kodi GUI without launching account/provider workflows. Compare every installed runtime byte to archive/HEAD, remove only diagnostic/cache artifacts allowed, retain original advancedsettings/private settings/log data and verify no fixture/service/credential/marker/process remains.
- [ ] Record a new distinct final archive size/member count/SHA-256 and doc-only closeout HEAD if required. Do not publish, tag, merge or claim the candidate is native-accepted unless its direct results support that exact statement.
