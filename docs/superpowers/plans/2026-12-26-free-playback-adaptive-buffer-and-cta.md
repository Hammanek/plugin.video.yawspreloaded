# Free Adaptive Playback Buffer and Nocturne CTA Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Start free Webshare playback after a measured safe buffer with an honest live countdown, while correcting Nocturne CTA width/idle colors and preserving the two watchlist sections.

**Architecture:** A pure readiness module calculates a deficit-aware byte reserve from media bitrate, total bytes and measured throughput. The existing local producer publishes numeric progress to a window-owned private channel; Kodi's existing notification focus route renders it without worker-to-GUI control calls. Accepted local playback keeps its current one-use lease and native restore lifecycle.

**Tech Stack:** Python 3/Kodi 21 WindowXML, `threading`, `requests`, stdlib `unittest`, existing live Kodi harness.

**Spec:** `docs/superpowers/specs/2026-12-26-free-playback-adaptive-buffer-and-cta-design.md`

## Global Constraints

- Ten seconds of media is the fixed safety reserve; no fixed-prefix-only readiness.
- Require complete MP4 `moov` and valid media signatures; unknown/inconsistent metadata means complete-download fallback, never a fabricated estimate.
- No HTTP listener, Range/account/bandwidth bypass, new dependency or GUI work on the producer thread.
- Progress contains only bounded numeric/state values; no token, URL, username or private source name.
- No release, tag, version or README release-scope change in this plan.

## Review Focus

- Stalled/zero/unknown throughput: remain in measuring/fallback without division by zero — Task 2 `test_zero_or_stalled_rate_never_produces_a_deadline`.
- Back followed by a new Play: an old callback must not replace the new countdown — Task 4 `test_late_sequence_cannot_replace_active_preparation`.
- Extreme, negative or non-finite metadata: clamp or fall back without overflow/negative percentages — Task 1 `test_invalid_and_extreme_values_fail_safe`.
- Long/unknown localized CTA labels: retain complete text and conservative legacy width — Task 5 existing/new unknown-label assertions.
- Cancel before readiness and Stop after handoff: release the same producer once and remove only owned files — Tasks 2/6 lifecycle tests and live verification.

---

### Task 1: Pure adaptive readiness calculation

**Files:**
- Create: `yawsp_app/free_playback_readiness.py`
- Create: `tests/test_free_playback_readiness.py`

**Interfaces:**
- Produces: `required_media_bytes(total_bytes, bitrate_bps, download_bps, safety_seconds=10.0) -> Optional[int]`.
- Produces: `remaining_media_seconds(required_bytes, durable_bytes, download_bps) -> Optional[float]`.
- Invalid/unsupported inputs return `None`; valid byte targets are integers clamped to `1..total_bytes`.

- [ ] **Step 1: Write failing calculation tests**

Cover `S=2_000_000`, `bitrate=400_000` (50,000 B/s, 40 s): `R=25_000` requires `1_500_000` bytes; `R=60_000` requires `500_000`. At one million durable bytes and `R=25_000`, the first estimate is 20 seconds. Add zero/negative/non-finite values, values above total, byte targets above total, and `test_invalid_and_extreme_values_fail_safe`.

- [ ] **Step 2: Verify RED**

Run: `python -B -m unittest tests.test_free_playback_readiness -v`
Expected: import failure because the readiness module does not exist.

- [ ] **Step 3: Implement the two pure functions**

Use bytes/second internally: `B=bitrate_bps/8`, `T=total_bytes/B`; target is `min(total, ceil(B*10 + max(0, total-R*T)))`. Remaining time is `max(0, required-durable)/R`. Reject non-finite or non-positive rates/sizes without exceptions escaping.

- [ ] **Step 4: Verify GREEN**

