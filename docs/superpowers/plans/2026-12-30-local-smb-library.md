# Local SMB Movie and TV Library Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a Nocturne Local library that scans mixed movie/TV video files over authenticated SMB, enriches them from TMDB, and plays the original files directly.

**Architecture:** Three focused modules separate pure filename parsing, Kodi VFS scanning, and TMDB/cache/presentation. `NetflixProviders` delegates local operations to the new service; Nocturne adds local screens and uses its existing background result, detail, playback, and snapshot mechanisms.

**Tech Stack:** Python 3, Kodi 21 `xbmcvfs`/`xbmcgui`, existing `requests`-based `TMDBClient`, `AtomicJsonCache`, immutable `Card`/`Rail`, `unittest`.

**Spec:** `docs/superpowers/specs/2026-12-30-local-smb-library-design.md`

## Global Constraints

- Support one `smb://` or UNC root, including `\\MINIPC\Elements\Filmy`; currently configured there are both movies and TV shows.
- Use `xbmcvfs` and existing TMDB infrastructure; add no SMB/database dependency, scheduler, Kodi-library integration, NFO reader, or Webshare fallback.
- Settings are exactly `local_path`, `local_username`, and `local_password`; password uses `option="hidden"`. Credentials are entered by the user in Kodi settings, never committed, logged, placed in tests, or requested in chat.
- Cache and UI identities contain only non-authenticated source identity and relative paths; reject foreign-root and traversal playback identities.
- Movies and episodes remain one card per video file; group TV files into shows/seasons. Do not invent local absent episodes from TMDB.
- Preserve existing top-navigation IDs 2001–2008; add only 2009. Preserve public existing `NetflixProviders` defaults for existing tests/callers.
- New UI runs only in Nocturne. Preserve current background cancellation/generation fences and stop/end presentation restore.
- Use new localization IDs 30491–30502 in CS, SK, and EN. Do not bump the addon version, tag, publish a release, or alter the untracked release ZIPs.
- Run commands from the repository root with `python -B -m unittest ...`; tests use fakes, not the real SMB share or real credentials.

## Review Focus

1. **A title containing a year or number (`1923`, `2001`, episode token-like text):** parse the real movie/show title and one unambiguous season/episode, never strip meaningful title text — Task 1 `test_title_numbers_and_ambiguous_episode_tokens`.
2. **A root `listdir()` returns two empty lists during an auth/network failure:** never render a false empty library; raise a retryable source error — Task 2 `test_ambiguous_empty_root_is_error`.
3. **One nested directory is unreadable after prior successful scans:** show readable content as incomplete and retain cache entries for that whole unreadable branch — Tasks 2 and 3 `test_partial_scan_preserves_unread_branch_cache`.
4. **A forged/stale file ID names another root or `../`:** refuse it before constructing a playback path; only the active configured root and scanned relative identity are valid — Task 4 `test_foreign_and_traversal_file_ids_are_rejected`.
5. **A scan/season response arrives after navigation or a setting change:** apply no cards, no playback, and no new screen state; use the existing generation fence — Task 5 `test_stale_local_read_is_ignored`.

---

### Task 1: Pure Movie and Episode Filename Parsing

**Files:**
- Create: `yawsp_app/local_media.py`
- Test: `tests/test_local_media.py`

**Interfaces:**
- Consumes: only relative SMB paths using `/` and standard-library parsing helpers.
- Produces: frozen `ParsedMedia(media: str, title: str, year: int = 0, season: int = -1, episode: int = -1)` where `media` is `movie` or `episode`; `parse_media_path(relative_path: str, current_year: int) -> ParsedMedia`; `normalize_media_title(value: str) -> str` for TMDB exact matching and unmatched-show grouping.

- [ ] **Step 1: Write failing movie parsing tests**

Create `LocalMediaParsingTests.test_movie_names_and_parent_fallback` with cases equivalent to:

