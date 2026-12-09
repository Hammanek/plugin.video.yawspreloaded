# Resolve remaining Nocturne verification and trough behavior — design

Date: 2026-12-08

## Intent and selected approach

Resolve the remaining verifiable functional defect and blocked/unreached scenarios without hiding external limitations or repeating failed probes indiscriminately. The user selected the comprehensive **evidence-first** approach over a production-only patch.

This work continues in the existing externally managed detached worktree. Earlier final archive and commits remain historical checkpoints; any new reviewed runtime change invalidates their role as the current candidate but does not erase their evidence.

## Goals

1. Fix the demonstrated **first scrollbar trough click after drag** using the measured Kodi callback order, with identity, single-action and cancellation guarantees.
2. Complete feasible native CTA retention and bidirectional empty-inert keyboard navigation by correcting harness input timing rather than forcing focus or redefining success.
3. Establish the isolated, loopback-only Kodi Input API path and judge direct SELECT, click/echo, expired or missing tokens and fresh Enter/cancellation precisely.
4. Complete real fontscope screens which were unreachable, including the intended media-grid hero fallback and Search/files/detail navigation where supplied fixture content supports them.
5. Resolve alternate-environment launcher ownership/focus blockers, then measure the already selected Kodi/skin rows without reusing prior zero-event evidence.
6. Execute all synthetic mutation workflows through actual WindowXML/native actions, including exact public fixture outcomes, visible membership, fault/retry and stale-epoch behavior.
7. Use one genuinely new discriminating real-provider opportunity if available; do not repeat the same exhausted item or convert a response/provider blocker into a Nocturne PASS.
8. Re-run focused and full tests, obtain independent reviews, update documentation/README and rebuild/reinstall only the final reviewed source. No merge/push/tag/PR/publication without a later separate decision.

## Non-goals and anti-goals

- No real Watchlist, queue, history, watched, download, search-history or account mutations. Mutations stay exclusively synthetic with public IDs.
- No credentials, tokens, raw queries/titles, private URLs or unredacted account/media screenshots in evidence.
- No real playback fixture substitution, fake native callbacks, forced focus, fabricated RPC response/echo/mutation terminal or replay promotion.
- No universal coordinate/timing/DPI/provider/TV compatibility claim from a bounded environment.
- No endless retry series because the user requested “everything”. Each newly repaired path receives one bounded native attempt per row/scenario. New evidence may justify one scoped fix; unresolved external prerequisites stay honestly blocked.
- No changing the established persistent-owner playback architecture merely to make a test easier.
- No merge, push, release publication, real-account destructive work or worktree removal implied by this design.

## Approaches considered

### Selected: evidence-first product repair plus independent harness recovery

First design and RED-test the actual callback ordering defect. Independently repair offline contracts and native setup paths, review them, and give each domain one bounded fresh attempt. This addresses both product and verification causes without confusing their outcomes.

Trade-off: more native setup work than a product-only patch. Benefit: each previously missing scenario gets a trustworthy result and the trough behavior can be genuinely accepted rather than merely unit-tested.

### Rejected: production-only patch

The actual external/native coverage would remain mostly unknown even if unit tests passed. This does not meet the selected scope.

### Rejected: immediate larger callback framework or repeated probes

Retrospectively adding timers, delayed operations, arbitrary sleeps, external OS-coordinate injection or repeated traffic would obscure ownership and risk duplicate behavior. Existing failures do not justify such expansion without this explicit design and RED evidence.

## Part 1 — Trough click ownership and ordering

### Established facts

On Kodi 21.2 / 1920×1080, converted drag coordinates and calculated offsets work. After drag focus reconciles to a card. The first real `CLICK(5703)` then consumes stale logical Y=386 and produces `384→384`; only **31 ms later**, `onAction(100)` supplies 990, converts it to 660, and refreshes the cache. Consequently the action-100 pre-cache repair is too late for the active click.

### Design: one owned trough interaction receipt

Keep existing numeric conversion and `_scroll_grid_pointer` target math. Introduce a small interaction-scoped trough state owned by the native window:

- A genuine correlated `onClick(5703)` creates one pending receipt with its input serial, current read/document identity and presentation focus/epoch identity. It does **not** consume stale cached pointer data.
- `onAction(100)` refreshes the supported current pointer once. If the owned pending receipt exists and its document/read/epoch is still current, it performs exactly one trough scroll using the newly refreshed coordinate and marks that receipt consumed.
- Supporting the inverse action-before-click ordering must not double-scroll: record action identity/ack linkage so a click whose action already performed the scroll consumes the receipt without a second scroll. The supporting branch must be covered separately, not inferred from the host's primary ordering.
- Keyboard/native activation without a mouse click does not manufacture a pending mouse receipt or reuse an unrelated stale receipt.
- A different action/click, changed document/read/epoch or window close invalidates an unfulfilled receipt without scrolling. Existing focus reconciliation and unrelated actions remain unaffected.
- No wall-clock delay, universal 250 ms window, external OS-coordinate injection, forced focus or second synthetic click is used.

### Required RED scenarios before production code

1. Exact native order: onClick5703 arrives after drag but before action100; first attempt must not use stale Y, later action100 must cause one effective target based on its own current Y.
2. Action100 before click with scrollbar focus: one linked scroll, no duplicate on the subsequent click.
3. Two independent physical click cycles: each owns one current scroll; no shared receipt/replay.
4. Changed document/read/epoch, unrelated action/click or close cancels the pending receipt and causes no scroll.
5. Keyboard activation and missing/invalid pointer input do not invent coordinates or leave a pending action at quiescence.
6. Current-card/focus identity and lack of media activation remain preserved; existing wheel/Page/drag regressions remain green.

A flag that prevents stale immediate scrolling but never reliably consumes the valid action100 receipt is not an acceptable fix. Follow one source RED→GREEN cycle, focused/full tests, independent source review, then exactly one aligned fresh native drag+trough acceptance. No third local symptom patch outside this design.

## Part 2 — CTA and stable-empty UI paths

The earlier native inputs were mostly not delivered at their documented starting focus. This is a harness-state problem unless fresh native evidence proves otherwise.

- Build on the existing public deterministic fixtures and identity-aware cursor. Wait for actual focus/render/PRESENT predicates, not fixed setup sleeps or reused screen coordinates.
- Supporting existing-screen CTA: first establish a native actionable card by delivered input, then real visible CTA1005 before one selected NEW read/PRESENT; verify it remains after drain without activation/query/mutation or forced focus.
- Original Home/Movies/cold-entry variants remain separate. If a fresh cold screen inherently lacks the pre-read hero needed for the test, do not relabel the supporting case as that impossible precondition. Report the exact construction limitation.
- Empty-inert: require stable native grid focus before Down, not notification or CTA1005. Deliver Down across the empty rail, assert the public identity below it, then delivered Up back above; never land on/activate the inert status.
- One corrected activation for supporting CTA and one for empty-inert. Offline validators must reject missing/out-of-order input, stale identity, artificial focus and leaked workers.

## Part 3 — Isolated Input API contract

Use only the existing official writable portable Kodi 21.2 external environment with no copied real profile. Correct the service configuration against official version-specific settings and a genuine loopback socket/listener probe:

- before enabling anything, establish exact setting schema/version, free high port and loopback-only bind;
- create disposable test-only credentials in memory, disclose none, retain none, disable the service afterwards;
- no LAN interface/listener exposed merely to obtain a result;
- if the setting cannot bind safely, report that precise blocker and do not call Input APIs.

After safety setup, send actual supported `Input.ExecuteAction(select)` and separately labelled `Input.Select`. Direct action-only SELECT must have no prior addon Click and exactly one intended navigation without a fake echo. Match echo NOP, missing vs expired token, independent fresh Enter and non-SELECT cancellation with real IDs/order/timing. Correct the earlier public RPC response ingestion allowlist and cancellation-derived metadata offline before launch. The configured 250 ms value is not a universal Kodi constant.

## Part 4 — Real fontscope completion

Reuse the last verified correct interpreter and normal production NocturneFontScope. Do not repeat the missing-interpreter or transport-repair loops.

- Restore the prepared portable baseline and record a new pre-manifest.
- Navigate by actual focus/PRESENT/screen/control predicates rather than TRACE_TIMEOUT/reused targets.
- Verify Home/media-grid/Search/files/detail where their public fixtures actually offer those destinations. Supply deterministic public fixture content for the intended media-grid fallback without altering production selection logic or using another screen as a substitute.
- Require the same real 11 aliases and NetflixFontsetHome.xml throughout the activation; capture public-only screenshots, visible focus and no overlap.
- Verify previous font, managed backup, all portable files and services/process cleanup. One fresh activation after the corrected harness; unachievable destinations stay labelled not-reached.