Run: `python -B -m unittest tests.test_free_playback_readiness -v`
Expected: all tests pass.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/free_playback_readiness.py tests/test_free_playback_readiness.py && git commit -m "feat: calculate adaptive free playback reserve"`

### Task 2: Producer readiness and numeric progress snapshots

**Files:**
- Create: `yawsp_app/free_playback_progress.py`
- Modify: `yawsp_app/free_playback.py`
- Modify: `tests/test_free_playback.py`
- Create: `tests/test_free_playback_progress.py`

**Interfaces:**
- Consumes: Task 1 calculation functions.
- Produces: frozen `FreePlaybackProgress(phase, durable_bytes, total_bytes, required_bytes, remaining_seconds)`; `phase` is `measuring`, `estimated`, `full_download` or `ready`.
- Extends compatibly: `FreePlaybackCache.create(media_type, response_factory, bitrate_bps=None)` and `FreePlaybackBuffer.wait_ready(cancel=None, progress=None)`.
- Extends compatibly: `FreePlaybackCache(..., monotonic=time.monotonic)` for deterministic measurement tests.

- [ ] **Step 1: Write failing producer/progress tests**

Assert old-prefix media no longer becomes ready before the calculated target, a valid MP4 still waits for `moov`, and readiness continues after the callback returns. Capture snapshots to prove measuring → estimated/full_download → ready, real remaining-time updates, 100%-bounded values and `test_zero_or_stalled_rate_never_produces_a_deadline`. Keep existing short-write, wrong-length, invalid-header, cancellation and cleanup tests unchanged and green. Assert callbacks do not run while `_condition` is held.

- [ ] **Step 2: Verify RED**

Run: `python -B -m unittest tests.test_free_playback_progress tests.test_free_playback -v`
Expected: new API/progress assertions fail while existing fixtures remain valid.

- [ ] **Step 3: Implement measured adaptive readiness**

Track durable-byte timestamps using injected monotonic time; do not count connection setup as downloaded media. Use total-arrival average initially and, once at least five seconds of samples exist, the lower of total and rolling five-second average. Recompute that conservative throughput and target as chunks arrive, apply structural gates separately and use `S` when metadata cannot support adaptation. Emit at most one periodic update per second plus immediate phase/terminal changes. Wake existing waiters through the condition and invoke optional progress callbacks outside its lock after immutable snapshots are built.

- [ ] **Step 4: Verify GREEN and adjacent ownership suites**

Run: `python -B -m unittest tests.test_free_playback_progress tests.test_free_playback tests.test_free_playback_media tests.test_downloads tests.test_download_jobs -v`
Expected: PASS with no callback deadlock, early readiness or cleanup regression.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/free_playback_progress.py yawsp_app/free_playback.py tests/test_free_playback_progress.py tests/test_free_playback.py && git commit -m "feat: publish adaptive free playback readiness"`

### Task 3: Supply Webshare bitrate and progress without breaking callers

**Files:**
- Modify: `yawsp_app/netflix_providers.py`
- Modify: `tests/test_netflix_providers.py`

**Interfaces:**
- Extends compatibly: `resolve_webshare_action(..., *, cancel=None, progress=None)`.
- Consumes: Task 2 cache/create/wait signatures; forwards `info.findtext("bitrate")` as optional numeric metadata and the GUI-neutral callback.
- Existing VIP/direct and absent-cache paths remain byte-identical.

- [ ] **Step 1: Write failing provider tests**

Extend the free fake client with `<bitrate>400000</bitrate>`; assert cache creation receives `bitrate_bps=400000` and `wait_ready` receives the exact cancel/progress objects. Add missing/malformed bitrate cases selecting fallback rather than failure, plus existing private-lease and secret-redaction assertions.

- [ ] **Step 2: Verify RED**

Run: `python -B -m unittest tests.test_netflix_providers -v`
Expected: missing metadata/progress forwarding failures.

- [ ] **Step 3: Wire optional metadata and callback**

Parse finite positive numeric text at the provider boundary; pass `None` otherwise. Preserve optional arguments at the tail of existing signatures, use `file_download`, and change neither notifications nor direct/VIP URL headers.

- [ ] **Step 4: Verify GREEN**

Run: `python -B -m unittest tests.test_netflix_providers tests.test_free_playback tests.test_nocturne_actions -v`
Expected: PASS.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/netflix_providers.py tests/test_netflix_providers.py && git commit -m "feat: feed Webshare metadata into playback readiness"`

### Task 4: Nonblocking Nocturne preparation countdown

**Files:**
- Create: `yawsp_app/nocturne_playback_progress.py`
- Create: `tests/test_nocturne_playback_progress.py`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Modify: `tests/test_netflix_window.py`
- Modify: `tests/test_netflix_webshare.py`
- Modify: `tests/test_resources.py`

**Interfaces:**
- Produces: `PlaybackProgressChannel(notify)` with `begin(sequence)`, `publish(sequence, snapshot)`, `finish(sequence)`, `snapshot()`; only the active sequence can publish and snapshots are immutable `FreePlaybackProgress` values.
- Produces: GUI text formatter for `measuring`, `estimated` and `full_download`, with integer `M:SS`/longer `H:MM:SS` estimates and clamped whole percentages.
- Window integration invokes numeric publish callbacks through the existing `Control.SetFocus(59999)` dispatcher; only GUI callbacks touch control `1012`.

- [ ] **Step 1: Write failing channel, formatting and window tests**

Test `test_late_sequence_cannot_replace_active_preparation`, duplicate-update suppression, finish/close clearing, percent bounds and exact rounded times. In window tests, publish from the action path, invoke native `onFocus(59999)`, assert visible localized countdown with original focus restored, then completion/Back hides it. Assert no new timer/thread/modal dialog and no control writes from the producer.

- [ ] **Step 2: Verify RED**

Run: `python -B -m unittest tests.test_nocturne_playback_progress tests.test_netflix_window tests.test_netflix_webshare tests.test_resources -v`
Expected: missing channel/forwarding/presentation/localization assertions fail.

- [ ] **Step 3: Implement channel and window integration**

Start the channel before `coordinator.start()` can launch the worker and roll it back if start fails. Generalize the existing resolver keyword introspection to pass both `cancel` and `progress` only when supported. Reuse `notification_dispatcher` for numeric wakeups, consume snapshots in `_drain_and_restore_remote_focus`, and finish presentation on every action/close path without allowing stale sequences through. Add IDs `30487` measuring, `30488` estimated with time/percent placeholders and `30489` complete-download fallback in all three locales.

- [ ] **Step 4: Verify GREEN and notification/navigation suites**

Run: `python -B -m unittest tests.test_nocturne_playback_progress tests.test_netflix_window tests.test_netflix_webshare tests.test_resources tests.test_nocturne_operation_coordinator tests.test_nocturne_remote_router -v`
Expected: PASS with no focus regression.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/nocturne_playback_progress.py yawsp_app/netflix_window.py resources/language tests/test_nocturne_playback_progress.py tests/test_netflix_window.py tests/test_netflix_webshare.py tests/test_resources.py && git commit -m "feat: show adaptive playback preparation countdown"`

