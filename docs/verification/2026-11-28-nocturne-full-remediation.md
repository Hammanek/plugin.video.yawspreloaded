# Nocturne full-remediation verification

## 2026-11-28 — Task 9 / RA-VIS-01 native glyph/row-band diagnosis

Status: **UNRESOLVED at the real-texture source/decode/scaling boundary; no production correction authorized.** The requested report is `.superpowers/sdd/2026-11-28-nocturne-full-remediation/task-9-report.md`. This section records the bounded result, not a fix.

### Raw paths and coordinates

- Original raw evidence:
  - `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\repeat-audit\audit_run_3_visual_probe\02-movie-detail.png`
  - `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\repeat-audit\audit_run_3_visual_probe\02b-movie-detail-dwm.png`
- Current same-public-item sequence: `repeat-audit/font-probe/real-state-05/movie-auto-{0,1,2}.png`, `movie-dwm-{0,1,2}.png`.
- Task 4 no-op: `real-state-05/movie-after-memoized-noop-auto.png`; same signature and same local pixels.
- Reversible hero test: `real-state-05/movie-hero-off-{auto,dwm}.png` and `movie-hero-restored-{auto,dwm}.png`.
- Corrected matched native run: `repeat-audit/font-probe/matched-probe-02/flat-{auto,dwm}-{0,1}.png`, `flat-height100-auto.png`, `flat-height41-restored-auto.png`, `ruler-{auto,dwm}.png`.
- Additional timed real sequence: `repeat-audit/font-probe/real-state-01/movie-{auto,dwm}-{0,1,2}.png` over 0/1.2/5-second sampling states.
- The contaminated first harness attempt is preserved under `matched-probe-01/`; its overlapping body/plot pixels are excluded rather than misattributed to production.

All capture methods were owned foreground fullscreen 1920×1080: auto is Win32 `PrintWindow PW_CLIENTONLY|PW_RENDERFULLCONTENT`, with exact DWM `ImageGrab` pairs. Manual inspection used raw full frames and unannotated per-control ROI crops plus nearest-neighbour 4× derivatives, never just whole-frame hashes.

Runtime `getPosition()`/`getWidth()`/`getHeight()` in 1280×720 space:

- 1002 Label: `(32,187,1060,66)`, source `font52_title`; image ROI `(48,281,510,380)`.
- 1003 Label: `(32,253,900,25)`, source `nocturne_body`; image ROI `(48,380,820,417)`.
- 1004 TextBox: `(32,278,420,41)`, source `nocturne_plot`, spacing 1.136; image ROI `(48,417,678,479)`. Wrapped-line strata are local y=0:31 and 31:62.
- 1005 Button: `(32,329,149,36)`, source `nocturne_action`; probe ROI `(48,493,272,547)`.
- Full geometry/actions/visibility and explicit unavailable per-control font observations are in `real-state-05/events.jsonl` and `real-state-05/analysis/runtime-control-local.csv`. `Nocturne` was the actual global fontset; a runtime per-control font getter was unavailable. The probe's `Task9Diagnostics` global set used identical font files/sizes, with only the named 1.000 spacing alternate changed.

### Local numeric and manual findings

- Valid duplicate title, metadata/body, plot, and action controls at distinct positions: **0 changed local pixels for every pair**.
- 1004 same-origin height-only 41→100: **0/39,060 changed pixels in its first-two-line 630×62 ROI**. Restoring 41 also gives 0 differences. No clipped third-line fragment and no two-line raster shift were observed.
- Current spacing 1.136 vs 1.000: 4,751/94,500 changed pixels (5.02751323%), bbox local `(0,35)-(434,57)`. Only expected second-line rows move; rows 0–34 remain unchanged. This is not evidence for a spacing correction.
- Shadow on/off: 5,255/94,500 changed pixels (5.56084656%), local bbox `(2,13)-(624,57)`; manual ROI shows normal shadow/edge differences, not a disappearing foreground scanline.
- Single-line Label vs TextBox: 13/39,060 changed pixels (0.03328213%) in a 2×9 local region, not row-wide banding.
- Text-free generated-gradient right edge: maximum mean absolute adjacent-row channel delta 1.0 over 1080 rows; raw full frame and ROIs remain smooth.
- Original→current same-public-item title/metadata/plot ROIs: **0 changed pixels in all three** (462×99, 772×37, and 630×62 respectively). PrintWindow/DWM/no-op/hero-restore comparisons also have zero changes in those ROIs. This specifically bounds Task 4: memoized suppression neither creates nor removes the measured original pixels.
- Hero hidden removes broad imagery bands while all text remains present; restored hero exactly reproduces the pre-hide raw frame (`dab98d5dcf7b9db921b6294c202f2031e7b8ccdee6896a79522344a2ac60dba6`). Real timed series also remained deterministic (`1aec1165a7e012719436efe0d28115861d0a96d0bf71a8e8a839e9c79c946a06`). Hashes supplement manual inspection; they are not the causal evidence.
- An old/current first-card comparison is rejected as uncontrolled because 71.39175258% changes accompany real card/focus/image-state differences. Only same-current-state pairs were used for card local comparisons.

