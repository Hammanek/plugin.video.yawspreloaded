# Nocturne Webshare Flow and File List Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Activate movies and saved queries directly, remove watchlists from catalog pages, compact primary CTA, and present Webshare results as focus-scrolling one-line file rows without breaking shared navigation or playback restore.

**Architecture:** Reuse the immutable `Card`/`Rail`, virtual `GridDocument`, coordinator and detached session snapshot. Only `screen="files"` uses one-card `file_row` blocks and a bounded pool of twelve full-width native buttons; Kodi's own `ControlButton` scrolls long label text on focus inside a bounded text region and twelve paired noninteractive `ControlLabel` elements keep size at the right. Native acceptance established that Kodi 21.2 has no Python `ControlButton.setLabel2()` API. No second native container, directory handoff, polling loop or persistence is introduced.

**Tech Stack:** Python 3.8-compatible dataclasses and `unittest`, Kodi 21.2 `WindowXML`/`ControlButton`, existing Nocturne renderer, coordinator and playback monitor.

**Spec:** `docs/superpowers/specs/2026-11-29-nocturne-webshare-flow-and-file-list-design.md`

## Global Constraints

- Work stays on the user-authorized `main`; never alter or stage protected `2026-11-26-netflix-alternative-ui*.md` documents or unrelated worktree changes.
- Focus changes presentation only; it never opens detail, searches Webshare or activates media.
- Direct movie/query activation is internal, canonical Webshare navigation without autoplay or extra watchlist/account requests. TV shows retain seasons; files retain detail before Play.
- Only `screen="files"` changes to file rows; Home, Movies, Shows, watchlists, queue and history retain six-column cards.
- File row values are exactly `FILE_ROW_HEIGHT=56`, `BLOCK_GAP=12`, `x=32`, `width=1216`, pool `5800–5811`; normal card blocks remain `120` high with six columns.
- Every new XML control is runtime-hidden, never XML-static `<visible>false</visible>`; unused pools are hidden during every render. The GUI pool stays bounded at twelve file buttons.
- Filename remains the full `Card.original_title`; never parse size back out of `title`. A paired noninteractive `ControlLabel` exposes `Card.size_label`; no custom scrolling Timer or animation is added.
- Snapshot stays immutable and memory-only, excluding provider/runtime/GUI/thread/monitor/lock ownership and secrets. Old outcomes remain lifetime/source/epoch fenced, and playback never auto-replays.
- Keep Python 3.8 syntax, current plot constraints and the single existing `59999` drain. No new service, Timer or periodic poll.
- Do not call mocks proof of native visual acceptance. Push, tag and GitHub publication require an explicit user instruction.
- Local ZIPs are never committed. Rebuild the canonical `plugin.video.yawspreloaded-2.3.0.zip` from exact HEAD blobs and refresh `-fixed.zip` by a new project-local copy so it inherits share ACL; do not move it across folders and preserve protected access.

## Review Focus

- Thousands of results and cross-page paging must never use a recycled row for a different file or exceed twelve native file buttons; pinned by Task 6 `test_file_row_pool_is_bounded_and_identity_follows_current_block` and Task 7 `test_file_list_paging_restores_identity_without_cross_slot_activation`.
- Empty, invalid or extremely long Unicode filenames/sizes must retain the full original filename and a safe size label while native focus scrolling works; pinned by Task 4 `test_webshare_card_separates_exact_unicode_filename_and_safe_size` and Task 6 `test_file_rows_use_full_name_and_right_aligned_size`.
- Status-only/error files, fixed top navigation and partially visible first/last rows must always reach a visible actionable target; pinned by Task 7 `test_file_list_navigation_top_retry_and_partial_rows_use_visible_targets`.
- File deletion while playing or an old async completion must not activate replacement media or attach stale data to the restored list; pinned by Task 7 `test_file_restore_and_late_result_use_generation_and_nearest_visible_fallback`.
- Literal XML-hidden controls and misleading fake visibility must not return: both layout pools are statically guarded in Task 6 and actual Kodi rendering/focus/native scrolling is the explicit user acceptance gate in Task 8.

