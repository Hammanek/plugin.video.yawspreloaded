# Audit Zero Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Remediate all 20 audit findings against `1f50cb2` and obtain a fresh independent zero-actionable-findings audit of the final candidate.

**Architecture:** Six sequential independently reviewed changes along existing trust boundaries. Reuse existing atomic cache, protocol, OS/process locks, native worker/read invalidation, and error types; no generic rewrite, dependency, privacy setting or release without separate integration choice.

**Tech Stack:** Python 3.8+, stdlib unittest, real temporary directories/threads/authorized subprocesses, deterministic HTTP doubles, current GitHub Actions YAML/process primitives.

**Spec:** [Audit zero remediation design](../specs/2027-01-02-audit-zero-remediation-design.md), whose numbered mapping and required scenarios are binding.

## Global Constraints

- Preserve Kodi 21.2, Python 3.8+, public plugin/data protocols, current local identity and old release assets. No version bump/tag/publish as part of remediation.
- Use synthetic authentication/media only. No real profiles, secret logs, live HTTP, migration or destructive file operations. Authorized temporary files and child processes only.
- Hold network and long scans only in existing worker threads; thread locks are not process locks. Preserve single-writer TMDB semantics. Never cancel active HTTP or waiterless background work under the guise of UI cancellation.
- Every behavior change has RED evidence before implementation except a correct-behavior characterization for #16. Every task validates connected regressions and gets independent spec and quality verdicts.
- Final acceptance is fresh full unittest, verifier, `git diff --check`, independent spec/quality review and a re-audit of the final candidate with **zero actionable findings**. External live behavior is not inferred from that result.

## Review Focus

- Cross-origin redirects and changed auth/current-token ownership: a redirect or stale response must not expose credentials or erase a replacement; Task 1 tests both.
- Competing acquisition/commit interleavings: burst cancel, owner death, close during commit and duplicate scan must have bounded and recoverable behavior; Tasks 2–4 tests explicitly separate thread and process locks.
- Domain value versus transport outcome: trailer/show error recovery and download commit must not misreport domain state; Task 2 tests subsequent HTTP attempts and terminal files.
- Input bytes/declared sizes: stream caps and page limits must not reject valid payloads or consume excess bytes; Task 1 includes headers and chunked streams.
- Native/API contracts and changed signatures: preserve actual TMDB Kodi object wrappers, mock call shapes, plugin body behavior and current query sorting; Tasks 1–5 run connected tests, not minimal mocked asserts.

---

### Task 1: Webshare and bounded network inputs (#1–3, #10–12)

**Files:**
- Modify `yawsp_app/netflix_providers.py`, `webshare.py`, `webshare_ui.py`, `downloads.py`, `tmdb.py`.
- Tests: corresponding `tests/test_netflix_providers.py`, `test_webshare.py`, `test_webshare_ui.py`, `test_downloads.py`, `test_tmdb.py`.

**Interfaces:** Preserve `WebshareClient.get_link` output for valid links, settings schema, download receipts and TMDB/HTTP call contracts. Free response redirect handling must close intermediate responses; no header/token values in new errors or logs.

- [ ] Write and observe RED: cross-origin `wst` absence and allowed same-origin redirect; late old validation preserves a replacement token; `https://cdn.invalid/video?error=denied` does not produce free/direct `ResolvedPlayback` or player handoff.
- [ ] Implement explicit bounded redirect forwarding and a shared-client auth/revalidate lock plus stale-token ownership check. Reject the exact legacy `?error=` sentinel in both provider branches while preserving legacy mappings. Run focused GREEN and relevant auth/network suites.
- [ ] Write/observe RED for `Retry-After: 3600` and a far HTTP date, an overlong download chunk, Classic `limit > 500`, and large/chunked Webshare XML. Required assert: at most 30s wait, excess bytes never written, provider respects 500, over-cap body never reaches parser. Choose/document a 4 MiB Webshare body ceiling after checking existing fixture sizes; do not change payloads.
- [ ] Implement minimal caps with proper response closes and optional-use call compatibility. Valid exact responses, short reads, normal redirects/page sizes and missing headers must remain supported. Run same suites plus networks integration tests then commit `fix: harden webshare and network boundaries` after task review.

