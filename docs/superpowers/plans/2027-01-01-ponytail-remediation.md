# Ponytail Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Resolve every actionable finding from the ponytail audit, then rerun it until zero actionable findings remain while preserving the addon's ordinary behavior.

**Architecture:** Fix the owning producer/consumer contract instead of duplicating guards in individual screens. Reuse existing immutable media records, service dedup keys, lifecycle hooks, native file helpers and tests. Large collections cross the coordinator as explicit bounded Rail fragments and are combined by stable rail identity on the GUI path.

**Tech Stack:** Python 3.8+, stdlib `unittest`, Kodi requests/VFS interfaces, existing JSON/service stores. No new dependency.

**Spec:** [Ponytail remediation design](../specs/2027-01-01-ponytail-remediation-design.md); original 15-item ponytail report is the approved issue inventory in the conversation.

## Global Constraints
- Never persist or print actual credentials from this checkout or fixture that looks like one. Synthetic capability/userinfo must remain clearly fake.
- Preserve authentication protocols, current Card/Intent identities, direct SMB playback and current external API signatures.
- Do not raise collection caps without chunking, silently truncate collections, add a Webshare fallback or introduce a new timer/worker.
- Do not change public version metadata for this remediation-only task; releases remain outside this goal unless separately requested.
- Each task follows RED → GREEN and ends with a committed, independently testable fix. Follow-up audit findings require a new RED cycle, not verbal dismissal.

## Review Focus
- Account A→B, legacy token without binding and password-only change — Task 1 exact credential-generation tests.
- Existing local destination, existing VFS destination, interrupted transfer and errors containing URLs/userinfo — Task 1 preservation/log tests.
- 0, 512, 513 and 1,000-card rails, nested tuple payload/graph pressure and out-of-order terminal delivery — Task 3 transport tests.
- First/second forced refresh and the same failed interactive request retried — Task 4 protocol/store tests with exact engine call counts.
- Complete versus incomplete scans, cancelled playback action versus read context, abort during idle wait — Task 5 lifecycle tests.
- Disk-full/serialization failure with old history bytes intact; malformed mixed-type history objects in both UI modes — Task 6 store/UI tests.

---

### Task 1: Bind Webshare tokens to the current account and secure downloads/logs
**Files:** Modify `yawsp_app/webshare.py`, `yawsp_app/webshare_ui.py`, `yawsp_app/download_jobs.py`, `yawsp_app/downloads.py` and focused small shared logging source if one already fits. Tests: `tests/test_webshare.py`, `tests/test_webshare_ui.py`, `tests/test_download_jobs.py`, `tests/test_downloads.py`.
**Interfaces:** `WebshareClient.revalidate()` preserves its token/None contract. A separate non-secret username digest setting invalidates legacy/mismatched tokens at the next revalidation. `stream_download` predicts `FileExistsError` when a destination already exists and never alters it; public `DownloadReceipt` shape is unchanged.

- [ ] Write failing tests: A's valid token is rejected after username B; login persists the new binding; current binding reuses the token; legacy unbound token is cleared. Assert requests/settings contain no actual secrets.
- [ ] Write failing download tests: an existing local destination raises before bytes are replaced, interrupted new downloads leave no partial file, and error formatting for a fake signed URL and an `smb://user:password@host/share` destination contains neither userinfo nor query in manager or operation logs.
- [ ] Run focused tests and observe cross-account reuse, overwrite and exposed error/path failures.
- [ ] Implement a SHA-256 binding to `wsuser` (not token username in clear), clear before login on mismatch/missing legacy binding, and set it only after successful login. Preserve VIP validation and no early `_reject_login` secrets.
- [ ] Implement central safe transport-error formatting for URLs/userinfo and use it for Requests exception chains and VFS job identifiers. Use typed labels without raw paths for the second log.
- [ ] Replace unconditional final overwrite with fail-if-exists promotion using the existing file_ops abstraction and local exclusive semantics; do not rely only on a check-then-act race. Preserve temp/download cleanup and no new option unless needed for VFS atomic behavior.
- [ ] Rerun focused modules, update pre-existing tests only where they encoded destructive behavior, then commit `fix: bind webshare downloads to account and preserve files`.