---

### Task 1: Direct movie and saved-query activation

**Files:**
- Modify: `yawsp_app/netflix_window.py:1662-1699,1752-1782,2144-2183,2200-2239`
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Consumes existing `Card.action`, `Card.original_title`, `_search_handoff(url)`, `_show_webshare_results(what=None, offset=0, original_focus=None)` and `Card.media`.
- Produces no new public API. Movie activation and saved-query activation go directly to existing search navigation; all other media flows keep their current signatures.

- [ ] **Step 1: Write RED tests `test_movie_card_activation_goes_directly_to_webshare_without_detail` and `test_saved_query_activation_repeats_query_without_detail_or_stale_filters`.** For movie, initialize a normal window, activate its first movie card through native click and Enter paths separately, assert `screen == "files"`, the canonical title query/sort and no intermediate `detail`/autoplay. For query, set `search_category="stale"` and `search_sort="stale"`, activate a query card, assert exact query text, `screen == "files"`, both filters `None` and no duplicated history entry. Add a focus-only test proving no `_open_detail` or `_show_webshare_results` call.

- [ ] **Step 2: Run the new tests and require the expected detail/filter failures.**

Run: `python -B -m unittest tests.test_netflix_window.NativeWindowTests.test_movie_card_activation_goes_directly_to_webshare_without_detail tests.test_netflix_window.NativeWindowTests.test_saved_query_activation_repeats_query_without_detail_or_stale_filters -v`
Expected: FAIL because generic activation calls `_open_detail(card)` and saved queries retain stale filters.

- [ ] **Step 3: Implement narrow `movie` and `query` branches in card activation.** Pass movie `card.action` to `_search_handoff`; set category/sort to `None` and pass query `card.original_title` to `_show_webshare_results`. Do not activate media, alter the TV/file branches or duplicate a saved query. Keep query removal available via its existing secondary action `1006` on the focused card.

- [ ] **Step 4: Run the activation, file-flow and existing TV/query suites.**

Run: `python -B -m unittest tests.test_netflix_window tests.test_netflix_webshare -v`
Expected: OK, including existing `test_show_opens_seasons_then_canonical_episode_search`, `test_existing_query_opens_search_and_can_be_removed` equivalents and Back tests updated only where direct movie/query flow intentionally removes the detail step.

- [ ] **Step 5: Commit as `feat(nocturne): open movie and saved searches directly`.** Stage only the named runtime/test files.

### Task 2: Discovery-only Movies and Shows

**Files:**
- Modify: `yawsp_app/netflix_window.py:723-796,930-959`
- Test: `tests/test_netflix_window.py`, `tests/test_nocturne_operation_coordinator.py`

**Interfaces:**
- Consumes `_SOURCES`, `_show_media(category)`, lazy `_request_visible_grid_sources()`.
- Produces Movies keys `("popular_movies", "top_rated_movies")` and Shows keys `("popular_shows", "top_rated_shows")`; Home/Můj seznam keep their existing watchlist APIs.

- [ ] **Step 1: Write RED `test_media_screens_contain_only_discovery_and_do_not_start_watchlist_reads`.** For each category, spy `_begin_nocturne_read`, open the media screen and assert exact ordered rail keys and no read kind/source domain belonging to watchlists. Assert popular is `loading`, top-rated `cold`, and scrolling to the top-rated viewport starts it once. Keep an assertion that Home still owns both watchlist previews and Můj seznam still loads both full watchlists.

- [ ] **Step 2: Run the new test and require watchlist/read failures.**

Run: `python -B -m unittest tests.test_netflix_window.NativeWindowTests.test_media_screens_contain_only_discovery_and_do_not_start_watchlist_reads -v`
Expected: FAIL because each media screen prepends a watchlist rail and starts its read.

