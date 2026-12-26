# Four-row Watchlist and Hero Cache Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Limit both watchlist previews to four rows with a final native Show all card, enable Kodi's existing hero texture cache, and publish the verified result as `v2.4.3`.

**Architecture:** Append an immutable `media="show_all"` Card after the existing preview slice. Its ordinary native card placement/focus replaces the heading duplicate, and the existing click dispatcher opens the owning section. Independently opt the hero into Kodi's documented image cache.

**Tech Stack:** Python 3.8+/Kodi 21.2 ControlButton, frozen dataclasses, stdlib unittest, existing native grid renderer and no new dependency.

**Spec:** `docs/superpowers/specs/2026-12-27-watchlist-four-rows-and-hero-cache-design.md`

## Global Constraints

- At most 23 real media plus the twenty-fourth `show_all` action per preview section; action follows the last media on smaller nonempty previews too.
- Preserve upstream preview order, full-watchlist content/global sort, existing localized action `30456`, primary/CTA behavior and 36-slot native rendering capacity.
- No extra sentinel metadata or image downloads, no addon-owned image cache, no hardcoded extra subtitle and no empty-preview sentinel.
- Use existing `open_show_more(section_index)` without a new provider round trip.
- The user approved implementation through publication. Never move or republish `v2.4.2`; release only the new reviewed commit after evidence and release documentation are complete.

## Review Focus

- Fewer than 23 genuine items and empty previews: size/row limit and real content identity — Tasks 1–2.
- Both separate and paired preview paths: action cannot disappear inside a wrapper — Task 1 public APIs and Task 2 real grid/window behavior.
- `show_all` is never treated as a real media target or as a media metadata request — Tasks 1–2.
- Heading duplicate must not coexist with the end card; unrelated catalog/full watchlist remain — Task 2.
- Hero returns to an earlier image with `useCache=True`, yet distinct artwork cannot remain stale — Task 3.

---

### Task 1: Four-row data and action identity in both preview APIs

**Files:**
- Modify: `yawsp_app/netflix_providers.py`
- Modify: `tests/test_netflix_providers.py`

**Interfaces:**
- Produces: `Card(media="show_all", media_id="movies"|"shows", title=<localized 30456>, ...)` as the final preview card. All preceding cards are genuine TMDB media.
- Retains: `read_watchlist_preview(category)` and `read_watchlist_previews()` signatures and frozen Card/Rail models.

- [ ] **Step 1: RED tests**
  Direct single-section and paired previews with 51 genuine values must each yield 24 cards, with 23 real items and last `.media == "show_all"` plus `.media_id == "movies"`/`"shows"`, correct localized title and correct genuine first/last titles. Paired previews also assert per-section ordering and that full non-preview returns retain 51 real items with no sentinel. Test that metadata receives only the 23 genuine IDs and an empty preview receives no sentinel. Update earlier 50/sixth-row expectations and adjacent small-preview assertions to four-row behavior.
- [ ] **Step 2: Verify RED**
  Run the changed tests. Expect length 24 versus current 50 and missing sentinel, never a fixture typo.
- [ ] **Step 3: Minimal provider implementation**
  After slicing values to 23 and completing genuine Card/metadata construction, append the immutable sentinel through `Card(...)` using runtime localized 30456. Do not pass the sentinel into `_cards`, `_metadata` or genre/media lookup. Use no synthetic action when there are no genuine media.
- [ ] **Step 4: Verify GREEN and adjacent provider suite**
  Expect all changed tests and `python -B -m unittest tests.test_netflix_providers -v` to pass.
- [ ] **Step 5: Commit**
  `fix: bound watchlist previews to four rows`.

### Task 2: Native action card, activation and duplicate suppression

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `yawsp_app/netflix_grid_view.py`
- Modify: `tests/test_netflix_window.py`
- Modify: `tests/test_nocturne_grid_view.py`

**Interfaces:**
- Consumes: Task 1 immutable `media="show_all"` Card in both APIs.
- Produces: native end-card with existing `open_show_more(section_index)` activation; no heading action on the same preview.

- [ ] **Step 1: RED native and action-routing tests**
  Assert a 24-card preview (23 real plus sentinel) creates four rows, the sentinel at `(row 4, column 6)` / document position `(x=1054,y=813)` with 194×120 native treatment. Scroll to the real last row before checking its native slot. It must hide heading `5301` duplicate while preserving `.slot_target` identity. Nonempty smaller inputs end the action immediately after the genuine last card. A real-window activation test verifies exactly one owning section `open_show_more(index)`, not detail/playback/search, and no empty primary CTA. An ordinary media card in the same slot must retain its original activation.
