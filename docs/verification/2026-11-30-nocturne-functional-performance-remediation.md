# Nocturne functional + performance remediation verification

**Status:** implementation and whole-range review complete; review adjudication below
**Base:** `2fb09de`
**Implementation range:** `2ffeebc..59eaa9b` (9 commits)
**Environment:** Windows 11 (`Windows-11-10.0.26300-SP0`), CPython 3.12.10

## Evidence boundaries

- Offline standard-library tests and controlled in-process fakes were run. **No Kodi/native GUI, real account, network, Webshare mutation, media playback or archive deployment was run during this remediation.**
- Reported changes in counts are measured with production code and test doubles. They do **not** prove native frame rate, texture cost, UI latency, P95/P99 or a percentage speedup. Those remain **not measured**.
- Existing fake Kodi controls and real service adapters prove owner-thread/event behavior at the model boundary, not the order of actual Kodi native callbacks.
- The resolved private stream fixture uses `https://cdn.invalid/resolved.mkv`; no real token or destination appears in this document.
- Native acceptance still requires separately authorized real playback, Stop, natural EOF, shutdown, mouse→keyboard and actual transport-failure/Retry checks. None is inferred from this offline suite.

## Automated verification

Final command at `59eaa9b`:

```text
python -B -m unittest discover -s tests -q
Ran 1179 tests in 251.311s
OK (skipped=3)
```

The 3 skips are the suite's existing expected platform skips. Expected negative fake-service logs are not test failures.

Notable focused gates:

- Playback/home after terminal repair: 36 tests OK; later complete Home restores 377 relevant tests OK.
- Mixed native input: 336 relevant tests OK.
- Native grid/presentation: 355 tests OK.
- Async actions/private handoff and providers/Home/coordinator: 427 tests OK after final review remediation.
- Retention: 382 relevant tests OK.
- Stale retirement: 383 relevant tests OK.
- Final wakeup/presentation/home batch: 409 tests OK.
- `tests.test_netflix_providers tests.test_netflix_home tests.test_nocturne_actions`: 46 tests OK after the initial async integration; the later superset of 427 is authoritative for the final action changes.

Earlier invalid/failing evidence retained rather than hidden:

- Task 3 once produced a cold-source timing failure in `test_visible_cold_grid_sources_are_requested_once_for_renders_and_wheel`; five isolated reruns and the next 377-test gate passed. The final 1179-test suite passed.
- Task 4 full run once timed out in unrelated `RealStoreTests.test_close_during_blocked_terminal_read_maps_detach_race_to_abort`; its isolated rerun passed and both later complete suites passed.
- Task 8 initially joined only the original two worker generation threads, making `newest` readiness nondeterministic. The test fixture was corrected to join every generation; production code was not changed to hide this fixture race. Final focused and complete suites passed.
- An early async test blocked all `onFocus`, including the notification control, so the fake never delivered the worker outcome. It was corrected to direct model/drain orchestration. An `Outcome` constructor omission (`terminal_identity`) also caused a real `WORKER_ERROR=TypeError` during development and was fixed before relevant gates.
- The final Kodi/native mixed-input and natural-EOF evidence is intentionally absent; no earlier native success is relabeled as proof of this new HEAD.

## Functional fixes

| Audit item | Implementation | Regression evidence |
|---|---|---|
| F-01 first ended cause overwritten | First `waiting→restore` cause is captured under the condition lock; only first `ended` schedules the extra native 0.5 pump. | `ended→stopped/error` gives `[0.1,0.5]`; `stopped→ended` gives `[0.1]`. Both failing before the fix and passing after. |
| F-02 abort during extra ended pump | Native abort during the 0.5 pump returns `exit` directly. | Before: `restore`; after: `exit`. `netflix_home` has no replacement window and one published exit for exit outcomes. |
| F-03 synchronous started→ended | Native wait reference is initialized before starting playback. | Before: `exit` from an uninitialized local; after: `restore`. |
| F-04 stale file marker swallowing CTA Enter | Deferred file-grid→CTA marker cannot suppress the new CTA; other native click/SELECT pairs retain their established suppression. | Mouse-open-file then one CTA Enter resolves/closes exactly once; keyboard/native duplicate regressions still pass. |

A global same-focus deduplication experiment was rejected by an existing detail→seasons regression. The accepted fix is deliberately narrower so it does not unexpectedly open episodes or start unrelated playback.

## Performance evidence

### P1/P2 — presentation and native slots

The controlled Home fixture isolates source-driven transactions (ordinary fake `onFocus` callbacks are excluded):

| Metric | Before | After |
|---|---:|---:|
| Home start + explicit completion renders | 6 | 2 |
| Grid geometry builds on two unchanged renders | 2 | 0 |
| Small one-file render native setters, second unchanged render | 477 | 0 |

The renderer now stages the final desired value for each bounded native slot and commits only changes. Stale hidden states are still computed for every slot, first render is committed, changed content replaces it, and a failed setter is not marked committed and is retried. Maximum native pools remain 36 card + 12 file slots. No Timer, second viewport or new media-state polling is present.

**Decision limit:** grid-focus snapshot restore uses one explicit render; non-grid restore retains a second post-focus render. Removing it broke the existing exact offset (`137`) regression. This is retained correctness work, not a claim that every restore is one render.

### P3 — detached payload copies

For one current 500-card delivery, an instrumented `_clone` counted:

| Metric | Before | After |
|---|---:|---:|
| Total newly cloned `Card` instances | 1500 | 1000 |
| Clones on GUI thread | 1000 | 500 |

