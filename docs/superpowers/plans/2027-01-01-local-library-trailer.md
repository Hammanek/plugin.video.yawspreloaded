# Local Library Trailer, Title Cleanup and Compact Navigation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add the existing TMDB/YouTube Trailer action to local movies/shows, ignore standalone CZdab tags in local title searches, and shrink right navigation to compact right-anchored buttons.

**Architecture:** Preserve local file identity and current catalog metadata. Resolve TMDB identity only when a trailer is requested, then reuse the existing provider and `tmdb_trailer` route. Extend the shared title cleaner and native navigation layout without introducing a new card schema, YouTube handler, or character-width estimate.

**Tech Stack:** Python 3.8+, stdlib `unittest`, Kodi `xbmcvfs`/`xbmcaddon`/native WindowXML, existing `LocalLibraryService`, `NetflixProviders`, Nocturne layouts.

**Spec:** [Local library trailer, title cleanup and compact navigation design](../specs/2027-01-01-local-library-trailer-design.md)

## Global Constraints

- Keep SMB credentials only in Kodi settings and existing authentication paths, never in new tests, cards, cache keys, screenshots, or logs.
- Preserve local `Card.media_id`, `Card.action`, playback, show hierarchy, and all nonlocal screens.
- Do not add dependencies, custom YouTube handling, a Webshare fallback, file renames, or a general metadata-alias merge.
- Local Trailer is only for `movie` and `tvshow`; standalone seasons/episodes keep their current CTA sets.
- The release after 2.5.5 is 2.5.6. All tests and ordinary-user release notes are required before publication.

## Review Focus

- A movie/show with no TMDB match or an identity from another source must produce the normal missing-trailer message, not a wrong video or leakage of a local file.
- Standalone `CZdab` variants must be removed without mutating real titles such as `CZdabova`, and without destroying a year or release group.
- Unknown/localized right labels must retain native width rather than being guessed; right controls must remain right-anchored with a four-unit boundary gap.
- Clicking local Play after adding Trailer must still call only `local_playback(card.action)`; episodes and seasons must not gain a new CTA.
- Missing trailer or YouTube plugin must use existing messages and YouTube behavior, without invoking a second custom handler.

---

### Task 1: Ignore standalone CZdab tags while preserving titles and years

**Files:**
- Modify: `yawsp_app/local_media.py`
- Test: `tests/test_local_media.py`

**Interfaces:**
- Consumes: existing `parse_media_path(relative_path, current_year)`.
- Produces: unchanged `ParsedMedia` signature and fields; `Clayface CZdab.mkv` becomes `ParsedMedia("movie", "Clayface", 0)`.

- [ ] **Step 1:** Write failing cases for `Clayface CZdab.mkv`, `Clayface CZdabing 2026.mkv`, `Clayface.cz-dab.2026.mkv`, and preservation of `CZdabova.mkv`; explicitly expect title `Clayface`, year 2026 where present, and title `CZdabova` for the preservation case.
- [ ] **Step 2:** Run `python -B -m unittest tests.test_local_media -v`; confirm the new CZdab cases fail because the extracted title retains the tag.
- [ ] **Step 3:** In `_clean_title`, before quality/year processing, remove only standalone case-insensitive `CZdab`/`CZdabing` tokens with space, dot, underscore, or hyphen separators so year extraction and existing release truncation still run. Do not touch the original filename.
- [ ] **Step 4:** Run `python -B -m unittest tests.test_local_media tests.test_local_library -v`; expect all existing title, alias, grouping, Unicode and parent-fallback tests to pass.
- [ ] **Step 5:** Commit with `git add yawsp_app/local_media.py tests/test_local_media.py && git commit -m "fix: ignore CZdab in local title searches"`.

### Task 2: Local movie/show Trailer through the existing TMDB route

**Files:**
- Modify: `yawsp_app/local_library.py`, `yawsp_app/netflix_providers.py`, `yawsp_app/netflix_window.py`
- Test: `tests/test_local_library.py`, `tests/test_netflix_providers.py`, `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: `_catalog.movies` and `_catalog.shows` already found and retained by `_ensure_catalog()`.
- Produces: `LocalLibraryService.trailer_identity(file_or_show_id)` returning `("movie", tmdb_id)`, `("tv", tmdb_id)`, or `None`; `NetflixProviders.local_trailer_action(card)` returning the same `tmdb_trailer` plugin URL shape as `trailer_action()` or `None`.

- [ ] **Step 1:** Write failing `LocalLibraryService` tests for a matching movie with metadata ID, matching show with metadata ID, metadata-free entries, and an unknown/other-source ID. Assert the exact `movie`/`tv` pairs and no source filename, SMB URL or credentials in returned values.
- [ ] **Step 2:** Add a provider test that `local_trailer_action` produces `action=tmdb_trailer&media=movie|tv&id=<public TMDB ID>` for both local card kinds and `None` without identity. Run these focused tests and observe missing implementation failures.
- [ ] **Step 3:** Implement identity lookup under the existing operation lock using `_ensure_catalog()` and the current metadata, not `Card.media_id` rewrites. Implement the provider using the existing `_url(action="tmdb_trailer", ...)`, returning `None` for unknown identities.
- [ ] **Step 4:** Run the focused service/provider tests and all existing local-library and provider tests; expect direct SMB file identity and playback behavior to remain green.
- [ ] **Step 5:** Add failing local-window tests asserting `[1005, 1009]` for local movie/show detail, `[1005]` for season/episode, Trailer invokes the new local action, and metadata-free Trailer only notifies `30423`; existing local Play still delegates to `local_playback`.
- [ ] **Step 6:** Remove the local `show_trailer = False` suppression (so the existing `media in ("movie", "tvshow")` rule applies). In `onClick(1009) for a local origin, call the new provider helper, notify 30423 for `None`, and otherwise reuse `_run_plugin()`. Do not add a Webshare or new YouTube branch.
- [ ] **Step 7:** Run local window, delayed-read and nonlocal trailer-related tests. Then commit with `git add yawsp_app/local_library.py yawsp_app/netflix_providers.py yawsp_app/netflix_window.py tests/test_local_library.py tests/test_netflix_providers.py tests/test_netflix_window.py && git commit -m "feat: add trailers to local library"`.

