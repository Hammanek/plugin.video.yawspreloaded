# Nocturne selected frame and watchlist labels Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep the inner white frame on the real card selected in hero even when CTA/navigation is focused, and rename both Nocturne watchlist collections to My movies/My TV shows without changing top navigation. Keep Home previews in real TMDB newest-first order and prove the existing More links open the complete collections.

**Architecture:** Reuse the existing four-image inner frame and the currently visible selected rail control; suppress it whenever its actual card is not the controller's hero or the rail/placeholder is unsuitable. Add one immutable mapping of new localization IDs in `netflix_data`, used by provisional and fully loaded watchlist rails alike, with no change to rail keys or Classic routes. Preserve the server-provided `created_at.desc` order only in Home previews; retain global sort choices for full watchlist and existing show-more routing to that full view.

**Tech Stack:** Python 3.8-compatible Kodi plugin, native WindowXML, gettext PO, standard-library `unittest`, isolated native Kodi 21.2 replay.

**Spec:** `docs/superpowers/specs/2026-11-29-nocturne-selected-frame-watchlist-design.md`

## Global Constraints

- Top `30459 = Můj seznam`, old `30461`, Classic UI, `watchlist_movies/shows`, media types and TMDB operations stay unchanged.
- New IDs: `30485 = My movies`, `30486 = My TV shows`; cs/sk: `Moje filmy / Moje seriály`; en: `My movies / My TV shows`.
- Home previews preserve the existing server `created_at.desc` snapshot order and stop at 20 only afterwards. Do not convert snapshot creation time into fake per-item timestamps.
- Both existing show-more links remain available only on populated watchlist rails and open the complete shared watchlist screen, which retains the user's sort configuration; verify >20 movies and >20 shows.
- No unconditional stale geometry and no persistent placeholder border. Focused native retry/New Search placeholders retain their existing behavior.
- A screenshot substitution is not a substitute for the frame behavior fix.
- Preserve both user's modified `docs/superpowers/plans/2026-11-26-netflix-alternative-ui.md` and `docs/superpowers/specs/2026-11-26-netflix-alternative-ui-design.md` outside commits.
- No release/tag/installer. Main Store font limitation is not declared fixed. Real screenshots use isolated Kodi 21.2 and provider data, no synthetic cards or exported credentials/tokens/stream URLs.

## Review Focus

- CTA/top navigation focus must not remove the frame from a visible real hero card — Task 2 explicit RED and native capture.
- Moving to another real card must move the frame, while a different card/empty or hidden rail and no hero must not retain it — Task 2 geometry/negative tests.
- Error and New Search placeholder focus must remain unchanged, but non-rail focus must not promote placeholders to persistent hero selection — Task 2 placeholder cases plus existing tests.
- Loading/configuration/error/ordinary/manual watchlist routes must use consistent localized titles without changing keys — Task 1 provider, provisional `_make_rail`, resource and refresh cases.
- Newest-first Home order versus alphabetic/user-selected full-list order, and show-more passing 20-item previews — Task 1 paired provider and navigation tests with two different card titles and 21+ items per medium.
- Current source/README percentage and screenshot hash must not become stale — Task 3 recomputes the two documented metrics and updates exact expected metadata.

---

### Task 1: Localized watchlist titles

**Files:**
- Modify: `yawsp_app/netflix_data.py` (immutable label mapping)
- Modify: `yawsp_app/netflix_providers.py:_watchlist_title`
- Modify: `yawsp_app/netflix_window.py:_make_rail`
- Modify: `resources/language/resource.language.{cs_cz,sk_sk,en_gb}/strings.po`
- Test: `tests/test_resources.py`, `tests/test_netflix_window.py`, `tests/test_netflix_providers.py`

**Interfaces:**
- Produces: `WATCHLIST_LABEL_IDS = MappingProxyType({"movies": 30485, "shows": 30486})` consumed by providers and window.
- `_watchlist_rail(..., preserve_order=False)` adds an optional keyword; only both Home preview paths set true before limiting to 20. Other calls retain current sorting and signatures/results otherwise unchanged.

- [ ] **Step 1: Write failing tests and establish show-more evidence**
  - Add a provider case asserting `read_watchlist_preview` for movies and shows has titles `My movies` and `My TV shows`, with immutable keys unchanged.
  - Use 21+ movies/shows. For preview assert the original newest-first ids/titles and maximum 20; for ordinary full `open_watchlist` assert global alphabetic sort still changes that order. No made-up per-item date is needed.
  - After `doModal`, assert first visible watchlist heading is `Moje filmy`; after clicking each actual watchlist show-more control, assert complete screen with all movie/show results and matching headings. More than 20 of each must survive; `getControl(2004)` remains `Můj seznam`.
  - Extend resource tuples with 30485/30486 for cs/en/sk and replace the obsolete provisional `Můj watchlist` expectation.
- [ ] **Step 2: Run the new cases and see sorting/text fail on current implementation**
  - Run the new provider, window and resource cases. Expect alphabetical preview and old headings/missing labels, not infrastructure errors. The pre-existing show-more link test may be green, proving no button implementation is required; >20 coverage is the new assertion.
