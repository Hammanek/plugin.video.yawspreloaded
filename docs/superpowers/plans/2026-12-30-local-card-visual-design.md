# Local Card Visual Design Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make local playback CTAs match existing file playback and replace transparent missing-art cards with opaque monogram cards.

**Architecture:** Reuse the existing shared action geometry and bounded native card renderer. Change the existing empty-poster pixel to opaque and bind a bounded label pool only for artless cards; do not add a service or generate media.

**Tech Stack:** Python 3, Kodi WindowXML controls, unittest, existing `netflix_grid_view.py` / `netflix_window.py`.

**Spec:** `docs/superpowers/specs/2026-12-30-local-card-visual-design.md`

## Global Constraints

- No new dependencies, generated posters, video extraction, public API shape changes, or unrelated restyling.
- Local and file playback use the same icon origin and label; rails remain **Filmy / Seriály**.
- No fallback label may survive an empty or artwork-bearing slot.
- Execute using the already selected Native method in the existing isolated worktree; no release archive, tag, or publication.

## Review Focus

- Runtime hero layout must not overwrite the shared play origin: covered by Task 1, Steps 1–2.
- An opaque fallback must remain distinct from the hero: Task 2 checks `#17171A` with alpha 255 in Steps 1–2.
- Czech text, multiple words, one word and episode numbering: Task 2 parameterizes `Křik 7 → K7`, `Yellowjackets → YE` and `S03E05` in Step 1.
- Slot reuse between artless, artwork-bearing and empty cards: Task 2 tests hiding/clearing labels in Step 1.
- Both Nocturne skin families need all 36 monogram labels without duplicate IDs: Task 2 adds resource assertions in Step 1.

---

### Task 1: Unified Playback Action Geometry

**Files:**
- Modify: `yawsp_app/nocturne_action_layout.py`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Test: `tests/test_nocturne_action_layout.py`
- Test: `tests/test_nocturne_fontset_home.py`
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: existing `ACTION_X = 32`, `PRIMARY_TEXT_OFFSET_X = 22`, icon control 1013 and primary text control 1005.
- Produces: `PLAY_ICON_X = 38` used by both XML defaults and `_position_grid_hero()`; rendered `icon_x = 38`, icon width 8, text origin 54, leaving an 8-unit gap.

- [ ] **Step 1: Write the failing geometry assertions**

Set all three existing expected play-icon origins to 38. In `test_three_row_hero_reserve_reflows_all_content_without_layout_timer`, additionally assert `window.getControl(1013).position[0] == 38`. Keep the guard `PLAY_ICON_X >= ACTION_X + 2` so the icon stays inside the button.

- [ ] **Step 2: Run the focused tests RED**

Run: `python -B -m unittest tests.test_nocturne_action_layout tests.test_nocturne_fontset_home tests.test_netflix_window.PresentationInvalidationTests.test_three_row_hero_reserve_reflows_all_content_without_layout_timer -v`

Expected: FAIL because the layout constant/XML are 34 and runtime `_position_grid_hero()` hardcodes 46.

- [ ] **Step 3: Use one shared origin everywhere**

Set `PLAY_ICON_X` and both XML icon positions to 38. Replace the literal x-coordinate 46 in `_position_grid_hero()` with `action_layout.PLAY_ICON_X`; do not change the text origin, label, font, or width computation.

- [ ] **Step 4: Run the focused tests GREEN**

Run the Step 2 command. Expected: all tests PASS.

- [ ] **Step 5: Commit the isolated geometry fix**

```bash
git add yawsp_app/nocturne_action_layout.py yawsp_app/netflix_window.py resources/skins/default/720p/NetflixHome.xml resources/skins/default/720p/NetflixFontsetHome.xml tests/test_nocturne_action_layout.py tests/test_nocturne_fontset_home.py tests/test_netflix_window.py
git commit -m "unify Nocturne playback action geometry"
```

### Task 2: Opaque Monogram Fallback Cards

