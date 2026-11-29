# Nocturne primary playback remediation — verification ledger

Date: 2026-11-28
Workspace: existing isolated `8ce1a2` worktree; no commits or release steps.

## Baseline

- `python -m unittest discover -s tests` → **878 tests, 0 failures, 3 skipped**.
- BASE: `c483b88df1ecce39cf3df191b288de48a1302858`.
- Existing user-approved uncommitted Nocturne work is preserved. Only explicitly scoped lines and tests are changed.

## Task 1 — exact play destination dispatch

**RED (before production change)**

- `python -m unittest tests.test_netflix_home.ActivationFenceTests -v` first exposed one fixture `NameError`; it was corrected without changing production code.
- Re-run then established the intended failures:
  - missing `_destination_builtin_name`;
  - real `run()` returned `Container.Update(plugin://...action=play...)` where `PlayMedia(...)` was required.

**Implementation**

- `_destination_builtin_name(destination, addon_id=ADDON_ID)` parses the URL and selects `PlayMedia` only for scheme `plugin`, authority `plugin.video.yawspreloaded` and exactly one decoded action `play`.
- Other schemes, addon authorities, duplicate actions, non-play actions, non-strings and ordinary plugin destinations stay on `Container.Update`.
- `run()` still preserves resources, returned destination, scope and single-close behavior. No URL values were added to logs.

**GREEN**

- `python -m unittest tests.test_netflix_home tests.test_netflix_webshare -v` → **142 tests OK**.
- `python -m unittest discover -s tests` → **880 tests, 0 failures, 3 skipped** (binary-safe tail retained in the SDD workspace).

Native playback has **not yet been claimed**; Task 4 owns that acceptance.

## Task 2 — two complete Nocturne plot rows

**RED**

- `python -m unittest tests.test_nocturne_fontset_home.PairedFontsetLayoutTests.test_nocturne_plot_contains_two_complete_rows_without_cta_relocation -v` → expected `41`, actual `45`.

**Implementation**

- Changed only `NetflixFontsetHome.xml` control `1004` to height `41`, derived from `ceil(18 × 1.136 × 2)`.
- CTA remains at `329`; Classic textbox remains `posy=282`, `height=45`.

**GREEN**

- `python -m unittest tests.test_nocturne_fontset_home tests.test_nocturne_fontset tests.test_resources -v` → **41 tests OK**.
- `python -m unittest discover -s tests` → **881 tests, 0 failures, 3 skipped**.

Native glyph bounds and real long-plot PNG review remain pending in Task 4.

## Task 3 — external owned DWM fallback

**RED**

- `python -m unittest test_capture_owned_window -v` in the external audit directory → CLI argument parser prevented library import; the guarded DWM function did not exist.

**Implementation**

- Refactored external argument handling under a module entrypoint and added `capture_fullscreen_dwm(hwnd, output, expected_size)`.
- Only exact `PrintWindow returned an invalid all-black DirectX frame` can enter the fallback. PID/foreground ownership checks remain unchanged.
- DWM requires primary fullscreen client bbox `(0,0,1920,1080)` and rejects smaller/offscreen or all-black images, while returning source/pixel/hash proof.

**GREEN**

- `python -m unittest test_capture_owned_window -v` → **2 tests OK** for exact grab bbox/nonblack metadata and partial/offscreen/black rejection.

The in-memory test images are boundary tests only, not a claim of actual video capture. Real DWM/video-frame proof remains pending in Task 4.

## Task 4 — native production acceptance and final integrity

### Production handoff

- Before deployment, the clone matched all **52 pre-remediation runtime hashes** and the verified executable hash.
- Exactly two files were deployed from the approved current source: `netflix_home.py` and `NetflixFontsetHome.xml`. No other production runtime file changed.
- Ordinary production `netflix_home.py` was launched via **`RunScript`**. Its normal movie→Webshare file→primary **Přehrát** flow reached `production_primary.state=started`.
- The acceptance controller itself contains no `PlayMedia`, `action=download` or `action=queue` command. The tested handoff is therefore the actual Nocturne dispatch, not the earlier diagnostic bypass.
- Latest result: playback start at measured media time `0.146 s`, `fifteen_seconds_reached` at **15.078 s**, confirmed `stopped` at **15.219 s**, audit `completed`, Kodi exit **0**.

### Plot

- Real Home and movie detail PNGs have two complete, readable plot lines and no fragment of a third row. This matches XML `height=41` rather than relying solely on static metrics.
- CTA, cards, top navigation and watchlist positions did not move; Classic was untouched.

### Actual video proof and rejected attempts

The accepted frame is real fullscreen movie content: no flat placeholder, no firewall dialog and no all-black frame.

