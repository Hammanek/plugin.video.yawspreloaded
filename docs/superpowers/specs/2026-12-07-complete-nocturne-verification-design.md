# Complete Nocturne verification design

## Intent

Increase confidence beyond the accepted Kodi 21.2 software-GUI/local-fixture baseline by testing the actual provider playback path and the remaining observable UI states, then proving normal alternate-font behavior in an isolated writable Kodi environment. Finish with controlled mutation tests and publication preparation, without destructive user-account operations or unapproved publication.

The user approved a sequential comprehensive approach. The baseline is final reviewed source HEAD `4004583bc503fcffb8368c7b2d24f8f7506f1dfd`, with production playback architecture `4d57d4adc2ae95b9ee58d7f2caadb680315f4b78`, full-suite evidence and the installed verified 2.3.3 archive.

## Goals

1. Establish whether an ordinary provider-resolved remote stream plays, renders and returns correctly through the unchanged production playback handoff.
2. Obtain missing CTA/focus, true current-row scrolling, stable-empty-rail and additional Click/SELECT observations where real native input paths permit them.
3. Exercise the real `NocturneFontScope` and `NetflixFontsetHome.xml` with registered Nocturne font aliases on a writable isolated Kodi/Estuary installation.
4. Check compatibility on a small explicit set of other available Kodi/skin environments without claiming support beyond the environments actually tested.
5. Exercise queue/history/watched mutation success, failure and lifecycle behavior only against controlled synthetic providers; no real-account mutations.
6. Produce accurate verification documentation, a physical TV/remote checklist and a release-ready source/archive if all scoped gates allow it.

## Non-goals and anti-goals

- No claim of physical remote/TV certification. The agent cannot operate or feel physical hardware; the user receives a result-only manual checklist.
- No real Watchlist, queue/history, watched-state, downloads, search-history or account deletion/mutation. Ordinary playback is authorized, and any standard provider/Kodi playback-history effect must be reported rather than hidden.
- No real-account destructive testing merely to fill a checklist. Controlled mutation providers only until separately and explicitly authorized by the user.
- No merge, push, tag, PR, release publication or worktree removal without a separate decision at that stage.
- No universal timing claim from configurable 0.250 seconds, no universal hardware claim from one Kodi build and no provider reliability claim from one request.
- No protected WindowsApps/skin modification, no copying real credentials to another profile, and no secret/query/title/private stream URL retention.
- No conversion of timeouts, external service failures, automation errors or unavailable environments into product bugs or passes without direct evidence.

## Approaches considered

### Chosen: sequenced acceptance with isolated environments and fixture labels

Run ordinary provider playback first on the clean accepted profile. Then cover remaining UI observations on that same accepted source with temporary observation only. Perform font/skin/other-version experiments in disposable Kodi profiles/installations. Use deterministic synthetic providers for empty results and mutation actions. This separates product behavior from provider/environment faults and provides a stop/fix/review gate before a later environment depends on the result.

Cost: multiple Kodi restarts and isolated runtime setup take longer than a single combined run. Benefit: the existing real profile and installed clean runtime remain recoverable, and results cannot silently inherit another experiment's fixture or skin state.

### Rejected: do everything in the real Store profile

It would require protected skin writes, profile font mutations or an enabled persistent debug service, and would make faults and cleanup harder to isolate. It explicitly conflicts with the user's protected-profile constraints.

### Rejected: more mocks only

Additional deterministic tests are useful but cannot establish remote-stream decoding, real font registration or unknown native input delivery. They are included where they are the correct layer, not substituted for native results.

### Rejected: indefinite cross-version/skin matrix

The request offers coverage of other available environments, not a guarantee for every Kodi release/skin. Scope is at most one additional officially compatible Kodi release and one additional compatible skin that can be installed in isolation, plus Kodi 21.2/Estuary. Unsupported/unavailable choices are documented limits rather than modified installations. Any larger compatibility program requires a new scope decision.

## Shared safety and evidence protocol

