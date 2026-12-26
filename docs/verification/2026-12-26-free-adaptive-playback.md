# Historical verification — adaptive free playback and Nocturne CTA in v2.4.1

This report preserves the behavior of released v2.4.1. Its complete-download fallbacks are superseded by [the rejection verification from 2026-12-27](2026-12-27-free-playback-rejection.md) and are not the behavior of the 2.4.2 candidate.

Date: 2026-12-26
Scope: changes after plan/design commits `60c5258` and `0dc2513`
Environment: Windows, Microsoft Store Kodi 21.2, existing free Webshare profile, deployed candidate runtime only.
Privacy: no access token, account identifier, credential setting, definitive media URL, or release archive is included here.

## Automated verification

Commands run from the isolated worktree with Python bytecode writing disabled:

```powershell
python -B -m unittest discover -s tests
python -B scripts/verify_release.py
git diff --check
```

Fresh final result for the committed implementation plus the live-visibility regression fix:

- unittest discovery: **Ran 1437 tests in 99.046s — OK (skipped=4)**. The skips are the suite's existing platform/environment skips; no new skip was added.
- Release verifier: exit 0, reported `version=2.4.0`, 66 runtime files, and a package hash. The generated archive was not published.
- `git diff --check`: exit 0.

The live-visibility fix was test-driven. Both XML contract tests first failed because control `1012` had a static `<visible>false</visible>` child. After removing that child from the paired layouts and retaining the existing empty/hidden initialization in `onInit`, both contracts and the existing countdown/Back tests passed. This addresses a real Kodi behavior that the fake GUI control did not reproduce: Kodi reported `isVisible() == False` immediately after `setVisible(True)` while the static condition was present.

The independent whole-change review then produced one bounded correction series, each with a failing behavioral regression before its implementation:

- A fast-burst/60-second-gap/trickle fixture exposed the fixed five-second denominator. Recent throughput now uses the real retained sample span when it exceeds five seconds. The updated adjacent adaptive fixture expected and received the more conservative hand-derived target 913,108 bytes.
- MKV failed a new test by handing off at 4096 bytes without progressive-playback acceptance. MKV now requires the complete file; AVI retains the demonstrated adaptive path.
- Complete MP4 without a complete top-level `moov` failed its changed test by returning a path. It now waits for declared completion and terminates with `FreePlaybackError`; a valid MP4 still hands off early after `moov`.
- A blocked initial callback allowed a newer phase to run first. Callback construction/delivery is now serialized by a dedicated delivery lock while callbacks still execute outside `_condition`.
- Missing `Content-Length` reported `measuring` indefinitely. It now selects `full_download`; a new percent-less localized message avoids fabricating 0%. Real estimated `H:MM:SS` formatting also gained a direct test.

The adjacent 637-test provider/playback/window/resource suite passed with one existing skip after those changes. The complete totals below were refreshed again before integration.

## Live deployment and method

- Modified runtime bytes were copied only into the existing Store addon installation; original files and a manifest were retained in the approved temporary backup location.
- `scripts/kodi_live_harness.py` supplied EventServer actions, `PrintWindow` screenshots, Store-profile paths, and incremental `kodi.log` reads.
- No account settings, credentials, release metadata, or server behavior was changed.
- Temporary diagnostics were restricted to bounded phase/byte/time values and control state; they contained no source URL or token and were removed before the final clean deployment. Because addon INFO messages were filtered, bounded diagnostic entries temporarily used the error channel solely for diagnosis; those entries are not in the candidate source.
- A final byte-for-byte comparison covered all 13 changed runtime files: **0 installed/worktree mismatches and 0 `NOCTURNE_PREP_` diagnostic markers**.
- Screenshots and raw logs remain outside the repository. Filenames below refer to the temporary `free-adaptive-live` evidence directory, not shipped artifacts.

## Playback preparation observations

### Large AVI — live countdown and recalculation

On `Big.Buck.Bunny.avi` (425.99 MB), the on-screen preparation line remained visible and changed while the producer continued downloading:

- `40-avi-preparation.png`: estimated start **11:17**, 0%.
- `41-avi-preparation-later.png`: estimated start **14:35**, 0%.
- `42-avi-not-opened.png`: estimated start **13:45**, 4%.
- `43-avi-stopped.png`: estimated start **13:42**, 5%.

Cache samples grew from 786,432 bytes at the first capture to 22,282,240 bytes before cancellation. No player `OpenFile` occurred during this preparation window. The changing deadline is an estimate based on current throughput, not a promised start time.

### AVI — progressive start, continuing producer, real video/audio, Stop

For `Sample.avi` (10.13 MB), the clean runtime produced two independent progressive-playback runs and a third fullscreen verification run:

- `45-small-avi-preparation.png`: visible **0:02** estimate at 12%.
- Kodi opened local `playback.avi` after approximately **7.6 s**, before the complete source had downloaded.
- While playback was active, the owned local file grew in successive samples approximately **2,621,440 → 3,407,872 → 4,194,304 → 4,980,736 bytes**. The next independent run again measured **2,621,440 → 3,407,872 → 4,194,304 bytes** during playback.
- `kodi.log` identifies one native `VideoPlayer::OpenFile` per start, MPEG-4 part 2 video, MP3 audio, and deliberate close on Stop. The source name is intentionally limited here to the ordinary sample filename; no URL is recorded.
- `54-video-fullscreen-osd-printwindow.png` shows real decoded video and the native OSD at **00:06**, with MPEG-4 and MP3 indicators.
- `55-video-fullscreen-later-printwindow.png` shows a different later frame at **00:12**. These two images, not a merely closed progress label, establish visible playback progress.
- After deliberate Stop, the correct Store-profile `free_playback` cache contained **no files**. The restored result list retained focus on the original `Sample.avi` row and its scroll position.

Some early captures showed the retained app surface rather than the fullscreen renderer. Explicitly activating the ordinary Kodi fullscreen-video window and displaying its OSD produced the conclusive screenshots above. No claim of video progression is based on those inconclusive early images.

### MP4 and fallback behavior

`Sample.mp4` exercised the other media path. Live bounded diagnostics showed `measuring → estimated → full_download → ready`; complete-file readiness was selected when the available MP4 structural data did not permit safe progressive handoff. Kodi then opened H.264 video and AAC audio. A normal Stop released the lease and left zero buffer files after known older test artifacts had been removed.

### Back cancellation and mutation scope

Back was tested only after an active preparation was actually visible/producing data, avoiding earlier inconclusive attempts made before item activation:

- During a 57.46 MB MKV preparation, six temporary files were observed. Back produced no `OpenFile` and removed that MKV buffer; remaining files at that moment were two previously identified completed MP4 test leases, not remnants of the cancelled MKV.
- A later large-AVI preparation was similarly cancelled with Back: no `OpenFile`, and the correct Store-profile cache listing was empty afterwards.
- Only `webshare_action_play` is invalidated by this Back path. Other accepted mutations retain the existing completion behavior and were not used as cancellation test subjects.

## Final candidate after review corrections

The 13-file runtime was redeployed after the review fixes and the complete final candidate repeated the progressive AVI scenario:

- `57-final-default-preparation.png`: visible **0:03** estimate at 7%.
- Native player `OpenFile` occurred after approximately **7.1 s**; MPEG-4 video and MP3 audio opened once.
- The owned playback buffer grew from **2,883,584 to 4,194,304 bytes** while playback was active, well below the declared 10.13 MB source size.
- `58-final-default-playing.png` and `59-final-default-playing-later.png` show distinct decoded frames at **00:05** and **00:08**.
- Deliberate Stop left no files in the correct Store-profile playback cache.

The font manager log for this exact run identifies the active fontset as **Default**. The Store installation loads its Estuary resources from `WindowsApps`; `NocturneFontScope` deliberately retains `NetflixHome.xml` on that protected path. Therefore Default was the only live layout available without modifying the host environment. The paired fontset variant remains covered by XML/runtime contracts rather than a claimed live visual check.

## CTA and watchlist visual acceptance

- Active Default screenshots, including `56-final-default-idle-file.png` and `57-final-default-preparation.png`, show the compact `Přehrát` action with complete icon/text, a dark idle background and no white unfocused CTA.
- `61-default-cta-navigation-2.png` shows the adjacent focused state: only the primary CTA has the intentional white focus texture and dark text, while neighboring actions remain dark.
- `Můj seznam` retained separate sections: `Moje filmy` is visible in the upper section and `Moje seriály` in `36-watchlist-next-page.png`, each with its own items and `zobrazit vše` action. No collection reorganization was made.
- Both XML variants are covered by the paired geometry/resource contracts. As established by the final font-manager log and Store-path guard, **the protected Microsoft Store installation exposed only the Default layout for live visual acceptance**; the Nocturne fontset variant was not falsely activated by changing host files or appearance settings.

## Bounds and remaining limitations

- This is one Windows Store Kodi environment and one free-account network path, not a benchmark or a guarantee for all codecs, hosts, or network conditions.
- Progressive start was demonstrated for the practical AVI sample and H.264/AAC MP4 handoff was demonstrated after its required complete-file fallback. Safe early start was not claimed for every MP4 container; MKV now requires complete download because its progressive path was not demonstrated. MP4 without a complete `moov` is rejected by the automated terminal-validation contract rather than treated as a successful fallback.
- Extremely large/rebuffering streams, malformed servers, account expiry, and offline behavior rely on the automated failure suites; no destructive account or network fault was injected into the user's live profile. Sparse recent throughput, callback ordering and missing content length were reproduced deterministically in unit tests, not induced on the live account.
- Unit tests validate main-loop responsiveness structurally; live Back and changing screenshots additionally demonstrate that the GUI remained actionable during these preparations.
- Generated release verification output was used only as a check. No tag, GitHub release, merge, push, or publication was performed.