```python
self.assertEqual(ParsedMedia("movie", "Oppenheimer", 2023),
    parse_media_path("Filmy/Oppenheimer.2023.1080p.BluRay.x264.mkv", 2026))
self.assertEqual(ParsedMedia("movie", "Dune Part Two", 2024),
    parse_media_path("Dune Part Two (2024)/movie.mkv", 2026))
self.assertEqual(ParsedMedia("movie", "Příliš žluťoučký", 0),
    parse_media_path("Příliš žluťoučký.avi", 2026))
```

- [ ] **Step 2: Write failing episode, fallback, and title-number tests**

`test_episode_patterns_and_grouping_values` must assert `S01E02` → `(1, 2)`, `1x02` → `(1, 2)`, `S00E01` → `(0, 1)`, the show title from `Dark/1x02 - Lies.mkv` and `Shogun/Season 01/Shogun.S01E02.1080p.mkv`.

`test_title_numbers_and_ambiguous_episode_tokens` must assert the show title `1923` survives in `1923.S01E02.mkv`, a movie title containing a year is preserved, and a multi-episode filename deterministically uses the first valid episode token. A missing episode token remains a movie candidate.

- [ ] **Step 3: Run parser tests and confirm RED**

Run: `python -B -m unittest tests.test_local_media -v`
Expected: FAIL because `yawsp_app.local_media` and `ParsedMedia` do not exist.

- [ ] **Step 4: Implement the parser and confirm GREEN**

Implement deterministic extension cleanup, release-token trimming, year extraction in `[1900, current_year + 1]`, nearest useful parent fallback, episode token recognition, and case/punctuation/diacritic-insensitive `normalize_media_title`. Never raise on blank/generic relative paths.

Run: `python -B -m unittest tests.test_local_media -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit the parser**

```bash
git add yawsp_app/local_media.py tests/test_local_media.py
git commit -m "add local movie and episode filename parsing"
```

### Task 2: SMB Source Identity and Recursive VFS Scanner

**Files:**
- Create: `yawsp_app/local_scanner.py`
- Test: `tests/test_local_scanner.py`
- Consume: `yawsp_app/local_media.py`

**Interfaces:**
- Produces: `LocalSourceError`; frozen `LocalSource(root, username="", password="")` with secret-excluding `repr`, `source_id: str`, `authenticated_root: str`, `file_id(relative_path: str) -> str`, and `relative_path(file_id: str) -> str` validation.
- Produces: `configure_local_source(path, username, password) -> Optional[LocalSource]`, frozen `LocalFile(relative_path, parsed)`, frozen `ScanResult(files: tuple, complete_directories: tuple, incomplete: bool)`, and `scan_vfs(vfs, source, current_year, abort=None) -> ScanResult`. `complete_directories` is the relative-path manifest used to reconcile deletions only in fully readable branches.

- [ ] **Step 1: Write failing source normalization and credential tests**

`test_unc_normalization_and_secret_safe_identity` asserts `\\MINIPC\Elements\Filmy` normalizes to `smb://MINIPC/Elements/Filmy`, empty input returns `None`, local paths are rejected, and `repr(source)` excludes both username and password.

`test_userinfo_and_file_id_round_trip` asserts `@ : / mezera ě` are URL-encoded exactly once, relative Unicode IDs round-trip, and source IDs do not contain the username, password, or full root text.

- [ ] **Step 2: Write failing recursive scan and failure-state tests**

Use a fake VFS tree. Assertions must cover:
- `test_recursive_scan_filters_videos_and_sorts`: mixed movie/episode files, uppercase extension, ignored JPG/NFO, stable relative paths.
- `test_ambiguous_empty_root_is_error`: empty `listdir` plus failed/absent VFS probes raises `LocalSourceError`, rather than returning an empty library.
- `test_nested_failure_returns_partial_scan`: accessible files remain and `incomplete is True`; an unreadable branch is not reported empty or included in `complete_directories`, while the fully readable root/sibling branches are included.
- `test_abort_and_visited_directory_cycle`: abort stops scanning and a duplicate normalized directory is scanned once.

- [ ] **Step 3: Run scanner tests and confirm RED/GREEN**