- One native GUI operator per Kodi instance. No concurrent operators against the same screen/profile and no simultaneous profile/runtime editing.
- Preserve current verified archive, installed-runtime snapshot, `advancedsettings.xml` and environment-specific skin/font backups before each modification. Restore the real profile to its final accepted runtime and original logging when observation ends.
- Production source changes require a reproducible defect, failing regression, scoped fix, relevant and full tests, independent source review and a fresh live recheck. Observation-only installed modifications never count as production fixes.
- Each native PASS requires native trace/count evidence plus relevant screenshots or numeric rendered-motion evidence. Screenshots alone never establish exact focused control, call count or operation identity.
- Trace only public screen/control IDs, indices/offsets, operation kind/sequence/generic status, epochs, booleans, thread identity, monotonic timestamps and lifecycle counts. Never print or retain credentials, tokens, account values, raw titles/queries, provider URLs, settings values or intent payloads.
- Real remote playback screenshots must not preserve private media frames. Capture native Started/AVStarted/media time/window and numeric frame-change/nonblack evidence; immediately redact any screenshot rather than copying identifiable content into reports.
- Fixture/test titles use synthetic public labels. Every fixture/fault/delay/environment override is explicitly named `SYNTHETIC_FIXTURE`, `SIMULATED_FAULT`, `SIMULATED_PENDING_READ` or `ISOLATED_ENVIRONMENT`; none is evidence of provider uptime.
- Quiescence requires no active player, active/pending Nocturne workers, private playback handoff, pending GUI timer/work, or unresolved observer thread. Normal final resource cleanup and original settings restoration are checked independently.
- Preserve sanitized transcripts with command argv, HEAD, start/end time, stdout/stderr, exit status and artifact hashes. An operator summary alone is not final primary test evidence.

## Stage 1 — ordinary provider-hosted playback

Start with the final clean, unmodified 2.3.3 runtime. No local media substitution, forced path, synthetic resolved URL, exception logger or player-control hook is active. Launch through ordinary Kodi UI and use an existing saved Search/files presentation without creating or deleting search history.

Use ordinary provider resolution and unchanged production list-item/starter handoff. Prove provider resolution once, production starter once on the original GUI owner, native Started and AVStarted, fullscreen video, positive media progress and real frame changes/nonblack rendering while the stream is actively playing. Provenance comes from the unmodified real resolver-to-player path, not inspecting/logging the private resolved URL.

Stop once and verify the exact original file control/index/offset and subsequent arrows/Back without a second search, start, modal or resource close at playback handoff. Close normally and prove once-only environment cleanup.

For a provider natural-End attempt, use an available safe item only after actual playback/rendering exists. Measure player duration numerically (never title/path), then seek near the end through visible Kodi player controls if supported. Let natural Ended occur without Stop and verify the same original owner/presentation, no autoplay and working input. If no supported visible seek/natural-End route is reliable, record the exact limitation; do not trim a remote stream, invoke private callbacks or substitute local media and call it provider Ended.

If playback does not start or render, classify separately: provider resolution failure, network/player failure, silent no-start, native renderer problem or Nocturne lifecycle failure. Preserve generic exception class/operation counts only. No local fixture may be used as a remedy to claim this stage. A proven product defect enters the source-fix workflow; an external/provider failure remains `BLOCKED/INCONCLUSIVE` for that specific case.

Exit gate: one real ordinary remote playback Stop path passes, or an exact evidence-owned blocker is documented before any downstream claim depends on it. Natural provider Ended is a separate result, not assumed from Stop.

## Stage 2 — remaining UI and input observations

### Asynchronous targets and layouts

Use bounded read-only pending wrappers and reversible installed-only observation. Establish a real stable CTA before its targeted NEW `PRESENT`, retain it through drain/quiescence, and prove no subsequent focus restoration steals it. Complete Home/Movies late-focus cases only if the focus precedes the relevant present and final real-focus restoration is observed. Missing opportunities remain inconclusive; no forced focus or activation is allowed.

Exercise actual pointer dragging/clicking of the visible scrollbar, wheel and PageUp/PageDown to a distinct grid/card offset and then activate the current target exactly once. Recover visible focus without a phantom/stale slot. Record actual offsets and current identities; mouse dragging is not scrollbar-proof merely because it survived a keypress.

Use deterministic controlled rails for stable-empty/inert/partial/error rendering, with no real account changes. For malformed/no-title/long labels retain safe rendering and localized empty-title behavior. Capture partial final rows and six-column identity through public indices not content strings.

### Click/SELECT variants

Try supported genuine Kodi input routes rather than private addon callbacks: additional real keyboard/mouse APIs and, only in an isolated profile with a temporary explicitly scoped input service, Kodi's supported native Input.action JSON-RPC path. The latter is software/native input evidence, never physical-remote proof. Any such service is disabled and original profile settings restored afterward.

Measure whether a direct action-only SELECT and a usable click token surviving beyond 0.250 seconds can actually occur. Test late missing-echo/fresh Enter with distinct native operations, epoch/screen identity and activation counts. Never inject a fake `onAction`, manufacture an echo, reuse someone else's token, or call the early-token lost-input ambiguity a defect. Preserve millisecond quantization and actual delays. If the platform cannot generate a variant through supported input paths, record that boundary specifically rather than looping attempts.

