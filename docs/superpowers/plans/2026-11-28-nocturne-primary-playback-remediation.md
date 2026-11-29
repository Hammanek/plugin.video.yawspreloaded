# Nocturne Primary Playback Remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make ordinary Nocturne file `Přehrát` open real Kodi playback, remove the Nocturne third-line plot fragment and obtain ownership-safe native video evidence with a 15-second stop.

**Architecture:** Preserve the existing returned-destination and single-close lifecycle, choosing `PlayMedia` only for this addon's exact `action=play` destination and leaving all other destinations on `Container.Update`. Restrict XML change to the two-line Nocturne textbox and video-capture changes to an external, PID/foreground/fullscreen-guarded harness.

**Tech Stack:** Kodi 21.2 Python, WindowXML, stdlib `unittest` and urllib parsing, external Windows Win32/Pillow DWM proof validation.

**Spec:** `docs/superpowers/specs/2026-11-28-nocturne-primary-playback-remediation-design.md`

## Global Constraints

- Do not mutate queue, history, watchlist, downloads, account settings or Classic layout; do not log raw play URLs, credentials or stream URLs.
- Baseline is **878 passed, 3 skipped**; current worktree is externally managed and contains earlier uncommitted Nocturne work.
- `netflix_home_test` fakes may use synthetic URLs, but native acceptance must use real isolated profile data and unmodified production `netflix_home.py` via `RunScript`.
- Real playback is exactly one 15-second acceptance playback with `Player.Stop` in `finally`, not a full download.
- External capture proves owned foreground fullscreen pixels only. Any limits must be reported rather than bypassed.
- **No commits, Git integration, tags, pushes, releases, installers or release archives.** Each task ends with a documented checkpoint instead of a commit.

## Review Focus

1. **Another addon, scheme, duplicate action or malformed destination:** never opt into `PlayMedia`; Task 1 selector cases pin the safe `Container.Update` fallback.
2. **An ordinary search/container/trailer destination:** preserve existing route behavior; Task 1 cases plus full `test_netflix_webshare` cover it.
3. **Short/long plots or Classic/custom-font scope:** only Nocturne's paired layout changes; Task 2 XML comparison and native long-plot review pin complete rows and untouched Classic.
4. **Foreign/non-fullscreen/occluded windows and invalid video surfaces:** Task 3 rejection tests and owned native metadata prevent forging visual evidence.
5. **Playback/capture/network failure:** Task 4 requires `Player.Stop` in `finally`, stopped-state evidence and truthful unverified outcomes instead of falsely green screenshots.

---

### Task 1: Exact play-destination dispatch

**Files:**
- Modify: `netflix_home.py:1-4,86-91`
- Test: `tests/test_netflix_home.py`

**Interfaces:**
- Produces: `_destination_builtin_name(destination: object, addon_id: str = ADDON_ID) -> str`, returning only `"PlayMedia"` or `"Container.Update"`.
- Consumes/protects: existing `run(...)->destination`, `window.doModal()`, `window.destination`, `window.close_resources()`, and `NocturneFontScope` order.

- [ ] **Write failing selector and public-run tests**

Add a selector test asserting that this exact URL selects `PlayMedia`:
`plugin://plugin.video.yawspreloaded/?action=play&ident=file-1&name=Example`.

In the same test's hand-derived cases, all of these select `Container.Update`: the addon's `action=download`, another addon's `action=play`, an HTTPS `action=play`, duplicate `action=play&action=play`, missing action, a non-string destination and an ordinary plugin container path.

Add `test_play_destination_uses_play_media_and_preserves_run_cleanup` using the real `run()` with its existing Scope/activation fixture, a doModal window returning that exact play destination, `mock.patch.dict("sys.modules", {"xbmc": mocked_xbmc})`, and `close_resources` recording. Use a literal `mocked_xbmc.executebuiltin` rather than its blanket `calls` history to avoid false positives from incidental code. Assert `run()` returns the exact URL, resources close once and `xbmc.executebuiltin` requested `PlayMedia(<exact-url>)`.

- [ ] **Run the focused tests and observe RED**

Run: `python -m unittest tests.test_netflix_home.ActivationFenceTests -v`