Run: `python -B -m unittest tests.test_local_scanner -v`
Expected first: FAIL on missing `local_scanner`. Implement only the specified SMB/UNC normalization, userinfo quoting, ID validation, `listdir` recursion, `exists`/`stat` probing, video filtering, cycle guard, and abort checks. Rerun the command; expected: all tests PASS.

- [ ] **Step 4: Run parser and scanner regressions together**

Run: `python -B -m unittest tests.test_local_media tests.test_local_scanner -v`
Expected: all tests PASS.

- [ ] **Step 5: Commit the scanner**

```bash
git add yawsp_app/local_scanner.py tests/test_local_scanner.py
git commit -m "add authenticated Kodi VFS library scanner"
```

### Task 3: TMDB Resolution, Cache, and Local Catalog Cards

**Files:**
- Create: `yawsp_app/local_library.py`
- Test: `tests/test_local_library.py`
- Consume: `local_scanner.LocalSource`, `LocalFile`, `ScanResult`; `local_media.ParsedMedia`; existing `Card`, `Rail`, `AtomicJsonCache`, public TMDB client, genre repository, and Czech sort helper.

**Interfaces:**
- Produces: `LocalLibraryService(runtime, tmdb_client, cache, source_loader, language, source_scanner, genre_repository=None)` with `open_library() -> tuple[Rail, ...]`, `open_seasons(show_id: str) -> Rail`, and `open_episodes(show_id: str, season: int) -> Rail`.
- `source_loader()` returns current `Optional[LocalSource]`; `source_scanner(source, current_year) -> ScanResult` is injected for unit tests. Any new scan invalidates catalog state if root, credentials, or language changed, without persisting credentials.
- Local card `media_id` is a stable opaque file/show/season ID, never TMDB ID. Movie/episode `Card.action` is `source.file_id(relative_path)`; show `Card.action` is its opaque show ID and season `Card.action` is the show ID with `Card.season` set. Rails use keys `local_movies`, `local_shows`, `local_seasons`, and `local_episodes`.

- [ ] **Step 1: Write failing exact-match and no-API-key tests**

`test_movie_and_show_search_use_exact_normalized_candidates` records `/3/search/movie` and `/3/search/tv`, supplies matching and similarly titled results, and asserts only exact normalized titles with year preference are used. Repeated episodes of one show trigger one show search.

`test_without_api_key_all_content_remains_browsable` expects movie and grouped show/season/episode cards, generic titles/art, and no TMDB calls.

- [ ] **Step 2: Write failing hierarchy and lazy-detail tests**

`test_mixed_catalog_groups_local_hierarchy` asserts one movie card per file, one card per show, numeric season/episode order including season 0, duplicate episode files retained, and unique `media_id` values.

`test_season_detail_never_adds_remote_only_episode` asserts lazy `/3/tv/{id}` and `/3/tv/{id}/season/{n}` calls; the number of local episodes is unchanged when TMDB returns extra episodes. Missing detail falls back to `SxxExx`, and all local cards hide credentials and TMDB IDs in `media_id`.

- [ ] **Step 3: Write failing cache, temporary-error, and partial-scan tests**

`test_cache_reuse_and_language_invalidation` asserts a second same-language reader performs no duplicate searches, while changed language performs new lookups.

`test_tmdb_failure_is_not_negative_cache` distinguishes a confirmed no-match from `TMDBError`; no-match may be reused, transport failure must be retried. `test_partial_scan_preserves_unread_branch_cache` uses a `ScanResult(incomplete=True)` and a scan-scoped readable-branch manifest to assert prior entries beneath the unreadable branch remain. `test_invalid_cache_falls_back_without_blocking_cards` covers malformed/old cache data.

- [ ] **Step 4: Run catalog tests RED, implement, then GREEN**

Run: `python -B -m unittest tests.test_local_library -v`
Expected first: FAIL because `LocalLibraryService` does not exist.

