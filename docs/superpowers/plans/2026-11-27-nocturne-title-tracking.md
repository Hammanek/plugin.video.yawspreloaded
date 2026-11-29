# Nocturne DOM title tracking Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reproduce the DOM title's negative tracking and 285 px ink width in native Kodi using validated native glyph metrics, without stretching or replacing text with bitmap images.

**Architecture:** First use isolated native probes as a capability gate. If and only if native `width="auto"` reports usable character measurements, integrate a small tracked-label layout into the existing fontset-specific `NetflixFontsetHome.xml`, with the original whole-label fallback for unsupported/long content and non-fontset layouts. Measure a before/after 1920×1080 A/B against the same DOM reference; preserve the already verified Font.xml marker/backup/restore lifecycle.

**Tech Stack:** Python 3.8/Kodi 21.2, WindowXML, isolated Windows Estuary, `unittest`, native PrintWindow, PNG/PIL/numpy diagnostics.

**Spec:** `docs/superpowers/specs/2026-11-27-nocturne-title-tracking-design.md`

## Global Constraints

- Match DOM title region 285 px through measured glyph advances/positions, not `aspect` deformation or bitmap text.
- Retain existing spacing/layout/visibility fixes, exact previous font restoration, one owned managed marker block, and user-custom font values (`Arial`).
- Do not infer renderer font from CSS names alone; reference versus explicit Segoe UI is already byte-identical. Use only existing authorized local font assets; no proprietary TTF distribution.
- Do not use production/global Kodi profile, real accounts, or remote media endpoints. No main-profile mutation.
- No commit, merge, push, tag, release, or installer.
- A failing capability gate is evidence for a separate fallback decision, not permission to invent untested native behavior or fake a text bitmap.

## Review Focus

- Empty strings, spaces, diacritics and titles longer than the available per-character control pool must fall back to the known original title label (Task 2 tests).
- Used, unused and currently changing slots must not leave stale glyphs, ghost text or focusable controls when a title changes (Tasks 2 and 3).
- Default/fallback layout and hibernating Font.xml source must never be changed outside an active fontset window; restore exact former font including Arial (Tasks 2/4).
- `NetflixFontsetHome.xml` must retain prior pad rgba, focus, artwork, metadata and rail titles/visibility (Tasks 3/4).

---

### Task 1: Native glyph-measurement capability gate

**Files:**
- Modify isolated `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\probe_netflix.py` only.

**Interfaces:**
- Uses existing `nocturne_measure` run/scenario fixtures with glyph controls `9101=T`, `9102=i`, `9103=é` and font `font52_title`.
- Produces one event `native_glyph_widths` with label, width and x for every measured control, plus a truthful layout source. Probe controls are hidden before capture.

- [ ] Complete the observer around existing `on_init()` to read and emit each `getLabel()`, `getWidth()`, `getX()` for ids 9101–9103. Do not catch/report a failed API as successful zero widths. Always hide them in a `finally` block.
- [ ] Read `native_glyph_widths` from the run, require non-empty finite positive widths for all three characters and reject any no-op width behavior before Task 2. If unavailable, stop and report this actual blocker instead of shipping a speculative renderer.
- [ ] Record exact measured widths and comparison with full-titled `Tiché místo`; do not guess native physical scale from CSS x pixels.

**Expected:** Native A/B harness remains 23/23 and a `native_glyph_widths` event contains three positive width values, or the capability blocker is documented with exact event/log excerpts.

### Task 2: TDD tracked-title layout with safe whole-text fallback

**Files:**
- Create: tracked-text layout helper in a narrowly scoped existing typography/window module (final name determined by the successful metric contract).
- Modify: `tests/test_netflix_window.py`.

**Interfaces:**
- Consumes a source string, a per-character measurable control sequence and the layout fontset state.
- Produces visible per-character native label positions covering the target tracked width, keeping an accessible original text fallback for no metrics/unsupported layout/pool overflow/empty strings.

