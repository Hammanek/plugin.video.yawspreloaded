# Metadata/Prefetch Optimization Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reduce unnecessary full-watchlist metadata prefetch work without changing visible cards, global filtering/sorting, preview semantics, lazy catalog reads or on-demand metadata behavior.

**Architecture:** Limit only Nocturne's provider-level eager metadata candidates to the initial four-by-six viewport, while keeping the legacy/global TMDB limit separate. Keep preview data creation and existing service caches/reservations intact.

**Tech Stack:** Python 3.8+, existing `NetflixProviders`, detached snapshots, metadata-reader and background-submission test doubles.

**Spec:** `docs/superpowers/specs/2026-12-27-tv-performance-phase-approvals-design.md`

## Measured baseline

Controlled two-scope fixture (100 records in each media family; no credentials or live transport):

| Workload | Cold candidate submissions | Same workload with available cache |
| --- | ---: | ---: |
| Both 23-item previews | 69 | 0 |
| Two full sections, current 50-item prefetch cap per category | 150 | 0 |

The candidate count is trailer + next-show IDs in `Background.metadata_submissions`, not a count of real accepted HTTP requests. Existing 23+1 card preview cap will not change. Target for the full collections is 24 metadata candidates per category per family: movie 24, TV 24 trailers + 24 shows = maximum 72, with unchanged warm zero benefit requirement.

## Global Constraints

- Only `yawsp_app/netflix_providers.py` and phase-specific tests/documentation may change.
- Do not modify the shared `WATCHLIST_PREFETCH_LIMIT=50` used by Classic TMDB paths.
- Keep every full-watchlist card and its original order/settings, generated artwork, direct media activation and current 23+1 previews.
- No real service calls; do not convert synthetic submission candidates into measured network or TV latency.

## Review Focus

- Movie and TV full cold reads must both cap incoming metadata reader IDs at 24, not merely truncate the later missing list.
- Full pages must still return all cards even when more than 24/50 inputs exist and preserve manual/global sorting.
- Existing preview cases at 23 remain unaffected, including invalid-ID filtering and show-all placement.
- Cache-read and background-submission behavior must remain tied to the same valid IDs; no unrelated metadata burst may be added.
- The UI consumer distinction is optional eager prefetch, not a license to remove on-demand resolution or full visible content.

---

### Task 1: RED→GREEN bounded Nocturne metadata prefetch and gate

**Files:**
- Modify `yawsp_app/netflix_providers.py`
- Modify `tests/test_netflix_providers.py`
- Add/update phase-2 verification documentation

**Interfaces:**
- Retain `_metadata(category, values)` signature and normal service/cache/background submission interfaces.
- Keep `_WATCHLIST_PREVIEW_MEDIA_LIMIT=23` separate from the new Nocturne eager-metadata cap.

- [ ] **Step 1: RED full cold movie/TV tests**
  Expand the cold-open boundary to require all 60 cards but metadata reader and submissions limited to 24 for each relevant family. Run it before implementation and record the actual baseline excess.
- [ ] **Step 2: Minimal provider cap**
  Compute media IDs once, slice only the Nocturne eager metadata list at 24, and use those same IDs throughout metadata reading and submission. Do not pass this cap into card construction or the global Classic limit.
- [ ] **Step 3: GREEN and before/after comparison**
  Run provider tests, then window/grid tests and full unittest discovery. Repeat the exact two-scope cold/warm candidate-measuring fixture, requiring preview 69/0, full 72/0 and unchanged full-card output.
- [ ] **Step 4: Independent review and user gate**
  Commit the phase-2 result after a narrow read-only review. Present before/after counts and stop for explicit approval before any geometry work.