**Files:**
- Modify: `yawsp_app/netflix_grid_view.py`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `resources/skins/default/media/poster-empty.png`
- Test: `tests/test_netflix_grid_view.py`
- Test: `tests/test_nocturne_fontset_home.py`
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: immutable `Card` fields `art`, `media`, `title`, `season`, `episode`; existing card slots 5500–5535, 5550–5585 and 5600–5635.
- Produces: pure `monogram_for_card(card) -> str`; monogram label controls 5900–5935, centered with `font30_title` and `FF45454C`; `poster-empty.png` RGBA pixel `(23, 23, 26, 255)` (`#17171A`). Artless episodes with known numbering return `S{season:02d}E{episode:02d}`; movies derive initials from the stated title rules.

- [ ] **Step 1: Write failing renderer and resource tests**

Test the helper with `Křik 7 → K7`, `Yellowjackets → YE`, and an episode `3/5 → S03E05`. Render an artless card and assert label 5900 is visible with its monogram and the unchanged title remains on 5600; render an artwork-bearing card in that slot and assert the label is hidden and cleared; clear the grid and check the same. Assert `poster-empty.png` decodes to the exact opaque RGBA value and each skin has exactly one `font30_title`, `FF45454C`, centered label for every ID 5900–5935 without duplicate IDs.

- [ ] **Step 2: Run the focused tests RED**

Run: `python -B -m unittest tests.test_netflix_grid_view tests.test_nocturne_fontset_home tests.test_netflix_window -v`

Expected: FAIL on missing monogram helper/controls, stale renderer behavior and the transparent `(0, 0, 0, 0)` fallback pixel.

- [ ] **Step 3: Implement the bounded opaque monogram fallback**

Make the existing PNG one opaque `#17171A` pixel without adding another asset. Add `monogram_for_card(card)` and bind labels 5900–5935 only when no `fanart`, `thumb`, or `poster` exists; set their position and height with the card and hide/clear them in `_hide_cards()` and whenever artwork is present. Add the 36 centered label controls to each existing skin without changing card activation, frame, title or artwork controls.

- [ ] **Step 4: Run the focused tests GREEN**

Run the Step 2 command. Expected: all tests PASS without weakening existing assertions.

- [ ] **Step 5: Commit the fallback implementation**

```bash
git add yawsp_app/netflix_grid_view.py resources/skins/default/720p/NetflixHome.xml resources/skins/default/720p/NetflixFontsetHome.xml resources/skins/default/media/poster-empty.png tests/test_netflix_grid_view.py tests/test_nocturne_fontset_home.py tests/test_netflix_window.py
git commit -m "add opaque monogram cards for missing artwork"
```

### Task 3: Full Regression and Live Kodi Evidence

**Files:**
- Modify: `docs/verification/2026-12-30-local-smb-library.md` (create if absent)
- Modify only if verification exposes a defect: owning implementation files and their tests.

**Interfaces:**
- Consumes: completed Tasks 1–2 and the existing live Kodi harness.
- Produces: automated evidence plus secret-free screenshots of the shared play action and real `Křik 7` card, with unexecuted checks explicitly marked NOT VERIFIED.

- [ ] **Step 1: Run the complete suite**

Run: `python -B -m unittest discover -s tests`

Expected: success summary for all discovered tests and existing skips only.

- [ ] **Step 2: Check the focused layouts in live Kodi**

Synchronize changed runtime/resources to the existing Microsoft Store Kodi profile without resetting it. Capture a local Play action and the real `Křik 7` card in both available fontset layouts. Verify the icon and text gap matches file playback, the fallback is opaque with `K7`, the title remains readable, and artwork-bearing cards are unchanged. Use print/log inspection that never exposes SMB credentials.

- [ ] **Step 3: Record and commit evidence**

Write actual results, any failed native checks, final test counts and external screenshot paths; do not claim a natural-end playback result unless its RPC observations passed.

```bash
git add docs/verification/2026-12-30-local-smb-library.md
git commit -m "verify local card visual design in Kodi"
```

## Self-Review Result

- Spec coverage: shared playback geometry, opaque background, title/episode monograms, stale-slot cleanup, both XML pools and live evidence map to Tasks 1–3.
- Type/name consistency: all tasks use the existing control ranges and add only `monogram_for_card(card)` and controls 5900–5935.
- Review Focus: all five high-risk inputs have owning assertions; no empty checklist items.
- Proportion: three small tasks with discrete test cycles; no new abstraction or speculative subsystem.
