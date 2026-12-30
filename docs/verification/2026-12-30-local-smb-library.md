# Local SMB Library and Card Visual Verification — 2026-12-30

## Scope

Branch `feature/local-smb-library`, isolated OpenCode worktree. No release archive, tag or GitHub release was created. The acceptance source is `\\MINIPC\Elements\Filmy`; credentials were never copied into the repository, scripts, evidence or log excerpts. This source worked without a configured SMB username/password.

## Automated evidence

- Final full regression: `python -B -m unittest discover -s tests`
- Final result: **1520 tests, OK; 4 existing skips** (146.478 s). An intermediate run caught one provider-delegation regression from forwarding `cancel=None`; the no-cancel call shape was restored. A later run concurrent with live Kodi checks hit the existing five-second waiter-registration timeout in `test_close_during_blocked_terminal_read_maps_detach_race_to_abort`; the isolated test passed in 0.142 s, and the final full suite without concurrent live checks passed cleanly.
- `git diff --check` was clean before the implementation commits.
- Playback geometry: **25/25** focused tests passed after RED showed layout x=34, runtime x=46 and the required shared x=38.
- Monogram fallback: **226/226** focused tests passed after RED showed the missing helper/controls and a transparent `(0, 0, 0, 0)` pixel.
- Earlier focused local regression run after the nested-detail fix: **18/18** passed.
- Localization, resources, action layout, fontsets, local catalog and local window checks after renaming the rails to `Filmy / Seriály`: **57/57** passed.
- User-requested text-only Play and the five Important review fixes: **42/42** focused media, catalog, bootstrap, provider and delayed-window tests passed after their RED checks.

### Review follow-up coverage

- Play CTA `1005` has centered `Přehrát` with no `textoffsetx`; play-glyph control `1013` is hidden in both XML layouts and by runtime presentation. Live default-layout evidence: `70-local-centered-play-no-icon.png`.
- Unicode title normalization preserves non-Latin letters (including Korean syllables), so distinct non-Latin shows remain separate and can exact-match TMDB.
- Aliases resolving to one TMDB show ID merge their local files rather than dropping the first group's episodes.
- An incomplete scan with no available cards returns the retryable `error`/`Some folders could not be read` state, not an inert empty library.
- A failed cache save does not reject a file validated by the current same-root committed scan; foreign roots and unscanned/traversal paths remain rejected. Playback authorization uses an immutable `_playback_files` snapshot assigned only after a successful non-cancelled scan, so a cancelled rescan cannot authorize partially scanned paths.
- Local reads share a reentrant mutation lock. Worker cancellation reaches `scan_vfs` together with Kodi's abort monitor and is checked before catalog/cache commits or detail-cache writes. The out-of-order two-scan regression retains the newer catalog.

### Regression coverage added during live verification

- A single local result rail removes the obsolete second loading rail (`_finish_read_group(..., replace_all=True)`).
- Local detail → another local detail preserves the local origin, only `Přehrát`, and direct local playback; no Webshare CTAs or search fallback.
- Historical geometry check: `_position_grid_hero()` uses `action_layout.PLAY_ICON_X` rather than the former hardcoded x=46. The later user-requested text-only design hides this glyph entirely.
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
- After an intermediate review-fix synchronization and restart, populated local cards and the text-only Play action rendered without an addon traceback, but both rails also displayed a TMDB loading-error annotation (screenshot 70). A sanitized live probe then forced fresh metadata reads without reading or writing the real local cache: **7 movie cards and 1 show, both `content`, no rail error and no recorded TMDB failure**. After the final synchronization/restart, screenshot `74-local-no-metadata-error.png` shows `Filmy` and `Seriály` without the loading-error annotation. The earlier HTTP failure was not captured, so its exact transient cause remains unknown; the annotation was not hidden in code.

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

- `NetflixHome.xml`: **PASS** in live Kodi. The actual `Křik 7` card is opaque with centered `K7`, the card title remains readable, artwork-bearing cards are unchanged, and the primary action contains only centered `Přehrát` without a glyph.
- `NetflixFontsetHome.xml`: **automated PASS; live NOT VERIFIED**. On this Microsoft Store installation `NocturneFontScope` cannot register fonts through a `WindowsApps/.../Font.xml` path and intentionally retains the original layout. Forcing the XML without the required available font scope produced invalid diagnostic text; that screenshot is excluded from evidence. No protected Store font file was modified.

## Remaining verification limits

This report does not claim successful natural-EOS restore, live alternate-fontset rendering, authenticated negative cases, or a diagnosis of every intermittent post-playback reopen error. Unicode/alias/cache/concurrency fixes are automated regression evidence, not live simulations of those failures. Three non-blocking review observations remain outside this pass: settings-return refresh for configuration/content states, malformed leaf cache entries, and deletion of an entire previously cached directory. It does claim only the real source scans, hierarchy, direct starts/Stop restores, label/action updates and opaque monogram behavior explicitly observed above.