- [ ] Write failing pure/helper tests for no controls, empty strings, characters with zero/invalid widths, whitespace/accent preservation, negative tracking, missing hidden slot policy and overflow fallback. The original full label must remain available in all unsupported cases.
- [ ] Implement minimal layout calculation accepting **actual** measured widths; do not hardcode per-letter advances or stretch font aspect. Stop on invalid widths rather than positioning overlapping glyph controls.
- [ ] Write failing Window interaction test: textual card change uses the helper again, removes old hidden glyph labels, updates normalized view state, and leaves all non-title views/routes unchanged.
- [ ] Run focused unit suite before proceeding.

### Task 3: Integrate user-selected DOM typography inside the existing fontset scope

**Files:**
- Modify `resources/skins/default/720p/NetflixFontsetHome.xml` and the active Nocturne renderer, never redraw the non-fontset fallback.
- Modify `yawsp_app/nocturne_fontset.py` only through existing alias table/owned marker contract if integration evidence confirms DOM-bold is intended.
- Modify `tests/test_nocturne_fontset_home.py` plus helper tests.

**Interfaces:**
- Only `layout_filename=NetflixFontsetHome.xml` opts into DOM-specific typography; `NetflixHome.xml` still works unchanged.
- Positive kicker tracking must correspond to measured native result (250 px ink) and stay localized. Title must render the same actual card title as the non-tracked version.

- [ ] Add failing parser/interaction contract tests for title font alias, glyph slots overflow, baseline fallback and real incoming text; no stale ghost text.
- [ ] Integrate DOM-compatible Bold 55 based on isolated evidence; do not infer Inter fallback or download proprietary font binaries. Preserve original aliases for all other content except the proven kicker tracking change.
- [ ] Map tracked controls without new focus actions, menu commands, calls to providers or new extra windows. Hide originals and every consumed/unused tracking slot deterministically.
- [ ] Run `python -m unittest tests.test_nocturne_fontset tests.test_nocturne_fontset_home tests.test_netflix_home tests.test_netflix_window -v` and require PASS.

### Task 4: Native A/B acceptance and evidence

**Files:**
- Modify only isolated native harness observers.
- Update `docs/verification/2026-11-27-nocturne-spacing-and-scope-audit.md` and SDD ledger.

**Interfaces:**
- Measures actual native ink against unchanged `approved-ab-reference.png`; no synthetic replacement/production screenshot retouching.

- [ ] Produce fresh 1920×1080 PrintWindow captures of the main first-card state and after focusing/resetting another title. Verify no leftover former glyphs, correct focus positions, rail count and text clipping.
- [ ] Measure `title`, `kicker`, `meta`, `plot`, both rail-title zones and same full/region MAE as `measure_vertical_alignment.py`. Require title ink width **285 px subject only to documented one-pixel native rounding**, preserving the 250 px kicker result and previously measured y coordinates.
- [ ] Apply Arial before entry and assert true restored Arial readback on close; confirm reuse/no duplicate block and no new profile-level Nocturne font persistence.
- [ ] Run full `python -B -m unittest discover -s tests -v`, `python scripts/verify_release.py` and `git diff --check`, with actual output/exit statuses in the report. Explain any remaining non-identical metrics rather than call them proof of literal bitmap equality.

**Expected:** Per-glyph and per-region numeric evidence, new native A/B images and no unverified 1:1 claim.

## Post-validation rulings

- The native prefix-pair type is Windows GDI `GetTextExtentPoint32W`, not a hand-decoded font/cache or repeated visibility pass. Short-lived handles are released on both ordinary and constructor-failure paths, covered by direct and factory-cleanup tests.
- The incumbent code uses target advance **192** after real ink comparison rather than `190`. This compensated the exact 285 px native ink width without font aspect/font-size deformation. Title y = 204 preserves the measured top y = 338 rather than an unverified font baseline.
- Metric slots must be initially `visible=true` for native registration; renderer hides them as soon as possible and on every fallback/reset. Ghosts/clipping fixtures proved that invisibility at construction prevented usable controls.
- Asset check allows only the measured first-hero 1–2 read variance, all other fixture paths retain strict expected counts. Targeted action_after wait requires the correct focused hero, not the most recent stale event; no generic timeout increase and no alternate remote accounts/endpoints.
- Multistate checks accept either tracked glyph slots **or** the proper original full-label fallback, whichever fits actual prefix metrics. They prohibit stale glyphs and require the real native selected name.