Implement versioned atomic cache reconciliation, source/language-scoped resolution, movie/show card mapping, show grouping, lazy season details, generic fallback cards, and configuration/empty/error rails using localization IDs allocated in Task 5. An incomplete scan keeps `incomplete=True` visible through rail error text while returning accessible cards.

Rerun the same command; expected: all tests PASS.

- [ ] **Step 5: Run all local-module regressions and commit**

Run: `python -B -m unittest tests.test_local_media tests.test_local_scanner tests.test_local_library -v`
Expected: all tests PASS.

```bash
git add yawsp_app/local_library.py tests/test_local_library.py
git commit -m "add cached TMDB local library catalog"
```

### Task 4: Direct Playback and Nocturne Composition

**Files:**
- Modify: `yawsp_app/local_library.py`
- Modify: `yawsp_app/netflix_bootstrap.py`
- Modify: `yawsp_app/netflix_providers.py`
- Test: `tests/test_local_library.py`
- Test: `tests/test_netflix_providers.py`
- Create: `tests/test_netflix_bootstrap.py`

**Interfaces:**
- Extends: `LocalLibraryService.playback(file_id: str) -> PlaybackResult`.
- Produces optional constructor keyword `NetflixProviders(..., local_library=None)` and delegates `open_local_library()`, `open_local_seasons(show_id)`, `open_local_episodes(show_id, season)`, `local_playback(file_id)` with the same values as the service methods above.
- Nocturne composition passes `AtomicJsonCache(<profile>/local_library.json)`, `public_tmdb_client(tmdb_client)`, a current-settings source loader, language, genres, abort-aware scanner, and runtime.

- [ ] **Step 1: Write failing direct-playback and trust-boundary tests**

`test_playback_uses_current_credentials_and_original_relative_path` asserts a successful `PlaybackResult`, `ListItem.getPath()` with newly configured encoded userinfo and only the validated relative path, and no Webshare/free-buffer dependency.

`test_foreign_and_traversal_file_ids_are_rejected` asserts foreign root hashes, absolute paths, `..`, NUL, malformed IDs, and a well-formed but never-scanned same-root ID return an unsuccessful result and localized safe error without logging credentials. `test_invalid_file_after_source_change_is_rejected` covers replay from stale state. A valid ID must belong to the current catalog or its persisted same-source scan record.

- [ ] **Step 2: Write failing provider/composition tests**

In `test_netflix_providers.py`, a fake service proves all four delegates preserve arguments/results and existing providers work with the default `local_library=None`.

In `test_netflix_bootstrap.py`, fake Kodi/VFS and collaborators prove the service receives the dedicated `local_library.json` cache and current source/language callbacks and is closed by the existing environment closure without a second HTTP session or SMB client.

- [ ] **Step 3: Run new tests RED, implement, then GREEN**

Run: `python -B -m unittest tests.test_local_library tests.test_netflix_providers tests.test_netflix_bootstrap -v`
Expected first: FAIL on missing playback/delegates/composition argument. Implement the exact interfaces above, including runtime playback list items and immediate unsuccessful results for invalid identity. Rerun; expected: all tests PASS.

- [ ] **Step 4: Commit composition**

```bash
git add yawsp_app/local_library.py yawsp_app/netflix_bootstrap.py yawsp_app/netflix_providers.py tests/test_local_library.py tests/test_netflix_providers.py tests/test_netflix_bootstrap.py
git commit -m "wire direct local SMB playback into Nocturne"
```

### Task 5: Nocturne Navigation, Settings, Localization, and Restore

**Files:**
- Modify: `resources/settings.xml`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `yawsp_app/nocturne_remote_router.py`
- Modify: `yawsp_app/nocturne_action_layout.py`
- Test: `tests/test_resources.py`
- Test: `tests/test_netflix_window.py`
- Test: `tests/test_nocturne_fontset_home.py`
- Test: `tests/test_nocturne_remote_router.py`
- Modify shared-control fixtures as needed: `tests/test_nocturne_webshare.py`, `tests/test_netflix_webshare.py`, `tests/test_netflix_home.py`.
- Extend existing shared Kodi control fixtures wherever 2001–2008 are enumerated.