Metrics/raw ROI locations:

- `font-probe/matched-probe-02/analysis/matched-control-local-metrics.json`
- `font-probe/matched-probe-02/analysis/matched-control-row-metrics.csv`
- `font-probe/real-state-05/analysis/real-baseline-current-local-metrics.json`
- `font-probe/real-state-05/analysis/runtime-control-local.csv`
- `font-probe/real-state-row-metrics.csv` and `font-probe/real-state-metrics.json`

### Verdict, next experiment, production/testing and cleanup

No selected font/layout cause means no production RED test was authorized and no production source/test/layout was edited. Production RED/GREEN/focused tests/full suite were not run in Task 9; no suite success is claimed. Classic, CTA/Home/card placement, current two-line plot geometry and source/deploy files remain unchanged by this task.

Next discriminating experiment: hash and dimensions only for the exact clone texture bytes (no paths/URLs/content text), offline-decode those bytes, then display the same bytes at 1:1 and production 1.5 scale with fixed text/background and reversible texture movement. Compare image-local and text-local rows manually/numerically against a same-size generated texture to distinguish encoded source bands, cache decode, and destination scaling. A production correction still requires a new focused RED after one of those causes is isolated.

All external helpers/XML/artifacts are confined to `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\repeat-audit\font-probe\`. Fresh `final-environment.json` confirms `lookandfeel.font=Default`, external RPC `false`, zero owned clone processes, and 53/53 source/deploy runtime hashes matched. Helpers and cloned Estuary `Font.xml` were restored byte-for-byte; no main Kodi/profile/firewall or production deployment was changed. **No commit, tag, release, network/profile mutation, or unrelated production edit was made.**

## 2026-11-28 — Task 9 continuation / texture boundary: RECLASSIFIED_SOURCE

### Hypothesis → exact bytes → native result → verdict

The single tested hypothesis was that the specific broad polygons/bands in RA-VIS-01 already belong to the exact real current hero source raster, not font/glyph rendering.

1. **Exact real seam and intact bytes.** The current production `detail_card.art` reference resolved directly through the clone's existing `Textures13.db` row and `Thumbnails` cache. Nonsecret label `real_hero_current_clone`, JPEG **780×439**, 39,939 bytes, SHA256 `e6ed4207b569b74f22519d64153674f23fa654798355f6e2fe6756467ffa5f48`. `real-texture-extract-03/real-hero-source.bytes` and `real-hero.jpg` are byte-identical. No URL/cache path/account/media free text was exported. Offline output is `offline-real-hero.png`; row metrics are `offline-source-row-metrics.csv`.
2. **Controlled native states.** Accepted `native-texture-04` contains auto+DWM pairs for identical real bytes at true **1:1 = 780×439**, nominal **1.5× = 1170×659** (ideal Y 658.5 rounded to integer), production control destination **1920×1080**, reversible origin 0→80→0, and a same-dimension known generated reference at 1:1/1.5/production/move. Every state was manually opened with the image reader; all 20 full raw screenshots and specific crops are retained.
3. **Source mapping.** Using independent width/height **control/source dimension ratios** `(2.46153846,2.46013667)` for approximate geometry only, reported screen ROI `(1320,0)–(1900,417)` maps to source approximately `x=536.25:771.875,y=0:169.503`; exact integer comparison ROI is `(536,0)–(772,170)`. Both production and replica use aspect-preserving `<aspectratio>scale</aspectratio>`; these ratios are not exact source-pixel sampling axes, whose subpixel behavior remains unavailable. The same polygons are plainly visible in:
   - `native-texture-04/analysis/offline-reported-source.png`;
   - `native-texture-04/analysis/real-1x-auto-image-local.png`;
   - `native-texture-04/analysis/real-app-reported-production-roi.png`;
   - `native-texture-04/analysis/real-production-auto-image-local.png`.
4. **Local measurements.** Offline real→native 1:1 ROI has mean absolute channel delta 0.56629279 and median/p90/p99 of 0/1/4, but luma structure correlation **0.9998814361**. Real-app→byte-matched native production ROI has mean absolute channel delta 3.23739216 but luma correlation **0.9981385666**, horizontal gradient correlation 0.9961069023 and vertical 0.9892792143. These are structural matches, not claims of raw decoder/overlay equality.
5. **Movement/restores/modes.** Real/reference +80 px aligned text-free moves, move→restore, full-cycle 1:1 restore, all 10 image-local auto/DWM pairs, all 10 fixed-text auto/DWM pairs, offline reference→native 1:1, and real-app auto→DWM produced **0 changed pixels**; 26 such local comparisons passed external validation.
6. **Control and text limits.** The known reference is 780×439 RGB smooth gradients with deterministic +48 guides every 64 source rows, SHA256 `8d9cd20d3fb1e4b4ce7b3cb3f2d248cd3e3296b6e0bc801aba8944cba0d81503`. Its offline→native true-1:1 ROI is exactly pixel-identical, and it does not contain the real polygons. It is an artifact-production control only, not RA-VIS-01 cause evidence. Native sampling internals remain unavailable; only runtime positions/dimensions and raw output pixels are used.
7. **No third-line/cut production text.** Raw original `native-texture-04/analysis/real-app-full-two-line-plot-roi.png` `(48,417)–(678,479)` contains exactly two complete production lines, no third-line/cut fragment. Accepted native `-04` uses a fixed single-line text control so cross-texture comparisons have no harness text clipping either.

**Final verdict: RECLASSIFIED_SOURCE.** The specific broad movie-detail hero band/polygon structure is source-raster artwork content, stable offline/native/scaled/moved, not a font/glyph defect. This classification is bounded to the exact reported ROI; it neither fixes nor masks anything and does not claim all possible renderer defects impossible. No font/image/layout/production test/file was edited, so no production RED/GREEN/full suite was authorized or run.

**Reviewer documentation note:** “actual axis scales” was overprecise terminology for independent width/height control/source dimension ratios, not exact source-pixel sampling axes. Aspect-preserving `<aspectratio>scale</aspectratio>` and unavailable subpixel sampler behavior are now explicit. Numeric dimensions, ratios, ROI mapping, true-1:1 result, matching polygons and source reclassification are unchanged; subpixel mismatch has no causal effect.

### Full accepted artifact/metric links and cleanup

Root: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\repeat-audit\font-probe\texture-boundary-01\`.

- Full native pairs: `native-texture-04/{real-1x,real-1_5x,real-production,real-production-moved,real-production-restored,reference-1x,reference-1_5x,reference-production,reference-moved,final-real-1x}-{auto,dwm}.png`.
- Complete local ROI list: `native-texture-04/analysis/texture-boundary-metrics.json` → `roi_paths`; every accepted raw crop is in the same directory.
- Numeric comparisons/rows: `texture-boundary-metrics.json`, `accepted-native-row-metrics.csv`, `row-comparison-details.json`, `decoder-amplitude-and-structure.json`, companion `*-row-amplitude.csv`, and corrected scale plan `texture-scale-plan-v2.json`.
- Rejected/incomplete attempts are preserved: initial cache resolution failures before `real-texture-extract-03`; `native-texture-01` has no images (bad resource argument); `-02/-03` remain informative about textures but are excluded from accepted text comparisons because their longer harness text clipped.
- Fresh `texture-boundary-final-environment.json`: Default font, external RPC disabled, zero owned clone processes, **53/53** runtime source/deploy hashes matching, 26 zero-difference local comparisons accepted. Latest launcher also restored helper/font XML and exited normally.
- No playback, production deployment delta, main-profile/firewall change, commit, subagent, tag or release occurred. **Task 10 remains; the whole remediation is not declared complete.**

## 2026-11-28 — Task 10 / fresh native acceptance and measurements

Status: **DONE_MEASUREMENTS for required populated Nocturne routes, real production CTA playback and confirmed Player.Stop; independent whole-range approval remains pending.** Complete evidence and limitations are in `.superpowers/sdd/2026-11-28-nocturne-full-remediation/task-10-report.md`. No production source was edited by Task 10 and no reviewer was spawned.

### Final raw-run identity

- Required Nocturne-fontset/playback run: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\repeat-audit\full-remediation\full-remediation-native-20261128-215526-1636-acceptance\`.
  - 229 contiguous Task-8-schema events, 28 checks, 17 manually read full 1920×1080 PNGs, native and strict acceptance passed, Kodi exit 0.
  - `events.jsonl`, `summary.json`, `native-checks.json`, `capture-manifest.json`, `manual-visual-review.md`, `playback-evidence.json`, `measurement-summary.json`, before/after deployment hashes and quick checks, launcher status are retained.
- Supplemental Default-font layout run: `...\full-remediation-native-20261128-215752-6124-layout\`.
  - 233 events, 25 checks, 6 manually read full PNGs, native Back close and strict validation passed, Kodi exit 0.
- Earlier rejected/incomplete and bounded-subset attempts retain their original unique directories; none was renamed into accepted proof. Final fresh verification/test output is under `...\full-remediation-verification-20261128-223342-18024\`.

Source/deployment matched **53/53** runtime files with set SHA-256 `755c4e7c7a8365fa2f7ba287debcd1d58a187f69e6480e451d5e209963187ccb` before and after. The incumbent was first verified against the candidate, so **zero replacements** were needed. Seven isolated clone SQLite `quick_check` results were OK before/after. Both launchers started/ended Default font, disabled external RPC and restored helper bytes; fresh final process enumeration found no owned clone process. No main Kodi/profile, credentials, tokens, stream URLs, host firewall or synthetic native profile data was accessed/exported/mutated.

### Functional, visual and real playback acceptance

- Real Home/movie focus, Movies, Shows, show detail, six seasons, 77 episodes, episode detail/Back and populated watchlist (67 movie/32 show) all passed with real current content and full images. Populated ordinary manual Refresh completed with valid focus/card assertions.
- Original movie detail → real Webshare → Back returned to the **same original movie card/origin with CTA focus 1005**. Results returned **358 actual files**, neither reduced to 10 nor forced to a historical count. A late ordinary notification after Back caused no Select/play/presentation change. Five genuine Select actions and four primary invocations had zero notification-created Select/play delta.
- Movie/show search CTAs had no file-play icon and did not start playback; real file card selection opened file detail and only the actual file CTA displayed play semantics. Nocturne title/metadata/plot/action text kept two complete plot rows and no third cut fragment; native focus was white, not foreign red.
- Actual provider-real file detail → ordinary production `SendClick(13000,1005)` started real video with positive progress. `17-playing-video.png` is actual letterboxed provider video, not a generated nonblack stand-in. Internal JSON-RPC **Player.Stop** then produced an empty active-player roster and both inactive player checks:
  - active playback until Stop: **15.000 s measured/rounded**, media-time advance **14.813 s**;
  - actual inactive-player confirmation: **0.063 s** after Stop.
  - No harness `PlayMedia`, URL injection, substitute source or playback fallback was used. Historical 15.047/15.234 s was not reused.
- All 17 final Nocturne-fontset PNGs were opened manually, not just validated by nonblack/hash. The first seasons capture already contains content and is not claimed as visual Loading; the earlier native Loading-control event is retained separately. Real empty/error startup and post-destroyed-window late notification were not fabricated and remain unclaimed.

### Final operation metrics (ms; provider waits off GUI)

| ID / kind | Loading | Provider | Worker | Decode | Operation wait | Content ready | Actual cards/focus |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| 1 previews | 2.441 | 48.909 | 126.247 | 7.736 | 132.170 | 380.902 | 20+20+20 / 5001 |
| 2 discovery | 2.933 | 46.901 | 58.461 | 7.822 | 62.624 | 148.356 | 20 / 2002 |
| 3 movies watchlist | 34.334 | 0.000 | 27.807 | N/A | 41.766 | 440.555 | 20+20 / 5001 |
| 4 shows watchlist | 3.921 | 0.000 | 43.945 | N/A | 49.854 | 130.362 | 20+20 / 5001 |
| 5 seasons | 1.784 | 126.578 | 130.496 | 6.411 | 133.382 | 219.966 | 6 / 1005 |
| 6 episodes | 6.406 | 57.033 | 87.359 | 9.206 | 100.588 | 241.437 | 77 / 5001 |
| 7 watchlist open | 4.367 | 0.000 | 74.988 | N/A | 83.692 | 171.771 | 67+32 / 5001 |
| 8 manual watchlist | 3.395 | 89.776 | 128.882 | 12.902 | 136.562 | 254.645 | 67+32 / 1008 |
| 9 Home previews | 12.222 | 0.000 | 53.667 | N/A | 62.545 | 238.078 | 20+20+20 / 5001 |
| 10 Webshare | 8.162 | 0.000 | 314.668 | N/A | 332.508 | 444.795 | 358 / 1005 |
| 11 Webshare reopen | 2.981 | 0.000 | 325.864 | N/A | 340.309 | 463.096 | 358 / 1005 |

Content-ready includes GUI/focus/harness scheduling; terminal decode is terminal store/validation/copy time, not codec/GPU time. All 11 operations had one consume/logical ACK/ACK attempt and all were fresh; stale/failure/queue/orphan counts were zero. Overall 85 callbacks were 0.009–101.151 ms, p50 17.141, p95 84.992. All smaller operation groups withheld p95 for inadequate support.

Root loads 11 (77,197 final bytes), pair attempts/successes 3/2, explicit sequential full-watchlist and four-read manual fallback, latest Home single shared preview. Reset slots 337 with 17 reused slot observations; hero 145 writes/29 changed groups versus 64 unchanged calls; action 504 writes/30 changed groups versus 65 unchanged calls. Precomputed scalar clock argument durations remain unavailable rather than invented. Coordinator active/pending max 1/1, local TMDB jobs/waiters max 2/2. Six nonsecret job/waiter aliases all ACKed once; 11 real workers closed with `is_alive=False`, close samples 6.287/2.001 ms CLEAN, no lifecycle timeout.

Process checkpoints (CPU cumulative seconds / RSS MiB): Home 3.3125/222.641; episodes ready 10.1875/210.191; Webshare before play 15.640625/200.266; playback started 18.40625/446.895; inactive confirmed 27.328125/327.984. No leak inference. External capture overhead remained separate: **40,334.427 ms total over 17 images, 2,196.631–2,690.208 ms each**, no FPS/GPU claim.

Historical synchronous seasons 1106.913–2091.786 ms and episodes 1123.143–1159.904 ms remain baseline observations. Current ordinary callbacks were seasons **55.816 ms**, episode Select **77.239 ms**, with operation waits/content-ready in the table above; timing definitions/cache/provider payloads differ, so these are asynchronous route observations, not a universal improvement guarantee. Old Home onInit 216.362–217.191 ms, old RSS 217.000–218.320 MiB and old playback are baseline-labeled only.

### Verification totals and package

- `python -m unittest discover -s tests` → **984 tests, OK (skipped=3), exit 0**, 91.150 s.
- Current Task 8/10 external discovery → **46 tests, OK, exit 0**.
- Four applicable legacy capture/acceptance modules → **14 tests, OK, exit 0**.
- Raw legacy discovery was also retained: **14 run, 1 error, skips 3, exit 1**, solely the existing sandbox builder intentionally refusing the already prepared clone. Its applicable non-builder modules pass and the approved clone was not replaced.
- Full required and supplemental `validate_acceptance` → **both exit 0**. `git diff --check` → **exit 0**, only configured line-ending advisories.
- Whole-range source package: `.superpowers/sdd/2026-11-28-nocturne-full-remediation/task-10-full-range.diff` (519,832 bytes; SHA-256 `049aded8762c00a746f883c7e56bb814025b4a9606b8a9d3da408c3b77d22f7b`), `task-10-source-hashes.json`, `task-10-package-scope.md`. README/unrelated/raw/private material is excluded.

Final cleanup: 11 actual Nocturne read workers closed with zero live worker, both Kodi processes exited 0, no remaining clone process or external RPC listener, Default restored and 53/53 source/deploy matches. No README edit, commit, tag, push, release or installer occurred.

**Remaining concerns for independent review:** Default-font `NetflixHome.xml` screenshots retain top-navigation crowding and CTA/text compression/truncation; this is not covered by Task 9's exact-source `RECLASSIFIED_SOURCE` finding. Empty/error startup/post-destroyed-window late notification were not supportable without real state, Loading pixels were not caught, and scalar argument timings/FPS/GPU/leak remain unavailable. Overall approval is not claimed.

## 2026-11-29 — Action-width Task 2 / fresh combined CTA+top-nav acceptance

Status: **DONE_MEASUREMENTS for reviewed adaptive CTA/top-nav native routes, real Nocturne production playback/stop and integrity packaging; final whole-range approval remains pending the controller's reviewer.** Full evidence, both operation tables and limits: `.superpowers/sdd/2026-11-28-nocturne-action-text-widths/task-2-report.md`.

- Accepted Nocturne run: `repeat-audit/action-width-probe/task2-combined-nocturne-20261129-002/acceptance/` — 244 schema events, 31 native checks, 17 manually read full PNGs and associated ROI reads; strict exit 0. Accepted Default run: `task2-combined-default-20261129-002/acceptance/` — 243 events, 28 checks, six manually read PNGs; strict exit 0. Observer-only rejected attempts `task2-combined-nocturne-20261129-001` and `task2-combined-default-20261129-001` remain separate and are not proof.
- Active source/clone identity is freshly verified **54/54**, explicitly including both new helpers, set SHA-256 `1464676b6614cf6396bf9f37055a75b665053cac747802be6e598869e6d9c1db`. Exact old scoped incumbents were verified before deployment and restored after. Current helper `nocturne_action_layout.py` is included in both active manifest and package; its old incumbent is absent after restore.
- Original movie detail→Webshare→Back restored the actual same movie object/origin/focus; current real file count was **10**, not forced to old 358. Search-menu content/focus passed, but zero real saved-query cards meant removal was native-unavailable rather than fabricated. Notification-created Select/play remained zero. Nocturne 12 and Default 13 operations each owned one consume/logical ACK/ACK attempt; all real workers closed not alive.
- Real provider file card→Nocturne `SendClick(13000,1005)` produced active time-advancing video and a manually read real video PNG: **15.000 s wall, 14.884 s media advance, 0.032 s Player.Stop→inactive/empty roster**. No `PlayMedia`, URL injection or substitute media.
- Full/ROI inspection confirms complete short Play/long Webshare/all secondary labels, correct file-only icon/padding, six-unit CTA gaps, Default 2004/2005 separation with untouched branding and unchanged Nocturne geometry. Nocturne two-line plot remains complete; Default's separate legacy three-line band is not mislabelled. `06-seasons-loading.png` already contains content: Loading pixels unavailable, guarded native Loading controls separately proven.
- Fresh Nocturne callbacks: 91 samples, p50 15.158/p95 79.492 ms; seasons 56.176 and episode Select 60.144 ms. Twelve operations are fully tabulated in the report with provider/worker/decode/wait/ready and actual focus. Default callbacks: 93 samples, p50 15.034/p95 85.143 ms, actual max 1098.645 ms retained; 13 operations tabulated. Small groups withhold p95. No universal performance/FPS/GPU/leak claim.
- Nocturne roots/writes: 11 root loads; 353 reset slots; hero 145; action 711 (30 changed groups/71 unchanged calls); nav 150 (10/89). Default: 12 roots; 396 resets; hero 155; action 757 (32/77); nav 165 (11/96). Real worker rosters 12/13 closed and zero live. Nocturne bounded CPU/RSS checkpoints and both capture overheads are in the report.
- Tests: **1008 OK (3 skips)**, external **46 OK**, applicable capture/acceptance **14 OK**, both native validators exit 0, `git diff --check` exit 0. Raw legacy discovery remains **14 run/1 error/exit 1**, solely the prepared-clone `FileExistsError` guard; no destructive bypass/replacement.
- Package: `task-2-full-range.diff` (35 inputs, 546,235 bytes, SHA-256 `b0afaffbf2a1171d6e0857a93fb6d09ff200f9f51b826b79b1f78c2d2d8ea607`), `task-2-source-hashes.json`, `task-2-package-scope.md`. Final Default/RPC-off/no-listener/no-owned-process/worker, helper/incumbent restore and seven DB quick checks passed. No commit/README/release change.

## 2026-11-29 — Final whole-range review fix wave / worker lifecycle, origin rails, watchlist pair

Status: **DONE for the scoped candidate and required test/native gates; controller re-review remains next. No commit, release, subagent or whole-program approval.** Complete RED/GREEN evidence, rejected runs, source references and limitations are in `.superpowers/sdd/2026-11-28-nocturne-action-text-widths/final-fix-report.md`.

- Consume and one terminal-delivery ACK now finish inside each genuine bounded worker before a current detached outcome can notify; GUI drains only fence/apply. Old Default 1098.645 ms GUI callback with 1072.457 ms terminal-poll→ACK is preserved in the prior dataset. Fresh guarded original-ACK callbacks before release were **0.778 ms Nocturne** (worker 15652, GUI 14276) and **0.959 ms Default** (worker 20104, GUI 8696); every terminal poll/ACK matched its own original worker. Actual max GUI drains were 46.271/61.450 ms.
- Original movie detail now retains the exact immutable origin rails/controller selection through entry and ordinary Back. Both native layouts proved **two rails/40 actual cards**, same Rail/Card/native identities, selected section 0 and CTA focus 1005. Full frames and fresh two-rail/CTA/top-nav ROI crops were manually read; their entry→Back differences are zero. Metrics bind entry/Back to the same movie and separately bind file detail, preventing file-CTA attribution to restored movie state.
- Coordinator and window share canonical watchlist-pair currency for open/manual/single-category refresh. Unit/Event proof covers both reverse directions, retries, unrelated source independence and literal exact-once worker cleanup; stale cleanup-only outcomes cannot emit a focus-stealing wakeup. Authentic native ordinary-delay→manual-first completion retained **99 manual cards** and one consume/ACK for each operation in both layouts.
- Tests: final project **1016 OK (3 skips)**; focused coordinator/Webshare **204 OK**; observer **46 OK**; applicable native/path/capture **14 OK**; diff-check exit 0. Earlier killed launcher bounds and all rejected native attempts 001–006 remain separate, never relabelled as success.
- Accepted runs: Nocturne `final-fix-nocturne-20261129-007/acceptance` — **244 events/17 captures/37 checks**, and Default `final-fix-default-20261129-001/acceptance` — **242 events/6 captures/34 checks**. Combined validator and seven DB quick checks passed. Runtime source/deployment set is **54/54**, SHA-256 `f7c35e518b6af4a42de9f4154b6cfd7ae51fefacc65728a97647fae4fdc2022f`; all five scoped and all unscoped incumbents restored.
- Production CTA playback remained real: **15.016 s active, 14.881 s media advance, 0.046 s Player.Stop→inactive/empty** with a manually read real video frame. No `PlayMedia`, URL injection, synthetic profile cards or second claimed Default playback.
- Final cleanup: Default/RPC-off, zero owned process/listener/live worker (12 Nocturne + 13 Default stopped), exact helper/incumbent restore and executable identity verified. No main profile/firewall/production-main change.
- Packages: `final-fix-wave.diff` (36,700 bytes, `953945c09b80e696cec0bb5cb9d779f22db9682e668c44d99926be48f782d689`) and `final-fix-whole-range.diff` (35 inputs, 562,339 bytes, `3c9c610f8d9933640f03fc1453a7b813b5a6fc6ba09984a542242b65fa12b622`), with source-hash/scope manifests. Raw combined cleanup/invariant evidence is in `final-fix-verification-20261129-001/`.

Native ordinary→manual reversal was authentic/delayed; reverse manual→ordinary is Event/worker-unit proven rather than fabricated natively. Saved-query removal remains unavailable with zero real saved queries. No new FPS/GPU/leak or historical Loading-pixel claim is introduced.
