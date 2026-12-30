# Local SMB Library and Card Visual Verification — 2026-12-30

## Scope

Branch `feature/local-smb-library`, isolated OpenCode worktree. No release archive, tag or GitHub release was created. The acceptance source is `\\MINIPC\Elements\Filmy`; credentials were never copied into the repository, scripts, evidence or log excerpts. This source worked without a configured SMB username/password.

## Automated evidence

- Final full regression: `python -B -m unittest discover -s tests`
- Result: **1511 tests, OK; 4 existing skips**.
- `git diff --check` was clean before the implementation commits.
- Playback geometry: **25/25** focused tests passed after RED showed layout x=34, runtime x=46 and the required shared x=38.
- Monogram fallback: **226/226** focused tests passed after RED showed the missing helper/controls and a transparent `(0, 0, 0, 0)` pixel.
- Earlier focused local regression run after the nested-detail fix: **18/18** passed.
- Localization, resources, action layout, fontsets, local catalog and local window checks after renaming the rails to `Filmy / Seriály`: **57/57** passed.

### Regression coverage added during live verification

- A single local result rail removes the obsolete second loading rail (`_finish_read_group(..., replace_all=True)`).
- Local detail → another local detail preserves the local origin, only `Přehrát`, and direct local playback; no Webshare CTAs or search fallback.
- `_position_grid_hero()` now uses `action_layout.PLAY_ICON_X` rather than the hardcoded x=46 that removed the icon/text gap.
- `poster-empty.png` is opaque `#17171A`; missing-art cards display title-derived monograms. `Křik 7 → K7`, `Yellowjackets → YE`, episode `3/5 → S03E05`. Artwork-bearing and empty slots hide/clear the label.
- Both XML layouts have exactly one centered `font30_title` / `FF45454C` monogram control for each ID 5900–5935; existing card title, activation and artwork controls are unchanged.

## Live SMB source and catalog

The path was entered through Kodi settings and saved with its OK action. Boolean checks confirmed that the configured path exactly matched the expected source and SMB username/password were blank; no setting values were printed.

Read-only probes reported:

- `xbmcvfs.listdir(root)`: 1 directory and 5 files.
- Full production `scan_vfs`: **11 video files, 2 complete directories, `incomplete=False`**.
- Independent production `LocalLibraryService`: movies and one show loaded successfully with content cards.
- Native mixed library later showed **6 movie cards and Yellowjackets**; the full show → season → episode flow exposed **Sezóna 3 with 6 local episodes**.
- TMDB supplied artwork and metadata where matched. Missing artwork does not imply failed recognition; the fallback is visual only.

Selected evidence in `C:\Users\jkrat\AppData\Local\Temp\opencode\local-smb-live`:

- `28-local-scan-anonymous.png`: mixed SMB catalog.
- `29-local-show-detail.png`: local show detail with only `Zobrazit sezóny`.
- `30-local-seasons.png`: one actual local season.
- `31-local-episodes.png`: six local episodes with TMDB titles/metadata.
- `64-local-monogram-first-layout.png` and `65-local-monogram-NetflixHome.xml.png`: final `Filmy / Seriály` labels, unified Play action and opaque `K7` monogram.

## Direct playback and presentation restore

### Episode — PASS for start and Stop

Yellowjackets S03E05 started via a direct `smb://MINIPC/...` URL. Kodi created audio/video processing streams. `Stop` closed the player and restored the same episode detail, rails and focused `Přehrát` control. No Webshare search was used.

Evidence: `32-local-episode-detail.png`, `34-local-episode-stopped.png` plus sanitized Kodi player observations. `PrintWindow` did not show the DirectX video surface, so playback is asserted from the player/stream evidence rather than that stale UI frame.

### Movie — PASS for start and Stop

After the nested-detail regression was fixed and synchronized, Komáří pohár exposed only `Přehrát`. RPC observed `MOVIE_ACTIVE=True`, `MOVIE_STILL_ACTIVE=True` and then `MOVIE_STOPPED=True`. `Player.Stop` restored the same movie detail and focused Play action.

Evidence: `56-local-nested-detail-fixed.png` and `58-local-movie-stopped-fixed.png`. A concurrent UniGetUI window obscured the attempted `ImageGrab` video screenshot; it is not used as visual playback evidence.

### Natural video end — NOT VERIFIED

The automated natural-EOS attempt did not reach a valid new playback start, so `Player.Seek` near EOS and presentation restore after natural end were not completed. No natural-end success is claimed.

### Playback limitations and failures

- Insidious could not be opened by FFmpeg in this environment: native `could not open file` and `Error creating demuxer`. Kodi displayed its own playback-failed dialog. This failure is specific to that attempted source file; it is not presented as a failure of every SMB movie.
- During one post-playback invocation, reopening the local library entered a retryable error state while direct read-only probes subsequently succeeded. A fresh Kodi restart restored the catalog. The exact invocation-specific cause was not established, so this remains a lifecycle/transient risk rather than a claimed fix.
- Successful local checks had no uncaught addon traceback. Several harness-issued focus attempts produced Kodi `Control ... can't focus` messages. Temporary diagnostic probes also had harness-only errors and are not product evidence.

## Credentials and negative SMB states

- Missing-path configuration and retryable error UI were observed; the stale second `Načítám…` rail was fixed and retested automatically.
- Anonymous SMB root reading and direct playback worked.
- **NOT VERIFIED:** wrong/empty credential authentication failures, nested unreadable directories, and incomplete-scan behavior on a real server. These require a source/account setup that was not available; unit tests are not treated as native proof.
- Evidence and cache/snapshot inspection never printed a username, password or authenticated URL. Kodi's technical SMB lines were read only through sanitized observations.

## Both Nocturne layouts

- `NetflixHome.xml`: **PASS** in live Kodi. The actual `Křik 7` card is opaque with centered `K7`, the card title remains readable, artwork-bearing cards are unchanged, and Play uses the shared icon/text geometry.
- `NetflixFontsetHome.xml`: **automated PASS; live NOT VERIFIED**. On this Microsoft Store installation `NocturneFontScope` cannot register fonts through a `WindowsApps/.../Font.xml` path and intentionally retains the original layout. Forcing the XML without the required available font scope produced invalid diagnostic text; that screenshot is excluded from evidence. No protected Store font file was modified.

## Remaining verification limits

This report does not claim successful natural-EOS restore, live alternate-fontset rendering, authenticated negative cases, or a diagnosis of every intermittent post-playback reopen error. It does claim only the real source scans, hierarchy, direct starts/Stop restores, label/action updates and opaque monogram behavior explicitly observed above.