- [ ] **Step 3: Remove media-screen watchlist construction/read setup only.** Keep category-matching `_SOURCES`, existing first usable focus and lazy preload behavior. Do not touch `_show_home`, `_show_watchlist`, providers or discovery endpoints.

- [ ] **Step 4: Run media, coordinator and direct-activation tests.**

Run: `python -B -m unittest tests.test_netflix_window tests.test_nocturne_operation_coordinator tests.test_netflix_webshare`
Expected: OK.

- [ ] **Step 5: Commit as `feat(nocturne): keep catalog screens discovery only`.** Stage only named files.

### Task 3: Compact primary CTA padding

**Files:**
- Modify: `yawsp_app/nocturne_action_layout.py:134-173`, `yawsp_app/netflix_window.py:1142-1224`
- Test: `tests/test_nocturne_action_layout.py`, `tests/test_netflix_window.py`, `tests/test_nocturne_fontset_home.py`

**Interfaces:**
- Consumes `measure_action(layout_family, label, legacy_width, primary=False, play_icon=False, metrics=None)` and `layout_actions()` without signature changes.
- Produces Nocturne primary **Přehrát** `(width=85, text_width=40, text_offset=30)` and Default `(91, 45, 30)`. Right primary padding is `14`, left primary remains `30`; non-primary measurements stay unchanged.

- [ ] **Step 1: Change existing primary-width expectations into a RED regression and add `test_compact_primary_padding_does_not_change_secondary_actions`.** Assert the exact Nocturne/Default values above. In the three-action Nocturne fixture **Přehrát + Informace o souboru + Obnovit** expect widths `{1005:85, 1006:142, 1008:72}`, text widths `{1005:40, 1006:114, 1008:44}`, offsets `{1005:30, 1006:0, 1008:0}` and positions `{1005:(32,329), 1006:(123,329), 1008:(271,329)}`. Default secondary **Informace o souboru** remains width/text width `157/129`; Nocturne remains `142/114`. Unknown labels retain legacy widths.

- [ ] **Step 2: Run action-layout tests and require only primary geometry failures.**

Run: `python -B -m unittest tests.test_nocturne_action_layout -v`
Expected: FAIL on primary width and following positions, not secondary measurements.

- [ ] **Step 3: Change only primary right padding selection in `measure_action()`.** Preserve existing font extents, primary boundary slack (`2` Default/`1` Nocturne), left origin and positions algorithm. Do not alter XML fonts or plot geometry.

- [ ] **Step 4: Run CTA and paired-layout suites.**

Run: `python -B -m unittest tests.test_nocturne_action_layout tests.test_netflix_window tests.test_nocturne_fontset_home`
Expected: OK after updating only intentional primary-type expectations.

- [ ] **Step 5: Commit as `fix(nocturne): compact primary action width`.** Stage only named files.

### Task 4: Detached filename and size values

**Files:**
- Modify: `yawsp_app/netflix_data.py:26-46,226-244`
- Test: `tests/test_netflix_data.py`, `tests/test_nocturne_session.py`

**Interfaces:**
- Produces final optional `Card.size_label: str = ""` after `duration`, preserving all existing constructors. `webshare_card(value, action)` continues returning `Card`; its `original_title` is the exact filename, `title` remains `"filename (formatted size)"`, `size_label` is the existing `_sizelize()` result.
- Task 6 consumes `card.original_title` and `card.size_label` independently.

- [ ] **Step 1: Write RED `test_webshare_card_separates_exact_unicode_filename_and_safe_size`.** Use a long Unicode filename (`Příliš žluťoučký kůň 😀 …` with repeated suffix), `size="1073741824"` and assert exact unmodified original, unchanged composite title and `size_label == "1.00GB"`. Add invalid/missing-size subcases retaining the existing `"?"` path, and assert every non-file `Card()` defaults to `size_label == ""`.

