# TV performance phase 3: large-collection geometry

## Scope and evidence boundary

Only visible-block lookup was changed. Card/file geometry, native slot limits, ordering, focus, scroll clamping, source preloading, artwork, metadata and playback behavior were not modified.

All numbers below come from controlled Python 3.12.10 desktop fixtures. They are not Kodi native profiler results, physical-TV CPU/GPU measurements, frame timings or input latency. Candidate instrumentation and timing ran separately, so counting overhead does not contaminate timings.

## Why indexing was justified

The original `visible_blocks()` scanned every document block on every render lookup. Native presentation and visible-source preload each invoke that lookup, so large file collections paid the full scan twice per render.

Timing is the median of seven batches across top/middle/bottom offsets. Candidate counts are the number of block iterations/sliced candidates at those same offsets; visible counts are 4/6/5 for every card fixture and 6/11/10 for the file fixture.

| Fixture | Blocks | Candidates before | Candidates after | Median ms/call before | After |
| --- | ---: | --- | --- | ---: | ---: |
| 100 + 100 cards | 36 | 36 / 36 / 36 | 4 / 6 / 5 | 0.013828 | 0.004656 |
| 500 + 500 cards | 170 | 170 / 170 / 170 | 4 / 6 / 5 | 0.052195 | 0.004556 |
| 1000 + 1000 cards | 336 | 336 / 336 / 336 | 4 / 6 / 5 | 0.097406 | 0.004642 |
| 1000 file rows | 1001 | 1001 / 1001 / 1001 | 6 / 11 / 10 | 0.286806 | 0.007936 |

The 1001-block file fixture reduced synthetic Python lookup time by about 97.2% and scans from 1001 blocks to the 6–11 actual candidates. Neither number is a claimed television speedup.

## Implementation and trade-off

`GridDocument.__post_init__()` derives immutable private block-top and block-bottom tuples from its immutable block sequence. `visible_blocks()` uses:

- `bisect_right(block_bottoms, offset + viewport_top)` to exclude blocks ending at or above the viewport;
- `bisect_left(block_tops, offset + viewport_bottom)` to exclude blocks starting at or below the viewport.

Only the selected slice executes the original intersection/clipping calculations. Construction retains the public three-argument signature and the new derived fields do not participate in dataclass equality or representation.

The index moves some work and memory to document construction. Documents are cached by structural grid signature, not rebuilt for every scroll. `tracemalloc` values below are retained Python allocations immediately after construction, not process RSS; build timings use 300 builds per batch and seven batches against baseline source `91c2662` in the same process.

| Fixture | Build ms before → after | Traced KiB before → after | Additional KiB |
| --- | --- | --- | ---: |
| 1000 + 1000 cards / 336 blocks | 0.425462 → 0.467063 | 126.12 → 141.97 | 15.85 |
| 1000 file rows / 1001 blocks | 1.007459 → 1.111024 | 219.73 → 266.74 | 47.01 |

## RED/GREEN and correctness evidence

- New bounded-candidate test was RED before implementation: **1001 > 11** at the middle and **1001 > 10** at the bottom. After indexing it processes exactly the visible candidate counts.
- A separate reference keeps the original full linear calculation. Exact `GridPlacement` equality passed before and after for mixed headings/cards/statuses/file rows at every block boundary and ±1 pixel, extreme offsets, preloaded/expanded viewports and empty/reversed viewports.
- Existing tests retain the partially clipped heading/file row, far-offset empty result, focus reveal, short last rows and scroll clamps.
- Focused geometry/grid/window run: **206 tests OK**.
- Fresh full discovery run: **1460 tests, OK (skipped=4)**, exit code 0.
- `git diff --check` returned no errors.

Independent whole-branch read-only review returned **Ready to merge: Yes** with **no Critical, Important or Minor findings**. It verified the exact bisect predicates, immutable/monotonic document invariant, Python 3.8 and three-positional-argument compatibility, unchanged clipping/order/identity, native rendering and lazy-discovery consumers, and the earlier phase-1/2 boundaries. The reviewer did not rerun tests or memory/timing measurements; those remain the caller-run results above. Reviewer-run `git diff --check` passed. This readiness verdict is not a merge or release action.

## Completion boundary

No live Kodi or physical-TV benchmark was performed in this phase. No merge, tag, release or deployment is part of these measurements.