- [ ] **Step 2: Verify RED**
  Expect missing sentinel navigation and a visible heading duplicate, not guessed pixel offsets.
- [ ] **Step 3: Minimal renderer and click routing**
  Hide the heading action only when appropriate on that rail and a real `show_all` sentinel is the final card. Preserve the default heading-more path for other catalogs and the full watchlist. At the existing immutable-card dispatch in `_handle_click`, use the renderer's matching `(section, card)` target and call `open_show_more(section)` once. Treat the sentinel as a utility for hero CTA visibility.
- [ ] **Step 4: Verify GREEN and navigation/adjacent suites**
  Run `python -B -m unittest tests.test_nocturne_grid_view tests.test_netflix_window -v`; expect PASS. Include existing Choose/Back/navigation and full-watchlist contracts.
- [ ] **Step 5: Commit**
  `feat: place watchlist show all in final card`.

### Task 3: Enable the existing hero texture cache

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: existing image URLs and `_hero_signature` change detection.
- Produces: hero `setImage(image, True)`; no extra cache/state.

- [ ] **Step 1: RED A → B → A test**
  With genuine Cards A and B, spy on control 1001 and set/update successive controller rails. Require calls `(backdrop-A,True)`, `(backdrop-B,True)`, `(backdrop-A,True)` in exact order, and the final visible A image. Before the fix the Boolean is False.
- [ ] **Step 2: Verify RED**
  Run the focused hero-cache test; expect Boolean False in the path assertions.
- [ ] **Step 3: Minimal cache flag**
  Change only the nonempty hero `setImage` argument to True. Preserve actual signature updates, empty-image clearing and metadata/focus behavior.
- [ ] **Step 4: Verify GREEN and adjacent hero suite**
  Run the cache test plus existing hero/metadata/navigation window tests; expect PASS.
- [ ] **Step 5: Commit**
  `perf: enable hero texture caching`.

### Task 4: Documentation, whole verification, bounded review and release

**Files:**
- Modify `README.md`, `TECHNICAL.md` and `addon.xml` together for `2.4.3`, 23 media plus the final action, cached hero artwork, current links and accurate scope.
- Add bounded verification evidence to distinguish native/mock facts from actual physical-TV CPU/GPU limits.
- Prepare user-facing release notes without internal implementation or test-count detail.

- [ ] **Step 1: Validate scope and test everything**
  Run `python -B scripts/verify_release.py`, `git diff --check`, then `python -B -m unittest discover -s tests`; record actual output and exit codes. The previous approved 50-item suite result does not count as verification of this design.
- [ ] **Step 2: Narrow independent review**
  Request read-only review of all commits and uncommitted edits for row identity, duplicate suppression, no extra metadata/network, cache correctness and untouched full-watchlist/playback behavior. Resolve verified findings.
- [ ] **Step 3: Live mocked-data navigation and visual check**
  Back up only owned deployed files and restart the real test Kodi. Verify the native tile at last slot, ordinary/focus behavior, fewer-item placement and action activation without changing private account data. Preserve screenshots and inspect logs. Cache load/decode counts and physical TV CPU/GPU remain unmeasured unless a separate representative-device measurement is possible.
- [ ] **Step 4: Release preparation and verification**
  Complete the project release checklist: exact README/TECHNICAL `2.4.3` badge and `addon.xml` match, current features and installation links, one release-preparation commit, clean source, repeatable archive build and archive/source byte validation. Run final local and hosted tests.
- [ ] **Step 5: Integrate and publish the approved release**
  Fast-forward `main` to the reviewed commit and push it without rewriting `v2.4.2`. Create annotated tag `v2.4.3` on that exact commit, push it and publish a GitHub release with the verified ZIP and ordinary-user Czech notes. Rebuild on the tagged commit and rerun its tests before publishing.
- [ ] **Step 6: Verify publication**
  Confirm `v2.4.3` is Latest, resolves to the intended commit, has exactly one attached ZIP, serves that same archive and preserves historical releases. Download the public asset and compare its SHA-256 and every source byte with the verified archive. Report live-TV measurement limits separately rather than claiming an unmeasured performance improvement.
