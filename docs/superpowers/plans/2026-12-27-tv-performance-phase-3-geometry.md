# Large-Collection Geometry Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Bound each visible-block lookup to binary searches plus visible candidates while preserving exact geometry, navigation and lazy-source behavior.

**Architecture:** Cache immutable block-top and block-bottom tuples when `GridDocument` is built. Use `bisect_right(block_bottoms, offset + viewport_top)` and `bisect_left(block_tops, offset + viewport_bottom)` to select only blocks whose interiors intersect the viewport, then retain the existing placement calculations unchanged.

**Tech Stack:** Python 3.8+, frozen dataclasses, standard-library `bisect`, unittest differential and instrumentation fixtures.

**Spec:** `docs/superpowers/specs/2026-12-27-tv-performance-phase-approvals-design.md`

## Measured baseline and decision

Python 3.12.10 desktop, median of seven batches, top/middle/bottom offsets; these are not Kodi or physical-TV timings.

| Fixture | Blocks | Visited for top/middle/bottom | Visible | Median/call |
| --- | ---: | --- | ---: | ---: |
| 100 + 100 cards | 36 | 36 / 36 / 36 | 4 / 6 / 5 | 0.013828 ms |
| 500 + 500 cards | 170 | 170 / 170 / 170 | 4 / 6 / 5 | 0.052195 ms |
| 1000 + 1000 cards | 336 | 336 / 336 / 336 | 4 / 6 / 5 | 0.097406 ms |
| 1000 file rows | 1001 | 1001 / 1001 / 1001 | 6 / 11 / 10 | 0.286806 ms |

The measured whole-document scans justify indexing. `NativeGridRenderer` and visible-source preload each call this function on a render, so file rows pay the scan twice. Do not convert these desktop timings into a claimed TV percentage.

## Global Constraints

- Change only `yawsp_app/nocturne_grid.py`, `tests/test_nocturne_grid.py` and phase-3 plans/verification documents.
- Preserve every `GridPlacement` value and ordering, partial clipping, exact-touch exclusion, empty/far-off results and card/file-row geometry.
- Preserve `GridDocument(blocks, content_height, section_rows)` construction, existing public methods and immutable documents.
- Do not change native slot bounds, focus/navigation, scroll limits, source preloading, artwork, metadata or playback.

## Review Focus

- Exact viewport-touch boundaries: `block.bottom == viewport_top` and `block.top == viewport_bottom` must remain excluded.
- Empty and very short documents, negative/huge offsets and preloaded viewports outside the document must stay empty or clamp identically.
- Mixed headings, card rows, statuses and file rows with different heights must retain monotonic index correctness.
- Cached indices must belong to the immutable block tuple and never depend on mutable controller state.
- Focus reveal and lazy discovery consume geometry downstream; their suites must prove no changed target or source request.

---

### Task 1: RED→GREEN indexed visible-block lookup and gate

**Files:**
- Modify `yawsp_app/nocturne_grid.py`
- Modify `tests/test_nocturne_grid.py`
- Add `docs/verification/2026-12-27-tv-performance-phase-3-geometry.md`

**Interfaces:**
- Retain `visible_blocks(document, offset, viewport_top, viewport_bottom) -> tuple[GridPlacement, ...]`.
- Keep public three-argument `GridDocument` construction and add only private, derived immutable index fields.

- [ ] **Step 1: RED bounded-candidate test**
  Instrument a 1001-block file-row document after construction. Require a middle and bottom lookup to inspect at most 11 candidates each rather than all 1001. Record baseline failure; keep an independent linear reference in tests for exact output comparison.
- [ ] **Step 2: Differential boundary coverage**
  Compare indexed output with the original linear calculation on mixed card/file documents at every block `top` and `bottom`, both ±1 pixel after viewport transforms, plus negative and oversized offsets. Existing partial-heading and far-bottom tests remain authoritative.
- [ ] **Step 3: Minimal index implementation**
  Build private top/bottom tuples in `GridDocument.__post_init__`, use the two exact bisect predicates above and leave intersection/clipping arithmetic unchanged. Do not introduce heuristic thresholds or alternate geometry results.
- [ ] **Step 4: GREEN and repeated measurement**
  Run `tests.test_nocturne_grid`, `tests.test_nocturne_grid_view`, `tests.test_netflix_grid_view` and `tests.test_netflix_window`, then full unittest discovery. Repeat the same baseline counters/timings and compare complete placement tuples against the linear reference.
- [ ] **Step 5: Independent review and final gate**
  Record construction/memory trade-offs and verified evidence, commit only phase 3 after narrow read-only review and report measured results. Do not merge, release or claim physical-TV performance.