## Part 5 — Alternate Kodi 21.3/Estuary and Kodi 21.2/Confluence

Keep the bounded compatibility selection and do not add more versions/skins.

- Correct launcher lookup to the actual disposable PID/process tree; the existing unused `process` argument is not PID proof.
- Resolve foreground/focus setup using supported Win32/UI automation at that owned window only. Never send F12/navigation to another Kodi or user window.
- Preserve the actual original/primary launch exception in addition to any finalizer exception.
- Verify external executable/settings hashes, accepted addon archive and public fixture before one new activation per environment row.
- Require actual WindowXML initialization, selected layout, readable public screenshot, Home/media/Search/current-card/Back if reachable, and normal cleanup. Any failed launch before callbacks remains INCONCLUSIVE not a product incompatibility claim.
- Restore the Task 4–5 prepared baseline and real Store 60/60 final runtime/settings.

## Part 6 — Synthetic mutation acceptance

Use the externally reviewed mutation oracle, including real fixture outcome enums, actual write/watched-attempt deltas, exact fault/retry linkage and pending-action checks.

Before launch, prove the complete operator/candidate mapping offline: correct public file ID `930060`, native target geometry/current slot, visible action mapping, simulated fault/pending and held-epoch scenarios. Do not change retained historical records.

One fresh bounded public-fixture WindowXML activation executes the available cases:

- focus/navigation and browse cause no mutation;
- queue enqueue/dequeue with both logical and visible queue membership;
- Settings and explicitly synthetic playback return cause no implicit watched write;
- history removal and safe empty/inert result;
- watched success, exact service fault and one bounded linked retry;
- one held mutation through epoch/lifecycle change cannot overwrite newer membership or replay terminal/ACK;
- counter gates prove zero real-provider/network/account invocations and real user history cannot participate.

Every case retains its own proof and result; failure to establish a prerequisite fails closed for that case and cannot be backfilled by unit traces. Restore all runtime/log/fixture state and require no workers/dialog/handoff/process at quiescence. Any real product bug receives its own RED→GREEN regression and independent fix review before the closeout.

## Part 7 — New provider discriminator, without repeating exhausted evidence

Prior file playback reached generic demux failure without video in both Nocturne and Classic, and the response classification was inconclusive about underlying media accessibility. Do not query that same item again.

If a different available existing saved file can be selected without creating search history, permit **one** unchanged resolver→list item→production starter attempt with actual playback/render/frame evidence and visible Stop. Capture only public counters/status/frame statistics. If no such item or valid media exists, retain the concrete environment/provider blocker rather than fabricating success or applying an unrelated runtime patch. Natural Ended still requires a genuine finite rendered stream and visible seek; it is not inferred from Stop or fixtures.

## Execution order and review gates

1. Design approval and implementation plan.
2. Trough RED→GREEN source repair, tests and independent source review; then one native acceptance.
3. Independent offline harness contract repairs for CTA/empty, Input, font launcher/navigation, alternate-window ownership and mutation mapping. No production changes hidden in these fixes.
4. Sequential bounded native trials, never concurrent GUI operators. Unrelated offline analyses may run in parallel only if they share no mutable artifacts.
5. A new real-provider trial only as its own guarded discriminator, not a prerequisite for synthetic work.
6. Integrate every product fix through independent review and full tests. Restore all original/profile/runtime states after each native sequence.
7. Final whole-branch review, README/release checklist update, full tests on the final commit, final archive/CRC/account-privacy checks, exactly one ordinary GUI install and installed-runtime comparison. No publication approval is implied.

## Definition of done

Done means each listed domain has either a directly proven PASS, a proven product fix with regression, or a precise irreducible external/impossible-precondition blocker evidenced by the corrected harness. It does **not** permit relabelling unavailable provider media, unavailable fonts, unsupported host input or the user’s physical TV as PASS. Current archive, source and documentation must agree, all relevant tests must actually pass, and no real profile mutation, private evidence or diagnostic residue may remain.
