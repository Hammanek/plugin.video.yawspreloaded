# TV performance phase 2: metadata/prefetch

## Scope and evidence boundary

Work stopped at phase 2. Nocturne's eager metadata candidates are capped independently from the shared Classic TMDB limit. No card list, preview limit, sorting, filtering or on-demand trailer lookup is truncated.

Measurements use 100 synthetic valid movie records and 100 synthetic valid TV records, with no credentials, transport or Kodi/TV execution. `metadata_submissions` candidates represent trailer IDs plus TV next-show IDs missing from the controlled caches. They are **not** counts of accepted network jobs, HTTP requests, physical-TV time or energy use.

## Before/after measurements

| Same two-scope workload | Before | After phase 2 |
| --- | ---: | ---: |
| Both previews, cold candidates | 69 | 69 |
| Both previews, warm candidates | 0 | 0 |
| Two full watchlists, cold candidates | 150 | 72 |
| Two full watchlists, warm candidates | 0 | 0 |

The cold full-watchlist reduction is **78 candidates (52%)** in this fixture. That is a reduction in submitted synthetic candidates, not a claimed 52% speedup of Kodi or a television. Each preview retains **23 actual titles plus `zobrazit vše ›`** (24 cards). Full outputs retain **100 movie + 100 TV cards** in the measurement.

## Implementation

`_NOCTURNE_METADATA_PREFETCH_LIMIT = 24` matches the initial four-by-six viewport. The provider applies it only to valid IDs supplied to the eager metadata reader. The reader and subsequent missing-ID submissions therefore use the same bounded list. The existing shared `WATCHLIST_PREFETCH_LIMIT = 50` remains unchanged for Classic paths.

All records are still sorted, filtered and converted into cards before this optional eager metadata boundary. Preview inputs have at most 23 valid IDs, so their behavior is unchanged. Items beyond 24 can have a colder optional trailer/next-show cache; direct content and the independent on-demand trailer activation remain available.

## Verification

- The replacement movie/TV boundary test was RED before the implementation, reporting 60 rather than the required 24 metadata IDs while preserving all 60 cards per subtest. It is GREEN after the bounded slice.
- The targeted provider/window/grid run returned **214 tests OK**.
- A fresh final `python -B -m unittest discover -s tests` run returned **1458 tests, OK (skipped=4)** with exit code 0.
- `git diff --check` returned no errors.
- Independent read-only review reported **no Critical, Important or Minor findings** and **Ready for phase-2 approval: Yes**. Its static checks covered Classic separation, complete card construction/order, invalid-record handling, cache/submission alignment, current previews and independent on-demand trailer activation. The reviewer did not independently rerun the suite or counters.

## Gate

Do not infer physical-TV performance from these counts. Phase 3 geometry remains unauthorized until these results are presented and the user explicitly approves it.
