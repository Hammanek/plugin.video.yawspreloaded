# TV performance phases with explicit approval gates

The user authorized all three investigated performance areas, but required measured before/after evidence and explicit approval before each next phase. Only the active phase may change production code.

## Active phase 1: native hero/layout write deduplication

- Baseline on released commit `1789476a5033f341aabdbcef7116c4a01f1a9706`: 1453 tests OK (4 skipped).
- Recording the same `PresentationInvalidationTests` WindowXML fixture on one unchanged `_render_rail_controls()` produces 23 direct writes: 12 `setPosition` + 11 `setVisible`.
- One unchanged `_update_hero()` after spies are reset produces 8 `setVisible` navigation writes.
- These are controlled model counters, not native Kodi GPU/CPU/UI-latency measurements.

### Minimal correction

Cache the complete desired layout signature used by `_position_grid_hero()`. Compute all positions, visibility and action output as today, but return before writes only when the desired signature is identical. Reset that signature on `close_resources()`. In `_update_navigation()`, move the eight idempotent `setVisible(True)` calls behind its existing signature invalidation so unchanged localized/native layout does not rewrite visibility.

A signature change must still write the necessary native state, and a failed setter must not mark the new signature as committed. Do not skip action-presentation or route computation used for correctness.

### Acceptance and gate

- New RED test observes the baseline writes, then requires zero native writes for both unchanged paths.
- The same test changes offset and active screen and verifies real native positions/update still occur.
- Run focused tests, the whole suite and the same baseline counters afterwards. Record the counts and test outcomes.
- Independent narrow review and a local live-Kodi visual smoke may supplement, but cannot be represented as physical-TV measurement.
- Stop after phase 1. Present before/after evidence and require user approval before phase 2.

## Deferred phase 2: metadata/prefetch

Measure cold and warm accepted metadata jobs separately for both previews and full collections. Any implementation must follow that measured evidence; no speculative limit or lazy behavior is approved before the next gate.

## Deferred phase 3: geometry

Measure the actual linear scans for representative full collections first. Optimize with an indexed approach only if the measured result and regression risk justify it; preserve every position, partial block, focus and lazy-read contract.

## Deferred physical-TV validation

Cache hit/decode counts, CPU/GPU, RSS, native frame pacing and real TV input latency require a separate representative-device workload. No percentage speedup may be inferred from setter counters or desktop timings.