- [ ] **Step 3: Implement mapping, PO entries, both title call sites and preview-only ordering**
  - Import the mapping in providers and window. `_watchlist_title` and `_make_rail` both use it for valid movie/show categories; remove the special home `30461` branch. Add new labels to test doubles too.
  - Skip `_sort` only when `preserve_order=True`; use that flag in `read_watchlist_preview` and `_bounded_watchlist_rails(preview=True)` in both call sites. Never pass it from full open/manual watched operations.
- [ ] **Step 4: Run focused provider/window/resource tests**
  - All focused tests pass; existing `NOCTURNE_IDS`, top-nav, language, refresh/error and full sort cases remain green.

### Task 2: Hero-selected frame across native focus changes

**Files:**
- Modify: `yawsp_app/netflix_window.py:_update_focus_frame`
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Consumes: current `_active_rail_control`, `_rail_slots`, `controller.hero`, current rail/card selections and existing 5401–5404 controls.
- Produces no new public method and no change to `_sync_focus`, `_update_hero`, CTA actions or native callbacks.

- [ ] **Step 1: Write failing frame tests**
  - `doModal` + focus list; capture first-card frame geometry. `onFocus(1005)` keeps exactly that geometry. Selecting second card and focusing the list moves the frame to x=238 at top row; `onFocus(2001)` retains it.
  - Hide when visible selected card differs from hero; persist no frame for empty history/no hero; assert focused retry/New Search behavior stays covered.
- [ ] **Step 2: Run new tests to verify RED**
  - Run `python tests/test_netflix_window.py` with test selection. Expected: old implementation hides the frame on 1005/2001, geometric x remains 34 on initial implementation and moves as expected at second card.
- [ ] **Step 3: Implement the minimal fallback in `_update_focus_frame`**
  - Use direct rail focus as today. For non-rail focus, use `_active_rail_control` only if valid/displayed. Return for no actual cards unless this is the direct focused retry/New Search placeholder. Before drawing a real-card frame, require selected card to be `controller.hero` by identity, not only a row index or label. Existing dimensions, positions, colors, and direct placeholder logic stay unchanged.
- [ ] **Step 4: Run focused and whole Nocturne tests**
  - Run `python tests/test_netflix_window.py`, `python tests/test_netflix_webshare.py`, `python tests/test_netflix_providers.py`, `python tests/test_resources.py`. All pass, including no-hero/empty states.

### Task 3: Native proof, source metrics and publication integration

**Files:**
- Revise: `README.md`, `docs/verification/2026-11-29-code-origin.md`, `docs/screenshots/nocturne-home.png`
- Revise: measurement test expectations in `tests/test_documentation.py`
- Evidence: external approved audit tree and main Store deployment report, never commit these datasets
- Preserve prior publication files and the new approved spec/plan.

**Interfaces:**
- Consumes changed runtime and accepted native screenshot; produces changed runtime hashes, image SHA-256, updated line-based estimates and human-readable labels.
- No claim of successful Store Nocturne font launch beyond actual evidence.

- [ ] **Step 1: Run full offline gates and inspect diffs**
  - `python -m unittest discover -s tests` must be all OK, `python -B scripts/verify_release.py` reports 54 runtime files. Scoped `git diff --check` covers only this plan's files. Confirm no functional existing test was weakened.
- [ ] **Step 2: Inspect and run the bounded isolated native controller**
  - Compare existing accepted `final-fix` controller/launcher with current 54-file runtime. Deploy only those files into the isolated clone, assert state and capture populated Home: second real movie triggers new hero and CTA focus does not erase its visible frame. Explicitly inspect the real selected card border. Capture both `Moje filmy` and `Moje seriály` plus top `Můj seznam`; preserve full frame and real worker/font/RPC/process cleanup and DB quick checks.
- [ ] **Step 3: Recompute code-origin metrics and update tests/docs**
  - Run the corrected origin measurement. Replace all 1.92%/62.38% expectations if changed, preserving their honest method and the actual physical/filterdenominator distinction. Add both current exact count formulas and the second-metric denominator contract must stay green.
- [ ] **Step 4: Replace screenshot and README labels and verify image**
  - Use the accepted byte-identical PNG from native Home; record actual SHA/dimensions/type and update screenshot test/method doc. README should say `Moje filmy a Moje seriály (TMDB Watchlist)`; top list remains `Můj seznam`.
- [ ] **Step 5: Independent review and final full checks**
  - Fresh read-only reviewer covers only the new plan plus any publication files changed since the prior approved DOC-01 review. Resolve blocking findings. Rerun full suite/verifier after all changes and scoped staged `git diff --cached --check`.
- [ ] **Step 6: Deploy and publish**
  - Commit exact reviewed production/resources/tests/docs only, not datasets nor user's two documents. Recompute 54 runtime hashes in Store deployment; apply only changed files with prechange backup, no `userdata` copy. Confirm helper absent, DB `quick_check`, no profile/internet/firewall exception. Push directly to `origin/main` only if remote remains non-diverged. No tag/release/installer. Verify `origin/main` equals the intended commit and preserve user's modified docs unstaged.
