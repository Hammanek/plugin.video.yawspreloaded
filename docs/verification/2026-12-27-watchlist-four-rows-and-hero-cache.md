# Four-row watchlist and hero texture cache verification

Date: 2026-12-27. Candidate manifest: **2.4.3**. Baseline: `b8413ae42d8f8dbbc99c8856b886820c3b83db4f` / published `v2.4.2`.

## Approved behavior

- Separate `Moje filmy` and `Moje seriály` previews preserve upstream `created_at.desc` order.
- Each nonempty preview has at most 23 genuine cards followed by localized `zobrazit vše ›` as card 24, i.e. four rows of six positions. Shorter previews place the action immediately after the final genuine card; empty previews have no synthetic action.
- The action opens the existing full watchlist. Full collections contain no sentinel and retain their global user-selected sort.
- A final `show_all` card suppresses only its own heading duplicate. An ordinary real media card in the same grid position retains its original activation.
- Hero artwork uses `setImage(image, True)` and Kodi's texture cache. No addon-owned artwork cache was introduced.

## RED / GREEN and automated evidence

- Provider RED: three tests failed with the previous 50-card result instead of 24; the empty-preview test already passed. After the provider cap and immutable action implementation, all **26** provider tests passed.
- Renderer/action RED: the final card already occupied the expected native geometry, but the heading duplicate remained visible and no `open_show_more` call occurred. An ordinary 24th real media card passed its control activation test. After the focused fix, all **181** grid/window tests passed.
- Hero RED captured `backdrop-1, False` → `backdrop-2, False` → `backdrop-1, False`. The required A → B → A sequence with `True` passed after the one-line cache change, together with all **181** grid/window tests.
- Full discovery after the independent-review fixes and documentation edits: **1453 tests, OK (skipped=4)**. The logged TMDB/service tracebacks belong to tests of error and cancellation paths; the process returned zero and the suite result was OK.
- Documentation contract after release preparation: **29 tests, OK**. The independent reviewer additionally ran 236 initial focused tests and 233 follow-up focused tests; the follow-up verdict was **Ready to merge: Yes** after all four findings were resolved.
- `git diff --check` returned zero. `python -B scripts/verify_release.py` returned version **2.4.3**, **66 runtime files** and a validated deterministic archive.

## Live Kodi 21.2 / Windows Store evidence

The previously installed addon reported 2.3.4, so deploying only three changed modules would not have been an honest candidate. The addon directory was backed up outside the Kodi profile to `Temp/opencode/watchlist-four-rows-live/backup-installed-2.3.4`. Kodi was stopped, the complete validated candidate archive was deployed, and all **66/66 deployed runtime files** matched the ZIP byte-for-byte. Account settings were not modified.

Temporary native screenshots under `Temp/opencode/watchlist-four-rows-live` are deliberately not committed because they show a private library:

- `01-candidate-home.png`: candidate Nocturne after real restart; launch segment had **0 error lines**.
- `07-show-all-fourth-row.png`: 23 genuine movie cards plus `zobrazit vše ›` in the final fourth-row, sixth-column position; no movie heading duplicate.
- `08-show-all-focused.png`: the same full-size dark native card has the actual white focus outline.
- `09-full-watchlist-after-action.png`: one native Select opens the complete watchlist, displaying content beyond the preview cap with global alphabetical sorting; activation segment had **0 error lines**.

The full-page screenshot also preserves the ordinary heading action for the other full watchlist section. No file was activated, no playback started and no watched/queue/history mutation was requested.

### Independent-review corrections and candidate rerun

The initial candidate review reproduced two important defects: a movie action landed on TV shows, and invalid raw records consumed genuine preview capacity. The initial full-page screenshot corroborated the wrong section. New RED tests then reproduced selected-section `1 != 0`, preview lengths `21 != 24` and paired `[21, 0] != [24, 2]` before the fixes.

The reviewed candidate validates `show_all.media_id`, fills the cap only from genuine cards, aligns metadata to those same valid records and adds real click-through selected-category tests for both categories. It also corrects the stale installation link and short-preview news wording. No initial candidate was published.

The corrected deterministic ZIP has **66 runtime files** and SHA-256 `3aedfdb0eeb377ecf1b0ab7a6ff3753efe2200e5e1c994fad3db0e6ff559ff4c`; all **66/66 deployed files** matched it after restart. `10-reviewed-show-all-focused.png` proves the final movie action position/focus on this corrected source. `11-reviewed-movie-category-restored.png` proves that one Select now enters the alphabetically sorted full collection with focus on a genuine movie inside **Moje filmy**, not **Moje seriály**. Both navigation and activation segments produced **0 error lines**. Final tag/publication must still independently prove source/asset identity.

## Limits

- A → B → A cache enablement and correct distinct image replacement are proven by the native-call regression test. This run did **not** count texture-cache hits, decodes, network requests, residency or frame timings in Kodi.
- Physical-TV CPU/GPU consumption, frame pacing and long-session behavior remain **NOT VERIFIED**. Do not turn cache enablement into a guaranteed TV performance measurement.
- Four-row/short-list adjacency and empty behavior are covered by provider, geometry and WindowXML tests. Only the 23+1 preview and its activation were inspected in this live Kodi session; no separate short-list live fixture was injected.
- Native screenshots remain local and are not release assets. Their presence supports only the enumerated visual/navigation observations, not platform-wide or hardware-wide acceptance.

## Finalization

Publication additionally requires the independent review verdict, committed-source full suite, hosted Python 3.8/3.12 matrix, tag-source rebuild and post-publication public ZIP comparison. These are separate gates, not implied by this candidate/live evidence.