**Interfaces:**
- Consumes all four provider delegates from Task 4 and existing `PlaybackResult`/snapshot lifecycle.
- Produces new top control `2009`, screens/read intent kinds `local_library`, `local_seasons`, `local_episodes`, and active-navigation mapping for all three. Direct local playback may construct the `PlaybackResult` synchronously; scans and TMDB detail reads must use the existing background coordinator.
- Allocates: 30491 `Local library`; 30492 `Network path (SMB)`; 30493 `Username`; 30494 `Password`; 30495 `Local movies`; 30496 `Local TV shows`; 30497 `Set up the local library in settings`; 30498 `No local videos found`; 30499 `Local library unavailable`; 30500 `Some folders could not be read`; 30501 `Unrecognized`; 30502 `Local file cannot be played`.

- [ ] **Step 1: Write failing resource and navigation tests**

Extend `test_resources.py` with a `LOCAL_LIBRARY_STRINGS` catalog for IDs 30491–30502, verify hidden password setting and all three path/username/password IDs, and require exactly one control 2009 in each XML without renumbering 2001–2008.

Extend remote/navigation tests to assert `navigation_for_screen("local_library", ...) == 2009` and equivalent mappings for local seasons/episodes and detail origins.

- [ ] **Step 2: Write failing local UI-flow tests**

In `test_netflix_window.py` add:
- `test_local_navigation_loads_movies_and_shows_without_tmdb_account`: clicking 2009 starts `local_library`, renders both rails for mixed content, and needs no personal TMDB token.
- `test_local_movie_and_episode_play_directly_and_hide_webshare_actions`: detail CTA is Play, original-title search/download/watchlist/trailer are hidden, and playback receives only the opaque file ID.
- `test_local_show_season_episode_and_back_flow`: show → seasons → episodes → detail → Back preserves existing history and focus, with no watchlist season provider call.
- `test_local_states_and_retry`: missing path configuration, empty source, root error, and incomplete scan with readable cards are distinguishable and retryable.
- `test_stale_local_read_is_ignored`: late library/season data after navigation, changed source, or settings generation does not alter the screen.
- `test_local_playback_stop_restores_snapshot_without_secrets`: stop/end restores screen/detail/filtered focus and scroll; captured snapshot contains neither username nor password/authenticated root.

Update common control fakes to include 2009 rather than weakening old assertions.

- [ ] **Step 3: Run focused UI/resources tests RED**

Run: `python -B -m unittest tests.test_resources tests.test_nocturne_remote_router tests.test_netflix_window tests.test_nocturne_fontset_home -v`
Expected: FAIL specifically on missing local IDs, resources, mappings, and behavior.

- [ ] **Step 4: Implement settings, skins, localization, and Nocturne flow**

Add the separate settings category and fields, the 2009 button in both skins, CS/SK translations plus EN msgids, and collision-safe calibrated navigation. Use current card/detail controls, background read generations, retry routing, controller history, and owned playback rather than creating another UI or service. A local season card uses its opaque show ID and season number; local episode cards use their file IDs.

Rerun the Step 3 command; expected: all tests PASS.

- [ ] **Step 5: Run the complete automated regression suite**

Run: `python -B -m unittest discover -s tests`
Expected: success summary with all discovered tests passing, no skipped/incomplete checks reported as passes. If unrelated environment-dependent tests cannot run, record their exact command and output rather than claiming a full pass.

- [ ] **Step 6: Commit the complete UI feature**

```bash
git add resources/settings.xml resources/skins/default/720p/NetflixHome.xml resources/skins/default/720p/NetflixFontsetHome.xml resources/language/resource.language.cs_cz/strings.po resources/language/resource.language.sk_sk/strings.po resources/language/resource.language.en_gb/strings.po yawsp_app/netflix_window.py yawsp_app/nocturne_remote_router.py yawsp_app/nocturne_action_layout.py tests/test_resources.py tests/test_nocturne_remote_router.py tests/test_netflix_window.py tests/test_nocturne_fontset_home.py tests/test_nocturne_webshare.py tests/test_netflix_webshare.py tests/test_netflix_home.py
git commit -m "add local SMB library to Nocturne"
```