Worker/provider detachment, independent delivered payloads, historical retained values and defensive `presented_history` reads are all asserted. This removes cloning/allocation work; user-visible delivery latency was not measured.

### P4 — accepted async actions

Play, queue/history mutations and watched mutation now use the existing bounded coordinator. The blocked fake provider regression proves:

- resolution executes on a worker, not the GUI thread;
- conflicting Play→Play and Play→Queue produce no second provider call or mutation;
- conflicting B cannot invalidate accepted A before rejection;
- no close/playback happens while the fake response is blocked;
- an accepted current Play closes once after release and builds its `ListItem` on GUI;
- invocation snapshot retains focus `1005`, never notification control `59999`;
- public history includes only non-sensitive `ActionReceipt`, not the resolved URL or Cookie;
- private `ResolvedPlayback` is held by a single-use handoff, with stale/duplicate/close discard behavior and no native `ListItem` in the worker.

An independent targeted review found the Play→Queue invalidation gap. Its regression failed before the guard was moved ahead of read invalidation (`closed_by_kodi=0` vs required 1), and passed afterward. Remote endpoint counts are preserved by the same underlying provider operations; **real HTTP and account effects were not run**.

### P5/P6/P7 — retention, reads and notifications

| Scenario | Before | After |
|---|---|---|
| 128 sequential presented operations: diagnostic entries | 128 | 32 |
| Same: completed `Thread` objects in live roster | 128 | 0 |
| Same: replay-protection `_seen_keys` | 128 | 128 (unchanged intentionally) |
| Two current outcomes complete before one drain: wakeups | 2 | 1 |
| That drain: current outcomes | 2 | 2 (unchanged behavior) |

Close joins/timeout semantics, blocked-worker evidence and defensive history reads remain. Completed workers are reaped only after inactivity/terminal population removal.

`retire_stale_reads()` fences old reads and clears their presentation owners. A queued stale operation does not call its provider. Blocked active A/B finish under their existing lifecycle limits; only `newest` is presented. Accepted Play/mutation/watched actions are explicitly excluded from this read retirement. Noncooperative I/O is never declared interrupted.

Reaping required one diagnostic test update: it now captures the ACK worker before drain and compares identity with that captured object, instead of requiring a completed object to remain in the roster. It also asserts its removal afterward.

## CPU grid-geometry guard — not a GUI benchmark

Final offline run, 500 synthetic file items, same pure geometry operations as the audit:

| Operation | Samples | Median | Min–max |
|---|---:|---:|---:|
| `build_grid_document()` | 31 | 0.8678 ms | 0.7834–6.5530 ms |
| `visible_blocks(offset=17000)` | 101 | 0.2614 ms | 0.2272–2.4692 ms |
| `scroll_to_target()` to last item | 101 | 0.0683 ms | 0.0582–69.7681 ms |

The corresponding audit medians were 0.5823/0.1846/0.0578 ms. These runs on a shared Windows desktop have material outliers and are **not an improvement claim**; pure geometry was not established as the original native UI bottleneck. No timing pass/fail gate is asserted. Kodi drawing, texture/cache behavior, actual network and real N distribution are not covered.

## Whole-range review adjudication

A fresh read-only reviewer inspected the complete 9-commit diff and found no Critical issue. It found no defect in terminal causes, geometry/native state caches, private Play handoff, retention or wakeup locking. Actual Kodi, network and full-suite execution were not repeated by the reviewer.

### Important finding — ruled against, with a remaining native boundary

The reviewer noted that raw file `onClick → SELECT` activates the deferred CTA and starts Play. That is the exact mixed-input behavior required by the approved spec: after deferred detail focus moves to CTA, an old file-grid marker **must not** suppress the new CTA. It is also the regression repaired for audit item F-04 (`mouse onClick(file)` followed by a new CTA Enter).

At the model boundary, the reviewer's proposed paired event and the legitimate later Enter are the same `onClick → onAction(SELECT)` sequence with no provenance or timing distinction. Suppressing that sequence again would reintroduce F-04 and contradict the explicit CTA sentence in the spec. Actual Kodi click/SELECT provenance is **NOT VERIFIABLE FROM REPOSITORY** and was not natively measured. The code therefore stays as approved; no claim is made that every physical/native mixed-input ordering is proven.

### Minor findings — deferred by the execution policy

Two additional tests/refinements remain unimplemented:

1. the Webshare test fake still allocates its fake `ListItem` in a worker; **production does not** and the real provider→`ResolvedPlayback`→GUI boundary was inspected;
2. additional deterministic regressions for late close/replacement/replay and exactly-after-snapshot wakeups were not added. These are test-coverage extensions, not newly demonstrated production defects; the existing locking and close code were reviewed statically.

These deferred items must not be represented as completed test coverage. They do not alter the actual passing 1179-test result or the explicitly missing native acceptance.

## Commits

1. `2ffeebc` — deterministic first terminal cause and abort.
2. `b4b2620` — file-deferred native SELECT scope.
3. `8997d3c` — presentation transactions and geometry reuse.
4. `9c43e71` — semantic native setter reconciliation.
5. `dd67482` — one GUI payload copy instead of two.
6. `526d2ec` — off-GUI accepted Webshare actions/private handoff.
7. `945ec9d` — bounded completed-worker/diagnostic retention.
8. `b195e74` — cooperative stale-read retirement.
9. `59eaa9b` — wakeup coalescing.

No GitHub push, tag, release, real installation archive rebuild or protected `2026-11-26-netflix-alternative-ui*.md` change was performed by these commits. Pre-existing modified/untracked user documents and ZIPs remain outside them.
