# No Complete Download for Free Playback Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Reject every unsupported free-playback case with a specific user message instead of ever using complete download as a preparation fallback.

**Architecture:** The existing owned local producer remains the only free-playback transport. It accepts only an adaptive byte reserve strictly smaller than the declared file; unsupported metadata, structure or deficit produces a typed failure. The provider maps that one failure to a dedicated localized notification. No playback is handed off in these cases.

**Tech Stack:** Python 3.8+/Kodi WindowXML, stdlib `unittest`, requests, existing private lease/cancellation/notification lifecycle, GitHub Actions.

**Spec:** `docs/superpowers/specs/2026-12-26-free-playback-no-full-download-design.md`

## Global Constraints

- Never substitute complete-file download for unknown metadata, unsafe structure or a required reserve equal to total size.
- Exact Czech rejection: `Tento soubor nelze s free účtem přehrát`; provide Czech, Slovak and English localization, not the generic playback error.
- Preserve progressive AVI and early-`moov` MP4, continuing producer after a valid handoff, private lease cleanup, Back and VIP behavior.
- Do not move the published `v2.4.1` tag. A release, if requested after acceptance, is a new patch release.
- No new dependency, HTTP listener, Range/account/bandwidth bypass or producer-to-GUI call.

## Review Focus

- Missing `Content-Length`: stop before filesystem creation and never claim a percentage — Task 2 unknown-size test.
- Missing/malformed bitrate: reject before network streaming, not after successful full download — Task 2 metadata tests.
- MKV and MP4 without early `moov`: never hand off or reach declared completion as success — Task 2 structural tests.
- Deficit reaches the total after sparse throughput: stop rather than expose the growing file early or fall back to all bytes — Task 2 sparse test.
- Hosted callback timing: initial `total=None` is valid and a blocked initial callback must not be awaited while blocked — Task 1 fixture tests.
- Dedicated rejection must not be replaced by the generic `30107` notification, and cache must clean without `OpenFile` — Task 3 provider/window test and Task 4 live acceptance.

---

### Task 1: Make hosted progress fixtures deterministic and honest

**Files:**
- Modify: `tests/test_free_playback_progress.py`

**Interfaces:**
- Consumes: existing `FreePlaybackProgress` values and real producer/waiter threads.
- Produces: valid CI synchronization reused by the callback-order test.

- [ ] **Step 1: Encode the two hosted failures without changing runtime**

Accept initial snapshots whose `total_bytes` is `None` only with `required_bytes` and `remaining_seconds` also `None`. In the blocked-callback test, do not wait for `_required_bytes` while `release_initial` is still blocked. Allow the potential older behavior window using `newer_entered.wait(0.1)`, then release initial and finish the fixture.

- [ ] **Step 2: Reproduce the original hosted evidence and verify the fixture suite**

Use failing runs `52005228119` / `52005227527` as RED evidence: an `int <= None` error and a timeout-derived `None != 8192` assertion. Run `python -B -m unittest tests.test_free_playback_progress -v` after the fixture corrections. Expect all current old-policy tests except those deliberately changed for Tasks 2–3 to pass; do not count failures from the new unsupported policy as a fixture problem.

- [ ] **Step 3: Commit fixture correction separately**

`git add -- tests/test_free_playback_progress.py && git commit -m "test: stabilize playback progress fixtures"`

### Task 2: Replace complete-download fallback with typed unsupported failure

**Files:**
- Modify: `yawsp_app/free_playback.py`
- Modify: `yawsp_app/free_playback_progress.py` only if its frozen phase contract needs documentation, not to carry secrets or source data.
- Modify: `tests/test_free_playback.py`
- Modify: `tests/test_free_playback_progress.py`
- Modify: `tests/test_free_playback_readiness.py` only if readiness pure-calculation tests incorrectly describe production fallback.

**Interfaces:**
- Produces: `FreePlaybackUnsupported(FreePlaybackError)` for unsupported free preparation.
- Retains: pure byte-target calculation, immutable progress values, `FreePlaybackCancelled`, lease cleanup and all existing public method signatures.
- Rule: a valid handoff must have `required_bytes < total_bytes`; unknown total/bitrate and MKV are unsupported. MP4 with no early complete `moov` cannot be completed successfully.

- [ ] **Step 1: Turn every complete-download success expectation into a failing unsupported test**

Add focused assertions that `BufferWaiter.error` is `FreePlaybackUnsupported`, `waiter.path` is `None`, and release removes the owned directory. Unknown length must fail before owned-directory creation. Missing/invalid bitrate must reject before the response factory runs. MKV must not hand off at 4096 bytes. Sparse deficit must fail when its target reaches total. The blocked-callback fixture uses a valid finite bitrate and expects `measuring → estimated → ready`, not `full_download`.

Update old tests named `test_missing_bitrate_uses_complete_download_fallback`, `test_missing_content_length_reports_complete_download_fallback`, `test_mkv_waits_for_complete_download_while_avi_uses_prefix_readiness`, sparse/full-download expectations, and MP4 no-`moov` completion expectations. Keep valid AVI/early-`moov` progressive tests as controls.

- [ ] **Step 2: Verify RED per unsupported boundary**

Run each new/changed boundary test before production edits and record its correct failure: missing class or successful handoff rather than the required typed rejection. Then run the whole producer/progress modules to expose any remaining old complete-download acceptance.

- [ ] **Step 3: Implement the earliest bounded rejection for each case**