### Task 6: Full Verification and Live Mixed SMB Acceptance

**Files:**
- Modify: `docs/verification/live-kodi-testing.md`
- Create: `docs/verification/2026-12-30-local-smb-library.md`
- Modify only if verification exposes a regression: files owning that failed behavior and their tests.

**Interfaces:**
- Consumes: the completed feature, existing `scripts/kodi_live_harness.py`, and user-configured Kodi settings for `\\MINIPC\Elements\Filmy`.
- Produces: an evidence report separating automated, native visual, SMB auth, and playback results; secrets never appear in evidence.

- [ ] **Step 1: Recheck clean inputs and full automated verification**

Run: `git status --short`, `python -B -m unittest discover -s tests`, and `python -B scripts/verify_release.py` only when a release archive is explicitly requested; otherwise skip archive generation and state why.
Expected: tests pass; no existing untracked ZIP or user file is deleted/overwritten; no addon version/tag/release is changed.

- [ ] **Step 2: Extend live test documentation without credentials**

Document Local library navigation, mixed movies/show hierarchy, hidden password settings, root error, incomplete scan, direct playback and stop/end restore. The only literal network path is `\\MINIPC\Elements\Filmy`; do not copy live settings files, `kodi.log` credential URLs, or passwords into the report.

- [ ] **Step 3: Run authorized live Kodi acceptance**

Sync changed runtime files using the existing live-Kodi guide, without resetting the live Kodi profile. Have the user enter SMB username/password in the new settings category if not already configured. Using the harness and PrintWindow evidence under `%LOCALAPPDATA%\Temp\opencode`, verify:
1. navigation control 2009 fits both available fontset layouts and all existing top items remain reachable;
2. `\\MINIPC\Elements\Filmy` scans mixed content, shows movies and detected series, and exposes show → season → episode;
3. matched cards show TMDB metadata and unmatched content remains browsable;
4. wrong/empty credentials produce a retryable safe state rather than a false empty library or secret log line;
5. one movie and one episode start from SMB, stop/end returns to the exact prior presentation, and Kodi/Webshare log lines contain no addon-generated credential leaks;
6. existing movie/Webshare/season navigation still works and there is no uncaught addon traceback.

If credentials or Kodi are unavailable, mark each unexecuted native check NOT VERIFIED with the actual blocker; do not substitute mock results.

- [ ] **Step 4: Reproduce and test-first-fix any discovered defect**

For each implementation regression, add the smallest failing test to its owning suite, run it RED, fix the root cause once, then rerun the focused test and full suite. Repeat only the affected native acceptance checks and preserve the results in the report.

- [ ] **Step 5: Write the verification report and commit evidence**

Record commands, real outcomes, screenshots by external temporary path (not tracked binaries), remaining risks, and explicit NOT VERIFIED items. Do not claim success for a live step without its observed result.

```bash
git add docs/verification/live-kodi-testing.md docs/verification/2026-12-30-local-smb-library.md
git commit -m "verify local SMB library in Kodi"
```

## Self-Review Result

- Spec coverage: parser, scanner, matching, hierarchy, lazy detail, cache, security, UI states, direct playback, restore, resources, cancellation, and live acceptance all map to Tasks 1–6.
- Type/name consistency: all later UI/provider calls use the exact service and delegate names defined in Tasks 3–4; `local_movies` and `local_shows` are rail keys, while `local_library`, `local_seasons`, and `local_episodes` are screens/intents.
- Review Focus: all five high-risk inputs have named tests in their owning tasks.
- Scope guard: no central Kodi library, another SMB client, extra source support, NFO, trailer work, release work, or credential persistence was added.
- Proportion: steps specify interfaces, inputs, assertions, and verification commands rather than implementation bodies.