### Task 2: Parse pending lifecycle grammar and package only tracked clean bytes
**Files:** `yawsp_app/netflix_launcher.py`, `scripts/verify_release.py`; tests `tests/test_netflix_launcher.py`, `tests/test_release_verification.py`.
**Interfaces:** `next_lifecycle_action(value, now_ms)` handles both old `pending:<timestamp>` and written `pending:<timestamp>:<activation_id>`. Release refuses tracked index/worktree changes and uses the same clean HEAD for selection and bytes.

- [ ] Add failing round-trip test: build real pending value, feed it to `next_lifecycle_action` before and after `PENDING_TIMEOUT_MS`, assert wait/launch and second builder leaves it unchanged.
- [ ] Add failing temporary-repository tests: modify a tracked runtime file and stage a new runtime file; `verify_release` must reject before archive creation. Existing valid clean release fixture remains green.
- [ ] Run focused tests to observe consume/clear and dirty archive success.
- [ ] Parse timestamp with a bounded `split(':', 2)` while preserving old-format compatibility and activation ID validation elsewhere. Reject negative/malformed times exactly as before.
- [ ] At release verification, inspect tracked index/worktree status and fail with a safe generic message when changes exist. Include a test proving ignored/untracked artifacts are not selected and tests state precisely what is allowed.
- [ ] Run both modules and commit `fix: align pending state and clean release sources`.

### Task 3: Deliver large collections without collection-shaped failure
**Files:** `yawsp_app/nocturne_operation_coordinator.py`, GUI owner `yawsp_app/netflix_window.py` only where fragment merging belongs, `tests/test_nocturne_operation_coordinator.py`, focused `tests/test_netflix_window.py`.
**Interfaces:** preserve `Outcome.payload_or_symbolic_failure` for normal payloads. Introduce a frozen fragment record discriminated by a private coordinator type, carrying `rail_key`, `offset`, ordered cards and final/title/status/error fields. Limit fragment graph <= existing per-fragment threshold; complete Rails are delivered with all cards in original order.

- [ ] Add failing tests for 513 and 1,000-card Rails proving current `unsupported` behavior. Also test multiple rails, zero cards, error/status fields and no truncation or duplicate card IDs.
- [ ] Implement fragment production before `_valid_payload`, bounded cloning per fragment and GUI-only stable identity reconciliation. Keep old outcomes for <512 and non-Rail operations; no remote calls to fetch missing chunks and no raising limits for nested graph fields.
- [ ] Ensure cancellation/terminal ordering cannot leave a partial Rail displayed as content and that uploader's non-media metadata is not fragmented. End-of-fragment must merge atomically per presentation registration.
- [ ] Run coordinator and window suites; prove complete 1,000-card output, regenerable retries, existing <512 cases and payload adversarial tests.
- [ ] Commit `fix: deliver large nocturne collections in bounded fragments`.

### Task 4: Admit fresh forced and failed interactive service work
**Files:** `yawsp_app/tmdb_service_store.py`, protocol-specific policy helper in same file if necessary; tests `tests/test_tmdb_service_store.py`, `tests/test_tmdb_service_client.py`, `tests/test_netflix_providers.py`.
**Interfaces:** `_collision(document, key, request=None, interactive=False)` or a clearer policy preserves ordinary same-key-background/success joins. `watchlist.refresh` force true, state-changing `watchlist.watched`, and failed interactive terminals admit a new job; completed cacheable read-only requests still deduplicate.

- [ ] Write failing end-to-end tests where second forced refresh calls engine twice and identical failed season request followed by Retry receives a new job and executes again. Non-forced successful and nonterminal collision behavior remains identical.
- [ ] Run the tests and observe joined retained terminals.
- [ ] Pass request/authorization context into collision admission to distinguish forced/mutating/failed-interactive cases; do not change public dedup-key bytes or ACK retention accounting.
- [ ] Run store/client/provider/service regression suites and commit `fix: retry forced and failed interactive tmdb jobs`.

### Task 5: Remove stale catalog/cancellation state and idle polling work
**Files:** `yawsp_app/local_library.py`, `yawsp_app/netflix_window.py`, `yawsp_app/tmdb_service_worker.py`; tests `tests/test_local_library.py`, `tests/test_netflix_window.py`, `tests/test_tmdb_service_worker.py`.
**Interfaces:** cancelled read cleanup distinguishes `_ACTION_KINDS` from ordinary reads. A completed scan removes every stale file; an incomplete scan retains conservative unreadable-branch behavior. Empty polling backs off towards a chosen bounded 500 ms delay and resets immediately after `worked`.

