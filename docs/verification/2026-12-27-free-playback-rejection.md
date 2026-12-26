# Verification — free playback rejects complete-download fallback

Date: started 2026-12-26, live acceptance completed 2026-12-27.
Scope: `4df4b7e..HEAD` on `free-adaptive-playback`; candidate version 2.4.2.
Environment: Windows, Microsoft Store Kodi 21.2, existing free Webshare profile.
Privacy: no access token, credential, definitive media URL or user file was collected into this report.
This report supersedes the complete-download behavior in the preserved [v2.4.1 report](2026-12-26-free-adaptive-playback.md); it does not rewrite that historical release evidence.

## Implemented behavior and automated acceptance

- A typed `FreePlaybackUnsupported` replaces every preparation fallback that would require all bytes. Invalid or absent bitrate fails before the HTTP request; missing `Content-Length` fails before owned filesystem creation.
- AVI needs a recognized prefix and a finite measured reserve strictly below the declared total. MP4 additionally needs a complete early top-level `moov`; MKV and MP4 requiring late/tail metadata are not handed off.
- The provider maps only this typed error to `unsupported_free_playback`, then the GUI lane shows localized `30490`: **„Tento soubor nelze s free účtem přehrát“**. Other playback failures retain their previous behavior. VIP/direct playback was not changed.
- The obsolete `full_download` formatter and Czech, Slovak and English preparation texts were removed. There is no fallback-derived percentage.
- Hosted CI failures from runs [52005228119](https://github.com/Hammanek/plugin.video.yawspreloaded/actions/runs/52005228119) and [52005227527](https://github.com/Hammanek/plugin.video.yawspreloaded/actions/runs/52005227527) were divided from product behavior: initial `total=None` is valid while measuring, and the deliberately blocked initial callback is released before waiting for newer progress. A valid callback stream may legitimately advance `measuring → ready` when the callback was blocked until actual readiness; the fixture does not require an artificial intermediate phase.
- Tests first failed for the missing typed exception, generic provider/GUI outcome, obsolete preparation text and release documentation, then passed after implementation. Full discovery after review fixes ran **1439 tests — OK (skipped=4)** in 108.016 s via a subprocess whose actual Python exit code was checked. The selected post-review suite passed **280 tests — OK (skipped=1)**. These are local Python 3.12 results, not yet hosted-matrix evidence.

## Deployment identity and initial discarded observation

- A separate approved temporary backup preserved the seven changed installed runtime/localization files. Normalized content comparison confirmed all seven initially matched released `4df4b7e`; only those files were replaced.
- An initial attempt emitted into an already-running Kodi process started at 21:15, before deployment at 23:50. It correctly exposed the old in-memory behavior and was discarded as candidate evidence. Kodi was then actually terminated and relaunched at 23:57 before any acceptance result below.
- A helper initially queried `addons/…/free_playback` rather than the real `userdata/addon_data/…/free_playback`. Its empty listings were also discarded, not represented as successful cache evidence. All byte counts below come from the corrected path and repeated targeted runs.
- Final installed/worktree comparisons covered the seven candidate files with `candidate_match=True` for each. No instrumentation, source URL or token logger was added to the production runtime.

## Live rejection evidence

The previously saved `sample` search was visually opened, avoiding ambiguous row names and preventing accidental activation of a huge unsupported file.

- **MP4:** `Sample.mp4` was focused before Select. `mp4-fresh-5s.png` shows the exact Czech notification without a generic error. The corrected cache probe observed only the initial zero-byte owned file followed by deletion, zero `VideoPlayer::OpenFile`, zero remaining files at ten seconds and no continued download.
- **MKV:** `sample_xxxtch1080xxx.mkv` (52.46 MB) was focused before Select. The same repeated probe observed the initial zero-byte owned file followed by deletion, zero `VideoPlayer::OpenFile`, zero remaining files at ten seconds and no download of its remaining content.
- Screenshots and sanitized JSON samples are outside the repository in the approved `free-no-fallback-live` temporary evidence directory. No claim of missing full data is based merely on cancelling a large transfer: the new producer rejected it, closed its response and removed the owned buffer while the native player never opened.

## Live progressive control evidence

`Sample.avi` (10.13 MB) was explicitly focused before Select. After fixing the probe path and repeating the run:

- Before native playback, the owned file advanced **0 → 262,144 → 524,288 → … → 2,097,152 bytes**.
- The first new `VideoPlayer::OpenFile` was observed at **2,097,152 bytes**, before the complete 10.13 MB source.
- During actual playback, the same file grew **2,359,296 → 2,883,584 → 3,145,728 → 3,670,016 → 3,932,160 → 4,194,304 → 4,456,448 → 4,718,592 bytes**. It reached **6,815,744 bytes** before the deliberate Stop.
- `avi-fullscreen-osd.png` and `avi-fullscreen-later.png` show distinct real decoded frames and native OSD at **00:07** and **00:11**. This is visual/native-player evidence, not only a hidden progress label or log message.
- `avi-stopped.png` shows the original `Sample.avi` row and visible viewport restored. After Stop plus three seconds, the correct cache contained no files.

## Independent review and final deployment

A fresh read-only reviewer found three important edge cases. Each received a RED→GREEN regression: a later slowdown no longer rejects a producer after valid readiness, MKV fails with zero response-factory calls and zero owned filesystem creation, and an unknown total displays a separate percent-less `30489` measuring message rather than fabricated `0%`. A late malformed `Content-Length` intentionally stays a generic transport-metadata error, not a claim that the media itself is unsupported.

An additional stress reproduction found that the adaptive fixture could observe the next chunk before its main-thread estimate assertion. The fixture now gates that chunk deterministically. The two formerly hosted-failing progress fixtures then completed **100 repetitions × 2 = 200 tests OK** in 29.687 s. This is local synchronization evidence, not a claim that GitHub-hosted matrix jobs have already run.

After these fixes, a second separate pre-review backup was retained, only the new runtime/localization bytes were deployed and Kodi was freshly restarted to its home screen. All seven changed runtime files again compared `candidate_match=True`.

- The final supported AVI run opened native playback at **1,835,008 bytes**, below the declared source size; buffer grew through 2,621,440 → 5,242,880 bytes to **7,340,032 bytes before Stop**. The fullscreen OSD screenshots again showed real decoded video progressing; Stop restored `Sample.avi` and left zero owned cache files.
- The final MKV run now avoided even creating the initial zero-byte media file: all ten one-second samples contained no files, zero `VideoPlayer::OpenFile` was logged and no remaining bytes appeared. That directly verifies rejection before the response factory rather than merely limiting a subsequent chunk.
- Continuous slowdown after an already accepted handoff was reproduced deterministically by the new unit fixture, not by throttling the user's live account.

## Bounds and publication status

- These are bounded Windows Store Kodi 21.2 results, not coverage of every codec, server, account or device. Unknown-size/invalid-bitrate and sparse-deficit behavior is proven by real unit-test responses; no such faults were injected into the user's live account.
- The unrelated Python warning `Control 55 in window 10025` was an incidental Kodi UI log line, not an addon traceback. The acceptance evidence relies on the explicit filename, notification, OpenFile, file-size and real-video checks above.
- Report and release material become publication evidence only after independent review, final whole-suite/verifier runs and an explicit main/push/release decision. The published `v2.4.1` tag and ZIP have not been modified.