### Task 2: Domain outcomes, commit points and real OS contracts (#4–5, #16–17)

**Files:**
- Modify `yawsp_app/tmdb_service_worker.py`, `download_jobs.py`.
- Tests: `test_tmdb_service_worker.py`, `test_tmdb_service_store.py`, `test_tmdb_service_client.py`, `test_download_jobs.py`, and real-runtime download coverage in `test_downloads.py` or existing focused test owned by that boundary.

**Interfaces:** Preserve protocol “succeeded” values for valid trailer/not-found/show values and `DownloadReceipt` identity. Only invalid domain completion and post-commit close handling change. Retry remains bounded by existing rules; no extra background attempt.

- [ ] Add RED showing invalid latest trailer and `succeeded=False` show stored successful and then joined by later interactive identical request. Use existing client/store worker fixtures. Map the final invalid domain value to the existing failed terminal, not a new datagram. Repeat request must allocate a new job and execute a subsequent HTTP call. Preserve valid/empty metadata handling.
- [ ] Add RED at post-promotion close: receipt and file exist, but close/abort must not relabel committed `succeeded` cancellation. Use actual `DownloadReceipt` as the commit boundary; retain cancellation for precommit/generic operations.
- [ ] Add a production-behavior test using `runtime.LocalFileOps` with destination introduced after final absence check. Assert existing bytes untouched and no `.part-*`; current fail-if-exists implementation may pass immediately, which is characterization not RED.
- [ ] Add a real disposable cross-process OS lock test that cannot be satisfied by `_PROCESS_LOCKS`. Second lease acquire must fail while owner holds and succeed after release; identity transactions exclude each other. On Windows use `sys.executable` and bounded gates real temporary profile; POSIX coverage must remain separate and honest. Do not touch production storing logic to make the test pass. Run connected suites and real local contract child, then commit `fix: preserve service outcomes and download commits` after task review.

### Task 3: Local state ownership and active free buffer (#6–7, #20)

**Files:**
- Modify `yawsp_app/local_library.py`, `free_playback.py`, `webshare_operations.py`.
- Tests: relevant existing `test_local_library.py`, `test_free_playback.py`, `test_webshare_operations.py`.

**Interfaces:** Keep row/card/SMB IDs and save fallback semantics except failing stale writes. Reuse `_new_lock(path)` and `_process_lock(path)` already available internally rather than constructing a new lock framework. Cross-process leases release during final buffer cleanup/death; lock acquisition must not block GUI.

- [ ] RED: two independent LocalLibraryService owners; A loads old document, B persists a newer complete state, A finishing must not replace it with stale snapshot. Acquire profile-local lock around the whole existing scan/load/commit operation in the existing worker thread and reload in lock. No cross-process merge that can delete unrelated sources; document preserve-cache/fresh-source tradeoff before coding. Handle save false instead of reporting a safe commit.
- [ ] RED: cache A holds live buffer; B `cleanup_stale(max_age_seconds=0)` must preserve marker and media; after release collection is allowed. Use actual file/filesystem primitives and independent cache instances. For both phases preserve UUID marker validation, unknown-file safety, closed response/output correctness and single active buffer per cache.
- [ ] Implement a per-buffer lock backed by the profile-local primitives, acquired alongside valid marker creation and kept until handle closure, then released before owned directory removal so Windows can unlink. Cleaner must nonblocking acquire locks and verify owner marker before deletion. Since the CRT/Windows deletion race is precise, read all related marker/create/remove code before changing it. No busy wait or process PID text guard.
- [ ] RED: two SearchHistoryStore processes with both initial `[A]` must retain both additions and not resurrect removed A, not merely two thread doubles. Guard complete load/mutate/save with shared profile lock and reload inside its critical section; hold no network work. Add hard-exit lease recovery for the free buffer and process-level cross-owner coverage for local state where available; unsupported lock fails skip-cleanup or fails the save safely. Run full connected suites plus real two-instance cases; commit `fix: protect local state and active playback buffers` after review.