Introduce the typed exception in `yawsp_app/free_playback.py`. Check known unsupported bitrate/type before starting network. After response metadata, reject unknown total before owned-directory creation. During bounded chunks, reject MKV and any adaptive target reaching total; when MP4 byte readiness arrives without a complete structural `moov`, reject instead of expanding the target. Keep existing validation, cancellation and release behavior. Do not claim unsupported is cancellation.

- [ ] **Step 4: Verify GREEN and real progressive controls**

Run `python -B -m unittest tests.test_free_playback tests.test_free_playback_progress tests.test_free_playback_media tests.test_free_playback_readiness tests.test_downloads tests.test_download_jobs -v`. Expect unsupported assertions green plus real AVI/early-`moov` progressive controls, ownership and failing-stream tests green. Assert no unsupported test reaches declared-length success.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/free_playback.py yawsp_app/free_playback_progress.py tests/test_free_playback.py tests/test_free_playback_progress.py tests/test_free_playback_readiness.py && git commit -m "fix: reject unsupported free playback"`

### Task 3: Show the specific rejection through the existing GUI lane

**Files:**
- Modify: `yawsp_app/netflix_providers.py`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `yawsp_app/nocturne_playback_progress.py`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Modify: `tests/test_netflix_providers.py`
- Modify: `tests/test_netflix_window.py`
- Modify: `tests/test_nocturne_playback_progress.py`
- Modify: `tests/test_resources.py` if required by the actual contract changes.

**Interfaces:**
- Consumes: Task 2 typed `FreePlaybackUnsupported`.
- Produces: provider action status `unsupported_free_playback` mapped to localized notification ID `30490`.
- Removes user-facing temporary `full_download` preparation messaging; it is not a supported phase anymore.

- [ ] **Step 1: Add failing provider and window assertions**

Inject the new typed exception in the provider free path and require exactly `unsupported_free_playback`, with generic `FreePlaybackError` still returning `link_failure`. In the owned window action test deliver that receipt through the GUI notification route and assert one `30490` notification, no generic `30107`, no playback starter and no countdown. Localize ID 30490 as `This file cannot be played with a free account` / `Tento soubor nelze s free účtem přehrát` / the equivalent Slovak sentence.

- [ ] **Step 2: Verify RED**

Run `python -B -m unittest tests.test_netflix_providers tests.test_netflix_window tests.test_nocturne_playback_progress -v`. Expect missing status mapping/message failures.

- [ ] **Step 3: Implement narrow mapping and message removal**

Map only `FreePlaybackUnsupported` before the broad free-playback exception path. Add the new notification branch adjacent to existing playback statuses and remove the now-impossible full-download preparation branch/strings rather than relabeling it as preparation. Keep notification generation off the producer thread.

- [ ] **Step 4: Verify GREEN and adjacent navigation/cancellation suites**

Run `python -B -m unittest tests.test_netflix_providers tests.test_netflix_window tests.test_netflix_webshare tests.test_nocturne_playback_progress tests.test_resources tests.test_nocturne_operation_coordinator tests.test_nocturne_remote_router -v`. Expect PASS.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/netflix_providers.py yawsp_app/netflix_window.py yawsp_app/nocturne_playback_progress.py resources/language tests/test_netflix_providers.py tests/test_netflix_window.py tests/test_nocturne_playback_progress.py tests/test_resources.py && git commit -m "fix: explain unsupported free playback"`

### Task 4: Live acceptance, whole-branch review and new release candidate

**Files:**
- Modify: `addon.xml`, `README.md`, `TECHNICAL.md`, `tests/test_documentation.py` for the next patch release only after behavior acceptance.
- Add a bounded verification report under `docs/verification/` with the actual release evidence.
- Do not rewrite the earlier report as if `v2.4.1` had behaved differently; clearly supersede it.

**Interfaces:**
- Consumes: Tasks 1–3 accepted implementation.
- Produces: verified new patch release candidate; tag/publish only by explicit continuation of the user's current release request.

- [ ] **Step 1: Run full automated suite and hosted CI**

Run `python -B -m unittest discover -s tests`, `git diff --check`, and `python -B scripts/verify_release.py`. Push main only after the merged candidate passes locally; inspect completed Python 3.8 and 3.12 GitHub jobs with `gh run view --log-failed` on any failure.

- [ ] **Step 2: Live-check supported and rejected cases without entire downloads**

Deploy only changed runtime files over a separate backup. Confirm the exact rejection on MKV and MP4 lacking early `moov`, with no `OpenFile` and owned-cache cleanup. Use `Sample.avi` as a progressive control; continue to verify real image/audio and download during playback. Do not choose a huge unsupported file and claim absence of full data based on merely cancelling early; inspect the producer path/terminal receipt first.

- [ ] **Step 3: Review whole branch and update release material for a new patch version**

Get one read-only independent review. RED-update the release documentation version expectations, bump the patch version from 2.4.1, then update badge/current release links and describe rejection rather than full-download fallback. Keep historical evidence accurately labelled. Repeat the complete test suite on merged main and commit only validated release preparation material.

- [ ] **Step 4: Build and verify the exact target**

Run the full suite on main including `version/readme/install` checks, run `verify_release` to a fresh external directory, and verify archive CRC/safe members/every source byte. Keep `v2.4.1` untouched. Publish only the new annotated tag targeting the validated main commit with ordinary-user release notes and the verified ZIP.

- [ ] **Step 5: Verify published evidence**

Use `gh release view`, `git ls-remote origin refs/heads/main "refs/tags/<new-tag>^{}"`, and `gh release download`. Require release Latest, remote main/tag dereferencing to the intended commit, uploaded exact ZIP, and matching local/downloaded SHA-256. Preserve unrelated untracked archives and planning files; do not force-remove the worktree.