Expected: existing selector lookup fails, or the public-run assertion fails with `Container.Update` instead of `PlayMedia`; no fix has been applied yet.

- [ ] **Implement the minimal selector and one dispatch call**

In `netflix_home.py`, parse with `urlsplit`/`parse_qs`. Require string input, scheme `plugin`, authority equal to the supplied `addon_id` and decoded action list exactly `["play"]`. No raw URL logging. Keep all run/cleanup semantics and replace only the hard-coded built-in name with `_destination_builtin_name(destination)`.

- [ ] **Run focused tests, then the related webshare lifecycle suite**

Run:
```
python -m unittest tests.test_netflix_home tests.test_netflix_webshare -v
```

Expected: new selector/public-run cases PASS; existing file primary still returns destination and closes once, and non-play paths retain prior behavior.

- [ ] **Checkpoint: document RED/GREEN evidence in a new verification note**

Create `docs/verification/2026-11-28-nocturne-primary-playback-remediation.md` with actual commands/counts. Do not claim native playback yet and do not commit.

### Task 2: Two complete Nocturne plot rows

**Files:**
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml:27`
- Test: `tests/test_nocturne_fontset_home.py`
- Test evidence: the same verification note from Task 1

**Interfaces:**
- Consumes: `nocturne_plot` metrics declared as size `18`, `linespacing=1.136` in `yawsp_app/nocturne_fontset.py`.
- Produces: textbox `1004` with `height="41"` at `posy="278"`, leaving ten logical pixels before CTA at `329`.

- [ ] **Write a failing layout test for the exact two-row contract**

Add `test_nocturne_plot_contains_two_complete_rows_without_cta_relocation`: parse `NetflixFontsetHome.xml`, calculate `math.ceil(18 * 1.136 * 2)` → `41`, assert that exact height, and assert CTA `1005.posy == "329"`. Also parse `NetflixHome.xml` and assert its control `1004.posy == "282"` and `height == "45"`, pinning untouched Classic rather than shared mutation.

- [ ] **Run the new layout test and observe RED**

Run: `python -m unittest tests.test_nocturne_fontset_home.PairedFontsetLayoutTests.test_nocturne_plot_contains_two_complete_rows_without_cta_relocation -v`

Expected: Nocturne height `45` does not equal derived `41`.

- [ ] **Change only Nocturne textbox height to 41**

Do not change font metrics, width, CTA, rail geometry or Classic.

- [ ] **Run related layout/resource tests and full suite**

Run:
```
python -m unittest tests.test_nocturne_fontset_home tests.test_nocturne_fontset tests.test_resources -v
python -m unittest discover -s tests
```

Expected: focused suites green; full suite reaches **881 tests, 3 skipped** with **0 failures** (baseline 878 + two Task-1 tests + one layout test).

- [ ] **Checkpoint: record exact XML diff and test result**

Append to the verification note. Do not call visual clipping fixed until native PNG review in Task 4 and do not commit.

### Task 3: Owned fullscreen DWM fallback outside production

**Files:**
- Modify externally only: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\capture_owned_window.py`
- Create external tests: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-real-profile-audit\test_capture_owned_window.py`

**Interfaces:**
- Consumes: the already approved clone PID, visible owned foreground HWND and `printwindow_capture.capture` error/rejection results.
- Produces: `capture_fullscreen_dwm(hwnd: int, output: Path, expected_size: tuple[int,int]) -> dict` used only after the exact `PrintWindow returned an invalid all-black DirectX frame` error. Returns explicit `source`, `pixel_size`, byte size and SHA-256.

- [ ] **Write failing capture boundary tests**

Use small in-memory images and fake Win32 bounds, not a fabricated native screenshot:

1. `test_fullscreen_dwm_copies_exact_owned_client_and_returns_proof`: fake client bounds `(0,0,1920,1080)` translated to the same pixels; fake grabber returns a nonblack RGB image matching 1920×1080. Assert exact requested bbox and PNG metadata.
2. `test_dwm_rejects_partial_or_offscreen_client_and_black_frame`: a client that is smaller or not at `(0,0)` is rejected before grabbing; a fullscreen all-black grab is rejected instead of persisted.

Keep PID/foreground ownership checks in `capture_owned_window`; do not silently fall back for other errors.

- [ ] **Run external capture tests and observe RED**

Run: `python -m unittest test_capture_owned_window -v` from the external audit directory.

Expected: the function does not exist yet, or no guarded DWM fallback exists.

- [ ] **Implement guarded DWM fallback and module entrypoint protection**

Refactor argument processing under `if __name__ == "__main__":` without changing the existing clone executable/PID/foreground checks. `capture_fullscreen_dwm` computes client-to-screen bounds using `GetClientRect`/`ClientToScreen`, requires exact primary fullscreen `(0,0,1920,1080)`, captures precisely that bbox via `ImageGrab.grab`, rejects invalid black pixels, saves to the requested PNG and returns its explicit DWM method/hash metadata. Only the exact known black-`PrintWindow` error invokes it.

- [ ] **Re-run external tests and record the boundary**

Run: `python -m unittest test_capture_owned_window -v`

Expected: both capture tests green. Document that actual frame semantics still require Task 4 native proof; unit fake pixels are not claimed as a video.

- [ ] **Checkpoint: append tests and exact fallback conditions to the verification note**

No repository runtime file changed in this task and no commit is made.

### Task 4: Ordinary production playback and native visual acceptance

**Files:**
- Modify externally: remediation versions of existing `actual_entry_controller.py`, capture launcher and verification scripts.
- Create external evidence: `remediation-verification/`, actual PNGs and nonsecret events.
- Update: `docs/verification/2026-11-28-nocturne-primary-playback-remediation.md`

**Interfaces:**
- Consumes: current source `netflix_home.py`, new Nocturne XML and Task 3 capture helper; original approved clone executable/runtime/data.
- Produces: actual `RunScript` handoff event, player start/progress/stop events, DWM PNG proof and final measurements. No `PlayMedia` command appears in acceptance control code.

- [ ] **Configure clean remediation evidence and controlled deployment**

Assert the clone still matches all 52 manifest hashes before replacing anything. Archive previous remediation helpers/events without deleting first-audit evidence, deploy only `netflix_home.py` and `NetflixFontsetHome.xml` from the approved source to the clone and record their new source hashes. Preserve the real profile and do not generate provider data.

- [ ] **Run native layout proof through ordinary production entry**

Launch only the clone executable and production `RunScript`. Capture Home and real movie detail/long plot with the existing valid `PrintWindow` path. Do not change navigation logic or activation. Review actual 1920×1080 output for a complete second plot line and absence of the former third-line glyph fragment.

- [ ] **Execute exactly one ordinary Nocturne CTA playback**

Continue the same production entry through real Webshare results and file detail. Click `1005` and wait for player activity and `player.getTime()>0`; the acceptance controller must not call `PlayMedia` itself. Once playback is confirmed, run the existing timer through 15 seconds, polling activity and media-time progression. In `finally`, call `Player.Stop`, require no active player and then quit internally even if capture fails.

- [ ] **Capture and independently review real video pixels**

After confirmed start, capture through current `PrintWindow`; use Task 3 fallback only for the exact invalid-black DirectX case. A saved PNG alone is not proof of success: verify owned DWM/fullscreen method metadata and inspect the actual frame for video content rather than static unrelated UI.

- [ ] **Run full regression and integrity gates**

Run:
```
python -m unittest discover -s tests
python -m unittest test_capture_owned_window -v  # external working directory
git diff --check
git status --short
```

Expected: **881 tests, 0 failures, 3 skipped**; focused native-layout/static checks green; no whitespace errors. Verify clone hashes/source state, 7/7 source and cloned SQLite `quick_check=ok`, no queues/history/download/settings commands, the prior font, disabled RPC and no remaining owned Kodi process/listener. Compare the main-profile evidence with the previous audit without extending the byte-integrity claim to the specifically excluded Store `guisettings.xml`.

- [ ] **Checkpoint: finish the verification note only from measured evidence**

Record ordinary `RunScript`→native player proof, 15-second point and stop time, exact PNG method/hash/result, remaining limits and all suite counts. If ordinary CTA playback or true video-image capture remains unsuccessful, keep those items explicitly unverified/failing instead of calling the whole task complete. Do not commit or publish.