- [ ] **Step 2: Run data tests and require missing-field failures.**

Run: `python -B -m unittest tests.test_netflix_data -v`
Expected: FAIL because `Card.size_label` does not exist.

- [ ] **Step 3: Add the final frozen field and populate it once in `webshare_card()`.** Reuse the same local formatted value for composite title and `size_label`; no raw API/token data, parsing of title, truncation or new Card constructors elsewhere.

- [ ] **Step 4: Run data and snapshot suites.**

Run: `python -B -m unittest tests.test_netflix_data tests.test_nocturne_session`
Expected: OK; existing snapshot capture/restore carries the immutable value without new serialization.

- [ ] **Step 5: Commit as `feat(nocturne): retain separate file size label`.** Stage only named files.

### Task 5: Pure one-card file-row geometry

**Files:**
- Modify: `yawsp_app/nocturne_grid.py:7-169`
- Test: `tests/test_nocturne_grid.py`

**Interfaces:**
- Extends `build_grid_document(rails, hero_bottom, sections=None, file_rows=False)` compatibly; default keeps existing six-column geometry.
- Produces `FILE_ROW_HEIGHT=56` and `GridBlock(kind="file_row", section, (card_index,), top, 56)` for every card when `file_rows=True`. Existing `GridDocument`, movement, scrolling and visibility signatures are unchanged and consumed by Task 6.

- [ ] **Step 1: Write RED `test_file_rows_are_single_items_with_bounded_navigation_and_scroll`.** Build a two-category document using `file_rows=True`; assert one card index per `file_row`, exact `56+12` vertical progression and original `sections` identities. Test up/down across rows/categories, left/right no-op within a row, empty/error status fallback, `scroll_to_target()` full 56px reveal, `visible_blocks()` clipping and clamp/max-scroll at the last row. Add `file_rows=False` preservation of existing six-card/120px blocks.

- [ ] **Step 2: Run grid tests and require missing-parameter/kind failures.**

Run: `python -B -m unittest tests.test_nocturne_grid -v`
Expected: FAIL because `file_rows` and `file_row` do not exist.

- [ ] **Step 3: Add the constant and optional builder branch only.** Reuse the current block/top/section_rows pipeline rather than a second document type. Avoid special cases in generic movement/scroll helpers unless tests reveal a concrete incorrect assumption.

- [ ] **Step 4: Run pure grid and model tests.**

Run: `python -B -m unittest tests.test_nocturne_grid tests.test_netflix_data tests.test_nocturne_session`
Expected: OK.

- [ ] **Step 5: Commit as `feat(nocturne): model one-line file row geometry`.** Stage only named files.

### Task 6: Bounded native two-label file-row pool

**Files:**
- Modify: `yawsp_app/netflix_grid_view.py:1-181`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Test: `tests/test_netflix_grid_view.py`, `tests/test_netflix_window.py`, `tests/test_nocturne_fontset_home.py`

**Interfaces:**
- Consumes Task 4 `card.original_title`, `card.size_label` and Task 5 `GridDocument` blocks.
- Produces renderer file slots `5800–5811` bound through existing `slot_target(control_id)`, and `slot_height(control_id)` reporting the full required block height (`120` card/status or `56` file row). `NativeGridRenderer.render()` retains its existing signature.
- Task 7 consumes slots as ordinary grid identities and uses `slot_height()` for full visibility/focus/restore decisions.

- [ ] **Step 1: Write RED XML and renderer tests.** `test_file_row_pool_has_no_permanent_skin_hidden` asserts both layouts contain exactly twelve unique buttons `5800–5811`, `x=32`, `width=1216`, `height=56`, centered vertically, and none has literal `<visible>false</visible>`. `test_file_rows_use_full_name_and_right_aligned_size` renders a long Unicode file and checks `setLabel` original filename plus a paired `5850+slot` label for formatted size, no poster/shade or unavailable `setLabel2`, correct slot identity/full-width position and no activation. `test_file_row_pool_is_bounded_and_identity_follows_current_block` renders enough rows to overflow, scrolls and verifies at most twelve visible file buttons, twelve bounded slots, old identities cleared and current block identities restored. Assert all other pools are hidden when unused.