### Task 5: Compact CTA and dark idle backgrounds

**Files:**
- Modify: `yawsp_app/nocturne_action_layout.py`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `tests/test_nocturne_action_layout.py`
- Modify: `tests/test_netflix_window.py`
- Modify: `tests/test_nocturne_fontset_home.py`

**Interfaces:**
- Preserves `measure_action(...)`/`layout_actions(...)`; calibrated primary origin becomes 22 on both sides.
- Adds `PLAY_ICON_X = 38`; Nocturne Play is 85 units, Default Play 91.
- Existing watchlist contracts are unchanged and explicitly retained.

- [ ] **Step 1: Write failing geometry/XML regression tests**

Expect Nocturne `(85,40,22)` and Default `(91,45,22)` for Play, update subsequent positions and complete unknown-label text areas. In both XMLs assert CTA `1005..1011` uses dark `secondary-action.png` for `texturenofocus`, primary `1005` has light idle/dark focused text, `textoffsetx=22` and icon `1013 posx=38`. Retain tests requiring `watchlist_movies` and `watchlist_shows` in Home/full watchlist and Filmy/Seriály in the legacy route.

- [ ] **Step 2: Verify RED**

Run: `python -B -m unittest tests.test_nocturne_action_layout tests.test_netflix_window tests.test_nocturne_fontset_home tests.test_tmdb_ui -v`
Expected: old widths, icon origin and primary idle texture/text fail.

- [ ] **Step 3: Implement paired layout corrections**

Set `PRIMARY_TEXT_OFFSET_X=22` and the common right reservation so measured text still has native clipping room. Use `PLAY_ICON_X` at runtime and `38` statically. Only primary CTA idle styling changes: dark texture/light text; focused texture/text and all CTA activation/navigation behavior stay unchanged.

- [ ] **Step 4: Verify GREEN**

Run the Task 5 test command again.
Expected: PASS, including both watchlist regression suites.

- [ ] **Step 5: Commit**

`git add -- yawsp_app/nocturne_action_layout.py yawsp_app/netflix_window.py resources/skins/default/720p tests/test_nocturne_action_layout.py tests/test_netflix_window.py tests/test_nocturne_fontset_home.py && git commit -m "fix: compact CTA and darken idle actions"`

### Task 6: Whole-suite and real Kodi acceptance

**Files:**
- Create after evidence: `docs/verification/2026-12-26-free-adaptive-playback.md`
- No production changes unless a fresh failing test precedes a defect fix.

- [ ] **Step 1: Run full automated verification**

Run: `python -B -m unittest discover -s tests`
Expected: complete totals recorded, PASS with only documented existing skips. Run `git diff --check` and `python -B scripts/verify_release.py`; do not publish its archive.

- [ ] **Step 2: Deploy only modified public runtime for a live candidate**

Back up installed runtime bytes under `%LOCALAPPDATA%/Temp/opencode/free-adaptive-runtime-backup/`. Follow `docs/verification/live-kodi-testing.md`, restart Kodi and do not alter credentials/settings, user data or release metadata.

- [ ] **Step 3: Verify free playback and preparation UX**

With the actual free profile, first cancel one preparation with Back and verify cleanup without playback. Then start a practical low-bitrate MP4 once and leave it preparing: record screenshots showing measuring and changing estimated time/percent, confirm the GUI remains responsive, then verify real video/audio progress while the producer continues. Stop deliberately and verify original row/focus/scroll restoration, one native Player start and cache cleanup. Repeat a suitable AVI/MKV where practical; if safe progressive start is not demonstrated, add a RED-backed format fallback and rerun.

- [ ] **Step 4: Verify CTA and watchlist visually**

Capture idle and focused hero actions in both available layout modes, check complete Play text/icon/padding and no white idle CTA. Open Můj seznam and inspect separate Moje filmy/Moje seriály sections with focus/Back preservation.

- [ ] **Step 5: Record evidence and commit documentation only**

Write sanitized commands/results, live observation bounds, screenshots/log conclusions and remaining limitations to the verification document; never include tokens, definitive source URLs or release-only test counts in user release notes. Commit only this report: `git add -- docs/verification/2026-12-26-free-adaptive-playback.md && git commit -m "docs: verify adaptive free playback"`.