- Final capture: `artifacts/remediation/05-playing-video.png`, **1920×1080**, `owned foreground primary fullscreen DWM ImageGrab`.
- SHA-256: `62574f3cb21924280a61ecb61d7415a22711295fa1fa1ebb852000a48862f28b`.
- Capture is taken at **8 seconds of actual video time**, within the permitted 15-second playback. An earlier all-black intro image was correctly rejected rather than used as proof.
- Six external capture tests pass: DWM exact client/hash contract, full primary fullscreen/nonblack, partial/offscreen rejection, meaningful overlay rejection, one-pixel helper allowance, explicit DWM/no-PrintWindow routing and Cancel-only Kodi firewall handling.
- Generic overlay rejection and a direct DWM mode were needed after rejected flat GDI and modal captures. A 1×1 nonvisual helper is not treated as an actual visible overlay; genuine other-window intersections remain refused.
- The older coordinate-based prompt dismissal was removed after independent review. Only a content-matching Kodi/Firewall prompt can receive `WM_CLOSE`; title-only, unrelated or ambiguous dialogs remain untouched. No coordinate click, **Povolit** command, firewall-rule mutation or external security relaxation remains in the harness.

### Isolation and integrity

- Network listeners required by that external OS security prompt were isolated using Kodi's supported, clone-only `<advancedsettings><services>` override and the absolute clone file path. Latest native log contains no JSONRPC/UDP Event Server/WS-Discovery startup entry. No Store-profile rule changed.
- `remediation-verification/deployment.json` records old/new hashes and the exact two-file deployment.
- `remediation-verification/final-integrity.json`: **16/16 PASS**:
  - 52 deployed files equal current source; exactly two intentional source changes;
  - 7/7 SQLite quick checks in clone and source;
  - clone font is Default, external webserver disabled and clone process stopped;
  - 1,799 non-runtime Store files match initial copies by hash and mtime;
  - Store `guisettings.xml` remains limited to timestamp/font evidence, not an unsupported byte-integrity claim;
  - ordinary production CTA start, 15-second point and stop are explicitly present;
  - acceptance has no PlayMedia bypass, video metadata/hash are valid and public event protocol contains no HTTP(S)/token values.

### Final regression

- `python -m unittest discover -s tests` → **881 tests, 0 failures, 3 skipped**.
- `python -m unittest test_capture_owned_window -v` (external) → **6 tests OK**.
- `git diff --check` → no whitespace errors.
- Source clone and source profile are not installed or released; no Git integration, commit, tag, push, installer or archive was performed.

## Independent-review follow-up — closed findings

The whole-plan independent reviewer identified concrete defects in parsing, capture ownership, proof protocol and success-state reporting. One fix pass resolved every Critical/Important item with failing-first updates, without a second re-review dispatch:

1. **Unsafe prompt cancellation removed.** All coordinate `SetCursorPos`/`mouse_event` behavior and the obsolete geometry test were deleted. Main uses only content-matching WM_CLOSE; another application, unmatched title-only content or ambiguity is not acted upon.
2. **Total URL fallback.** Parsing keeps blank query values, so `action=play&action=`, `action=&action=play` and a bare `action` cannot opt into playback. URL parsing `ValueError` is contained as `Container.Update`, including the public `run()` lifecycle/cleanup path.
3. **Complete occlusion and foreground guard.** Meaningful visible overlays are rejected regardless of PID. The one-pixel helper exception remains. Owned HWND and owned PID are rechecked immediately before `ImageGrab`, after any prompt handling.
4. **Specified automatic video protocol.** `capture_video()` delegates to `auto` rather than force-DWM. Tests prove unrelated PrintWindow errors propagate without DWM, the exact black-DirectX error alone triggers fallback and the public video helper emits `--mode auto`.
5. **Acceptance follows stop, replacing optimistic success.** `audit=completed` now follows confirmed stop in `finally`. `audit_acceptance.acceptance_errors` and the launcher independently reject missing start, short playback, nonconfirmed stop, noncompletion or required invalid PNG with a nonzero launcher outcome.

### Fresh acceptance after fix pass

- Ordinary production start is confirmed with no acceptance-side `PlayMedia`; real 15-second playback reached **15.047 s** and stop **15.234 s**.
- `audit=completed` was written only after that stop.
- Launcher reports `accepted: true`, `acceptance_errors: []`; underlying Kodi exit remains 0.
- Video capture used **`PrintWindow` in auto mode**, with no DWM fallback required this time. PNG stays **1920×1080** with the same actual movie-frame SHA-256 `62574f3cb21924280a61ecb61d7415a22711295fa1fa1ebb852000a48862f28b`, independently reviewed as actual film content.
- Main suite after the public malformed-URL case: **882 tests, 0 failures, 3 skipped**.
- External suites after same-PID/foreground, auto-fallback, public auto-video and stop-validation coverage: **11 tests OK**.
- `final-integrity.json` after required auto-method validation fix: **16/16 PASS**, all 52 deployed runtime hashes match current source and all other integrity requirements stay green.
- `git diff --check` passes; no coordinate mouse-event API remains in capture.

### Minor review disposition

The reviewer's `Declined to judge` limitation is retained: the reviewer did not independently execute Kodi, test suites or inspect real-content images; those are supported here by separately captured artifacts. The preliminary remark that Task 4 had no native section was invalidated by timing: the full Task 4 section was appended concurrently after its initial read and currently contains the exact measurements, stop, capture hash and final test/integrity outcomes above.