### Task 3: Compact right-aligned native navigation

**Files:**
- Modify: `yawsp_app/nocturne_action_layout.py`, `yawsp_app/netflix_window.py`, `resources/skins/default/720p/NetflixHome.xml`, `resources/skins/default/720p/NetflixFontsetHome.xml`
- Test: `tests/test_nocturne_action_layout.py`, `tests/test_netflix_window.py`, `tests/test_resources.py`

**Interfaces:**
- Consumes: existing `(id, label, preferred_x, y, current_native_width)` navigation entries.
- Produces: `layout_navigation(layout_family, entries, metrics=None, right_edge=None)`; when `right_edge=1248` is supplied, returned positions anchor the last button's right edge at 1248 and separate preceding buttons by four units.
- Produces: right control widths from native `auto`; `_update_navigation` still emits widths and positions for controls 2006/2007/2008 but does not move the left group.

- [ ] **Step 1:** Add a pure-layout failing test with native widths 100, 150, 60. Assert `x2008 + 60 == 1248`, `x2007 + 150 + 4 == x2008`, `x2006 + 100 + 4 == x2007`; include an unknown label whose current width must be retained. Existing left-layout expected origins must not change.
- [ ] **Step 2:** Run the focused layout test and observe the missing right-edge behavior.
- [ ] **Step 3:** Add optional `right_edge` handling that walks known widths from right to left and uses the existing `NAVIGATION_GAP`, while preserving default behavior. Change both skin files for controls 2006/2007/2008 to `<width>auto</width>`. In `_update_navigation`, build utility entries using their current native widths and call the right-edge variant; include the respective widths/positions in the existing signature so relayouts occur when needed.
- [ ] **Step 4:** Add/update native-window tests proving widths/positions resolve, right anchoring and left controls do not move, and both resource definitions keep centered text and offset 8. Run layout, resource and focused window tests; expect green without new margin or font estimates.
- [ ] **Step 5:** Run all navigation and local-window regressions. Commit with `git add yawsp_app/nocturne_action_layout.py yawsp_app/netflix_window.py resources/skins/default/720p/NetflixHome.xml resources/skins/default/720p/NetflixFontsetHome.xml tests/test_nocturne_action_layout.py tests/test_netflix_window.py tests/test_resources.py && git commit -m "fix: compact right navigation buttons"`.

### Task 4: Review, document and verify release 2.5.6

**Files:**
- Modify: `addon.xml`, `README.md`, `TECHNICAL.md`, `tests/test_documentation.py`
- Optional external notes only: approved temporary directory; no credentials or private media paths.
- Deploy: shared checkout `C:\Users\jkrat\Desktop\Share\Kodi\plugin.video.yawspreloaded` after release verification.

**Interfaces:**
- Consumes: tested behavior from Tasks 1–3.
- Produces: annotated tag `v2.5.6`, public release with attached `plugin.video.yawspreloaded-2.5.6.zip`, and a byte-verified shared copy after hosted tests.

- [ ] **Step 1:** Run focused reviewer(s) read-only on connected catalog/provider/window/layout changes; evaluate unknown identity, URL/path privacy, CTA layout, false-positive title token removal, and no test that only assumes rendering. Fix Critical/Important findings test-first and rerun affected suites.
- [ ] **Step 2:** Add RED documentation assertions for version 2.5.6, Trailer on local movies/shows, normal missing-trailer behavior, removal of standalone CZdab, and compact right-anchored navigation. Confirm missing documentation/version failures, then update addon news, README user-facing installation/features/limits and TECHNICAL contracts to green.
- [ ] **Step 3:** Run `python -B -m unittest discover -s tests` and `python -B scripts/verify_release.py`; require final `OK` summaries, version 2.5.6 and exact runtime archive membership. Use the `scripts/kodi_live_harness.py` prescribed Kodi live process, capture safe screenshots and avoid changing source settings or revealing data. Record if a real TMDB-trailing YouTube playback cannot be exercised.
- [ ] **Step 4:** Inspect final diff/status, run `git diff --check`, create the release preparation commit, build its archive, fast-forward `main` and push annotated `v2.5.6`. Await Python 3.8/3.12 success for both references; only then publish the ordinary-user release and asset.
- [ ] **Step 5:** Re-download the asset, verify exact archive bytes and committed source, then put the verified ZIP in the internal and user-facing shared roots. Only after verification remove older installation ZIPs from the shared root; confirm latest release target and report any remaining unverified Android/YouTube behavior explicitly.