Exit gate: all genuinely generated scenarios have exact traces/screenshots and once-only behavior; unavailable variants have bounded attempts and precise remaining limits.

## Stage 3 — real Nocturne font and XML in isolation

Use a temporary Kodi installation/profile under the approved external test directory, with a writable official Estuary skin and no copied real-account settings/tokens. The Microsoft Store protected profile remains untouched and closed while this environment is configured.

Install the exact accepted addon ZIP there. Provide only synthetic/public metadata/providers needed for rendering; do not require network account credentials. Normal `NocturneFontScope` must discover its prerequisites, activate Nocturne aliases normally and retain `NetflixFontsetHome.xml` for the entire activation. No `fontset_scope` no-op override is accepted for this stage; that older experiment remains structural-only.

Record the actual original/current font-selection state in public boolean flags, managed Font.xml registration and exact selected XML name. Do not persist protected values or raw unrelated profile content. Capture navigation, cards/hero/CTA/files if supplied by public fixtures, typography/overflow and normal close. On scope exit and environment close, prove previous font selection restored and managed backup/font-writing behavior matches production. Preserve pre-/post-file manifests and restore the disposable profile to its prepared baseline between experiments.

A font-prerequisite or download/skin installation failure is an environment blocker, not a successful font fallback acceptance. The final results separately identify ordinary Store Noto layout, older forced structural XML and this normal writable-fontscope result.

## Stage 4 — bounded alternative environments

Within the isolation budget, attempt at most one additional officially compatible Kodi release and one additional compatible skin. Reuse synthetic/public fixtures and the same normal addon installation/native operation path; do not copy real accounts or import current full user profile.

For each attempted environment record exact version/skin identifiers from public build/config metadata, source ZIP hash, XML selection, constructor/navigation, stable layout/focus and normal close. If Nocturne font/fontscope is unsupported there, use the accepted functional fallback and document it. A successful 21.2/Estuary result remains a separate row and is not generalized to these environments.

An unavailable official release/skin is documented with what was attempted and which supported artifact was missing. No unsupported fork, protected-system overwrite or compatibility claim is created to fill the matrix.

## Stage 5 — controlled mutation and error workflows

Use deterministic test providers and installed-only/public fixture corridors against actual WindowXML callbacks, not the real Webshare/TMDB account. Synthetic public media identities cover:

- enqueue/dequeue and matching label/action on queue rows before/after Settings and persistent playback;
- history removal and empty/inert results in fixture state;
- watched success/failure with an explicit action only and no implicit watched mutation on browsing/playback;
- late stale mutation outcomes, invalidation, error retry and single-flight conflict handling;
- final membership refresh generation/epoch and once-only resource closure.

Verify exact action kinds, sequence and current generation, user notification class, pending action lifecycle, no duplicate terminal and no real account/provider invocation. Include unit regressions for any discovered real defect and end with no active synthetic workers. These results demonstrate product orchestration against controlled providers, not live-account effects. Real destructive actions stay outside scope unless separately requested and authorized afterwards.

## Stage 6 — verification, physical checklist and release preparation

Update `docs/verification/2026-12-07-nocturne-remote-router.md` (including replacing transitional statements whose reviews are now complete), README if user-visible behavior/support statements changed, and a separate concise evidence index. Keep historic failures distinguishable from current accepted outcomes and explicitly list blocked/inconclusive cases.

Write a physical TV/remote checklist for the user: real arrow/OK/Back behavior, held/repeated input, Click/SELECT feel, small/large text, scrolling, playback Stop/Ended and recovery after errors. It contains no unobserved TV PASS marks and is not a substitute for the user's actual check.

Run focused and complete tests at the final HEAD, retain full transcripts/exit codes, independently review all production and evidence changes, and verify ZIP/HEAD/installed bytes. Rebuild only from the accepted committed source using `scripts.verify_release.verify_release`; preserve obsolete/rejected candidate archives outside the repository and report the sole final SHA-256/size/count.

Before any actual remote publication, separately present final source commit, tests, release limitations, intended commit/tag and binary attachment for user approval. No merge/push/tag/PR/release or worktree removal is implied by this design approval.

## Stop conditions and completion semantics

Stop dependent work and enter the scoped fix process for a reproducible product failure, privacy leak, unexpected account mutation, one-time operation duplication, leaked worker/resource or unrecoverable runtime state. External unavailability without product evidence yields an environment-limited result, not more risky experiments.

Completion means every scoped stage has a separate `PASS`, `FAIL`, `BLOCKED` or `INCONCLUSIVE` result, with exact evidence and remaining limitations. It does not mean all conceivable devices, providers and destructive actions were tested. Physical verification, real-account destructive actions and remote publication remain explicit later decisions.
