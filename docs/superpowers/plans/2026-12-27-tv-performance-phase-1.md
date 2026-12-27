# Native Hero/Layout Write Deduplication Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Eliminate unchanged direct hero/layout native writes without altering geometry, focus, navigation or asynchronous presentation behavior.

**Architecture:** Reuse the existing invalidation approach in `NativeNetflixWindow`. Compare a complete desired layout signature before direct writes, and put navigation visibility writes behind the existing navigation signature invalidation.

**Tech Stack:** Python 3.8+, Kodi 21.2 WindowXML, stdlib unittest and existing fake native controls.

**Spec:** `docs/superpowers/specs/2026-12-27-tv-performance-phase-approvals-design.md`

## Global Constraints

- This approval gate covers only phase 1. Metadata, geometry, image URLs, playback and release publication are out of scope.
- Keep the existing UI appearance and event semantics, and reset new deduplication state on resource close.
- Distinguish fake-control call counters from real native Kodi or physical-TV measurements.

## Review Focus

- Changed grid offset must still reposition and hide/show hero/CTA correctly; covered by a phase-1 regression test.
- Active-screen changes must keep correct navigation output; covered by a phase-1 regression test.
- Changed cards, language, status and action layouts must not be hidden by a stale signature; covered by the existing presentation suite.
- Errors in native setters must not become a false committed signature; implementation assigns the signature only after all writes.
- `close_resources()` followed by reuse must not retain stale layout decisions; asserted alongside the existing invalidation lifecycle.

---

### Task 1: RED→GREEN native write deduplication and measured gate

**Files:**
- Modify `yawsp_app/netflix_window.py` for `_position_grid_hero`, `_update_navigation`, initialization and close invalidation.
- Modify `tests/test_netflix_window.py` for unchanged/skipped writes and changed-layout behavior.

**Interfaces:**
- Retain the private methods `_position_grid_hero()`, `_update_navigation()` and their existing native effects.
- Add only private desired-signature state; no public dependency or API contract changes.

- [ ] **Step 1: RED regression test**
  After `doModal()`, spy on text/CTA/navigation setters. Assert `_render_rail_controls()` and then `_update_hero()` produce no new direct writes after two unchanged paths; also change `_grid_offset` and active screen to require the correct changed positions and non-zero navigation output. Run the focused test and observe failure from current redundant writes.

- [ ] **Step 2: Minimal implementation**
  Build a desired `(control_id, method, args)` layout sequence and commit it only when the signature differs. Skip unchanged navigation `setVisible` calls behind the current existing signature comparison. Reset desired layout signature on close.

- [ ] **Step 3: GREEN and regression evidence**
  Run the new focused test and all `tests.test_nocturne_grid_view tests.test_netflix_window` tests, then full unittest discovery. Run the exact baseline counter fixture unchanged, report 23→target and 8→target counts rather than unmeasured speed claims.

- [ ] **Step 4: Review and approval gate**
  Request one read-only narrow review. Inspect diff/state reset and if possible run a bounded live Kodi visual/focus smoke without deploying unrelated work. Commit the phase-1 implementation, then stop for user approval of the measurement report before phase 2.