### Task 4: UI cancellation, queue locality and return diagnostics (#13–14, #18–19)

**Files:**
- Modify `yawsp_app/tmdb_service_client.py` / `tmdb_service_store.py` only where last-waiter transition belongs; `nocturne_playback.py`, `netflix_window.py`.
- Tests: existing client/store/worker tests as appropriate plus `test_nocturne_playback.py`, `test_netflix_window.py`.

**Interfaces:** Preserve original active/read lifecycle and the service protocol for all terminal states. Only the cancellation of still-unclaimed/background-free waiterless interactive jobs is new; active calls and prefetch are unaffected. `_detail_source_key` follows the saved presentation.

- [ ] RED: predecessor blocks claimed work; last waiter on multiple queued requests disappears. Removing the last waiter uses existing terminal protocol to cancel only eligible unclaimed ones, with cancellation/claim safe race/reconcile. They never trigger HTTP; active and waiterless background continue. Implement smallest last-waiter transition, no new scheduler.
- [ ] RED: files-origin queue/dequeue should preserve cards, query, offset/paging and focus and update CTA without a subsequent search or redundant revalidation. Only `_show_webshare_results` for that path is replaced, other origins remain fresh. Avoid changing queue/history behavior or double UI callbacks.
- [ ] RED: a starter raises `RuntimeError`; assert single attempt, one clean sanitized exception record and no restore loop. Back restores source for Shows and Watchlist. Implement existing logger with static text and assign saved source beside `detail_origin`. Run all UI/service connected suites, commit `fix: cancel obsolete ui work and preserve navigation` after review.

### Task 5: Scoped genre lookup (#15)

**Files:** `yawsp_app/local_library.py`, `yawsp_app/tmdb.py` only if existing genre API requires it, `tests/test_local_library.py`.

**Interfaces:** Public genre/cache/watchlist behavior unchanged. Reuse existing maps/errors per single `open_library` operation; do not introduce TTL or persistent caching.

- [ ] RED: 500 movie/show entries cause repeated disk `.get()` calls while returning correct labels. Assert bounded one read per needed media kind and unchanged fixture cards, including missing/corrupt genre file behavior.
- [ ] Compute maps once per open operation and pass to private card creation helpers without unnecessary abstractions. Do not bypass service/genre initialization or alter language/rescan semantics. Verify connected tests plus Task 3 local ownership still passes, commit `perf: reuse local genre maps during presentation` after review.

### Task 6: Trusted publication and full re-audit (#8–9)

**Files:** `.github/workflows/kodi-repository.yml`, `scripts/verify_release.py`, `tests/test_release_verification.py`, `tests/test_documentation.py`; create sanitized verification note in `docs/verification/2027-01-02-audit-zero-remediation.md`.

**Interfaces:** Release source_root remains detached and full archive bytes checked exactly. Current checkout tooling imports verifier; old tags are data. Release publications/paths preserve existing non-partial and immutability properties.

- [ ] RED on workflow static/process contract: it must not insert `RELEASE/scripts` into import path. Use current `$SOURCE/scripts` with `verify_release(source_root=RELEASE)` and preserve archive `cmp` and token checks. Test `:stream` in source and archive members before output/action.
- [ ] Implement same-path-segment colon rejection in source/archive verification, reusing error category/logging rules. Run focused documentation, release and repository tests.
- [ ] Commit exact release-tooling changes after scoped review. Then run full `python -B -m unittest discover -s tests`, `python -B scripts/verify_release.py`, `git diff --check`, and record exact actual outputs, platform/skips and not-run live bounds in the verification note. No fake final failures or version bump.
- [ ] Obtain independent final whole-branch review, then repeat targeted independent audit of all six original scopes against final head and explicitly map all original 20 identifiers to fixed/test evidence. Every new actionable finding goes RED/GREEN with scoped review, then rerun audit as needed. No “zero” until reviewers and linked commands return result supporting it.