- [ ] **Step 2: Run the named tests and require missing-control/slot-height failures.**

Run: `python -B -m unittest tests.test_netflix_grid_view tests.test_nocturne_fontset_home.PairedFontsetLayoutTests -v`
Expected: FAIL because file-row buttons and `slot_height()` do not exist.

- [ ] **Step 3: Implement full-height bookkeeping and file-row rendering.** Reset both labels, positions, slot identities and heights on each render. Call native `setLabel(original_title)` on the button and `setLabel(size_label)` on the paired right label, bind each visible block to one `5800+slot` button and `5850+slot` label, and hide every unused native pool. Generalize `_frame(..., card_height=120)` and `slot_height()`; do not change the render signature or six-column rendering.

- [ ] **Step 4: Add the paired twelve-button XML pool using established colors/textures.** Use left horizontal alignment and center vertical alignment; no literal visible=false. Rely on Kodi button focus scrolling, with no custom timer, animation or font changes. Keep exactly one `59999` and no horizontal list/panel control.

- [ ] **Step 5: Run native presentation, resource-shape and grid suites.**

Run: `python -B -m unittest tests.test_netflix_grid_view tests.test_netflix_window tests.test_nocturne_fontset_home tests.test_nocturne_grid`
Expected: OK; new controls use runtime hiding and all old controls retain bounded behavior.

- [ ] **Step 6: Commit as `feat(nocturne): render full width native file rows`.** Stage only named files.

### Task 7: Integrate file rows with navigation, Back, async and playback restore

**Files:**
- Modify: `yawsp_app/netflix_window.py` (grid construction, slot-focus checks, click activation, snapshot focus and restore fallbacks)
- Test: `tests/test_netflix_webshare.py`, `tests/test_netflix_window.py`, `tests/test_netflix_home.py`, `tests/test_nocturne_operation_coordinator.py`

**Interfaces:**
- Consumes Task 5 `file_rows` builder option, Task 6 `5800–5811` slots and `slot_height()`.
- Produces file rows as full participants in existing click/focus/navigation/snapshot flows; no new entrypoint, waiter or snapshot fields are required.

- [ ] **Step 1: Write RED `test_file_list_navigation_top_retry_and_partial_rows_use_visible_targets`.** With files content, use top-nav Enter/Down, wheel, PageUp/PageDown, arrows and native Enter on a `5800` slot. Assert full 56px target reveal and current identity, no media activation until file-detail Play, scrollbar hit testing and a visible focus after clamping. In empty/error files assert Retry is reachable and fixed XML top directions cannot strand focus on hidden `5600`.

- [ ] **Step 2: Write RED `test_file_list_paging_restores_identity_without_cross_slot_activation` and `test_file_restore_and_late_result_use_generation_and_nearest_visible_fallback`.** Page away/back and assert current slot-to-file mapping plus ordinary Back history. Capture a deeply scrolled nonzero file-row snapshot, delete its selected file while playing, deliver an old outcome and restore; assert new provider/coordinator generation, stale outcome rejection, bounded nearest visible row/CTA fallback, unchanged identity unless truly deleted, no replacement activation and exactly one restored window outcome per existing entrypoint loop.

- [ ] **Step 3: Run the new integration tests and require file-slot integration failures.**

Run: `python -B -m unittest tests.test_netflix_webshare tests.test_netflix_window tests.test_netflix_home -v`
Expected: FAIL because window uses six-column documents and hardcoded card IDs/full heights for files.