- [ ] Add failing two-scan deletion test for a parent removed entirely and full result; playback for the old ID is then rejected. Incomplete scan remains preserved.
- [ ] Add failing cancel-before-completion memory test: `retire_stale_reads` with cleanup-only outcomes still removes ordinary read contexts but not the single action context required to release playback resources.
- [ ] Add failing idle-clock test proving repeated no-work does not transact every 50 ms and work resets to immediate drain without delaying abort.
- [ ] Apply full/partial scan distinction at catalog producer; remove cancelled read contexts when invalidating and preserve current action context. Implement abort-aware `wait_for_abort` and `time.sleep` backoff directly in `run_until_abort`, no worker/timer/service addition.
- [ ] Run local library/window/service suites and commit `fix: bound stale reads and idle service work`.

### Task 6: Make history safe and redact dependency debug records
**Files:** `yawsp_app/webshare_operations.py`, `yawsp_app/webshare_ui.py` only if duplicate filter removal is appropriate, TMDB/logging composition in `yawsp_app/tmdb.py` plus existing common safe-text helper, `scripts/kodi_live_harness.py`; tests `tests/test_webshare_operations.py`, `tests/test_webshare_ui.py`, `tests/test_tmdb.py`, a focused `tests/test_kodi_live_harness.py` if mocking is stdlib-only.
**Interfaces:** `SearchHistoryStore.load()` returns only non-empty strings for both UIs. `_save()` returns False with old bytes preserved on injected I/O/serialization failures. Dependency log records containing this process's TMDB secrets are sanitized without changing outbound query values.

- [ ] Add failing mixed JSON list, history invalid JSON, injected write/flush failure tests asserting both Classic and Nocturne accepted values and byte-for-byte old-file retention.
- [ ] Write failing debug record tests with synthetic API/session values in URL plus formatter check; validate the pure adapter without root handlers/tests leak. Do not read actual environment log secrets.
- [ ] Write failing harness exception-after-acquisition tests asserting all acquired handles released exactly once and fallback executes once.
- [ ] Add target JSON history filtering, encode before write, same-dir temp+flush/fsync+replace with cleanup; retain ordinary history ordering/limits and existing APIs. Use `tempfile` already in stdlib.
- [ ] Add narrowly scoped logging redaction for existing authenticated kwargs/query values in dependency boundary or logger adapter, testable without logging any actual configured key.
- [ ] Use `finally` around PrintWindow handle cleanup; keep selection and photo fallback behavior.
- [ ] Run focused modules and commit `fix: preserve history and sanitize diagnostic output`.

### Task 7: Remove confirmed dead code, review and finish with zero findings
**Files:** `yawsp_app/netflix_window.py` duplicate return only; `yawsp_app/webshare_ui.py` unused helper/alias; docs relevant only to modified contracts; full tests and ponytail audit no code changes from audit agents.
- [ ] Confirm no caller of the duplicate return/helper via full grep including tests and dynamic refs; delete exactly these four production lines.
- [ ] Update TECHNICAL contracts where durable behavior changes (complete collection delivery, download non-overwrite, token binding, safe HEAD packaging, history durability); increment documentation test expectations only to new behavior and verify RED first if currently pinned destructive behavior.
- [ ] Run `python -B -m unittest discover -s tests` and `python -B scripts/verify_release.py`; read actual counts and exit codes, then `git diff --check`. Failures get new regression fixes before audit.
- [ ] Commit `refactor: remove dead code and document durable contracts`.
- [ ] Dispatch one fresh whole-diff reviewer and independent read-only ponytail audit across changed and related contracts. Resolve actionable findings using new RED cycles and rerun affected/full suites.
- [ ] Repeat ponytail audit only after resolving findings. Finish only with zero actionable static findings, working tree clean apart from authorized ignored artifacts, and explicit list of any unverified live integrations or independent new risks. No unsupported claim that Android, TMDB, Webshare or all VFS implementations are live-clean.