- [ ] **Step 4: Pass `file_rows=self.screen == "files"` into the common builder and include file IDs in slot-based click/focus/snapshot paths.** Replace full-card height assumptions with `slot_height()` where the decision is generic. Extend initial/fallback focus enumerations and `grid_focus` snapshot detection deliberately; do not broaden destination allowlists, provider APIs or unrelated card navigation.

- [ ] **Step 5: Run all affected interaction and ownership suites.**

Run: `python -B -m unittest tests.test_netflix_webshare tests.test_netflix_window tests.test_netflix_home tests.test_nocturne_operation_coordinator tests.test_nocturne_session tests.test_nocturne_playback tests.test_netflix_launcher`
Expected: OK, including one activation, no replay, repeated playback, Back histories and old-generation fencing.

- [ ] **Step 6: Commit as `feat(nocturne): integrate file list navigation and restore`.** Stage only the named runtime/test files.

### Task 8: Independent review, documentation and local artifact verification

**Files:**
- Modify: `README.md`, `TECHNICAL.md`, `addon.xml`, `tests/test_documentation.py` only where current feature/news contracts require the new behavior
- Modify: the approved spec only to distinguish verified tests from pending native acceptance
- Test: all existing tests and `tests/test_release_verification.py`

**Interfaces:**
- Delivers the approved interaction/file-list behavior and honest local `2.3.0` archives; no automatic version bump or GitHub release is implied.

- [ ] **Step 1: Run the complete suite and Python 3.8 AST for every production module changed by Tasks 1–7.** Require OK with only established platform skips; record the actual test count.

Run: `python -B -m unittest discover -s tests`
Expected: OK.

- [ ] **Step 2: Dispatch a fresh read-only reviewer for the full implementation range, approved spec and every Review Focus case.** Require strengths, exact file:line Critical/Important/Minor findings and Ready verdict. Include native XML visibility, one/twelve-slot limits, native right-label/scroll boundary, Unicode/empty data, pagination identity, generation fencing, ACL-sensitive packaging and no extra provider calls. Fix each Critical/Important with its own RED→GREEN regression and rerun the full suite. Safe Minor findings may be fixed or explicitly ruled in the ledger; do not re-review a test-proven fix merely to repeat review.

- [ ] **Step 3: Update user/technical documentation and concise XML news without claiming native acceptance.** Describe direct movie/query activation, discovery-only Movies/Shows, compact primary CTA, one-line file rows with focus-scrolled full names/right sizes and preserved playback return. Keep version `2.3.0`, current installation guidance and badge. Culturally review defaults/localized label coverage; do not rewrite protected 2026-11-26 documents.

- [ ] **Step 4: Run documentation/release tests and verifier.**

Run: `python -B -m unittest tests.test_documentation tests.test_release_verification`
Follow with: `python -B scripts/verify_release.py`
Expected: OK, version `2.3.0`, complete runtime inventory including both modified XML layouts.

- [ ] **Step 5: Commit release documentation as `docs: describe Nocturne Webshare file list flow`.** Stage no ZIP or protected document. If review fixes are separate, commit them first with test evidence.

- [ ] **Step 6: Build `plugin.video.yawspreloaded-2.3.0.zip` from exact HEAD Git blobs and verify CRC, member set, manifest version and byte-for-byte equality for every runtime file.** Report size and SHA-256. Refresh `plugin.video.yawspreloaded-2.3.0-fixed.zip` as a new project-local copy, not a cross-folder move; require identical SHA-256 and `Get-Acl.AreAccessRulesProtected == False` so Access-Based Enumeration does not hide it on the second PC.

- [ ] **Step 7: Request native user acceptance from the approved spec.** Explicitly test focus versus click, saved-query Back/removal, media discovery rails, screenshot CTA proportions, long focused filename scrolling/right size, wheel/page/arrow/retry, file Back, playback stop and natural end. Inspect Kodi log for `Control 58xx asked to focus but can't`; do not claim native success until the user confirms. Keep all output local with no push/tag/publication.
