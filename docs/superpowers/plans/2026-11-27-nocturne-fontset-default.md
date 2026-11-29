# Nocturne fontset & default UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make Nocturne the default UI and use the user-approved Nocturne font only for the lifetime of its window.

**Architecture:** A small host fontset-scoped context manager registers one idempotent block in Estuary `Font.xml`, applies `lookandfeel.font=Nocturne`, and restores the user's previous value. A separate paired layout activates the approved aliases only when the host fontset is actually available; otherwise the existing Noto layout is used.

**Tech Stack:** Python 3.8/Kodi 21.2, `contextlib`, `pathlib`, `xml.etree`, standard OS/atomic file operations, native WindowXML/Kodi test harness, `unittest`.

**Spec:** `docs/superpowers/specs/2026-11-27-nocturne-fontset-default-design.md`

## Global Constraints

- Nocturne is default (`ui_mode=1`); Classic remains available through explicit existing routes.
- Original public brand `YAWsP Reloaded` and original `resources/icon.png` are restored by user decision. Internal `plugin.video.yawspreloaded` and existing routes/bookmarks remain unchanged.
- Local Windows system TTFs only, no distribution of proprietary font bytes. Title: Semibold `seguisb.ttf`, size `52`, aspect `1`, not `70` or `0.765`.
- Nocturne font is active only within Nocturne modal. Always restore the previous user font. Keep original unrelated Font.xml content.
- No main Kodi profile, real accounts or real endpoints. Use isolated Kodi 21.2 loopback fixtures and foreground/native screenshots.
- No git commit, merge, push, tag or release. Do not inherit the earlier archive-verified status.

## Review Focus

- Unsupported platform or missing Font.xml/font/TTF: test returns an inactive scope, does not alter state, and uses baseline layout.
- Existing managed block and repeat activation: test no duplicate marker and no file rewrite.
- Foreign Nocturne block or parse error: test skips safely and does not write a backup, file or setting.
- Modal constructor failure/close: test restores the exact previous font before lifecycle exit is published.
- Fontset availability: test chooses `NetflixFontsetHome.xml` only for active host support, otherwise `NetflixHome.xml`.
- Font license/path: all required local fonts must exist before scope activation; filenames come from a fixed allowlist, never user input.

---

### Task 1: Nocturne default

**Files:**
- Modify: `resources/settings.xml`
- Modify: `tests/test_resources.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: current `netflix_requested(runtime)` checks `get_setting("ui_mode") in ("netflix", "1")`.
- Produces: fresh installations open Nocturne by default; explicitly stored Classic remains Classic.

- [ ] **RED:** Add `test_nocturne_is_default_ui_mode`, parsing `resources/settings.xml` and expecting `ui_mode default="1"`. Run it and observe the old `default="0"` failure.
- [ ] Change only the `ui_mode` default to `"1"` (not the visible option order or route checks). Add focused tests that an explicitly stored `"0"` still selects Classic and `"1"` still selects Nocturne.
- [ ] Run `python -m unittest tests.test_resources tests.test_netflix_launcher -v` and require PASS.
- [ ] Replace README's obsolete Classic-default wording with Nocturne default, classic explicit-route availability and the scoped fontset behavior. Do not change the version or publish a release.

### Task 2: Fontset scope and atomic/idempotent Estuary registration

**Files:**
- Create: `yawsp_app/nocturne_fontset.py`
- Test: `tests/test_nocturne_fontset.py`

**Interfaces:**
- Produces: `NocturneFontScope(addon)` as a context manager. `.layout_filename` is `NetflixFontsetHome.xml` only when the required host/font is available, else `NetflixHome.xml`.
- Defined registration: one marker-delimited `Nocturne` Font.xml block. Atomic replace in the same directory and original backup in addon profile. No rewriting of a foreign block.
- Host interface: `xbmc.getSkinDir`, `xbmcvfs.translatePath`, and `xbmc.executeJSONRPC` with `Settings.GetSettingValue`/`Settings.SetSettingValue` for `lookandfeel.font`; a `Font.xml` source path beginning with `skin.estuary`. A builtin `SetSetting` was proven by native readback to leave this particular setting unchanged and is not used.
- Required local files: `C:/Windows/Fonts/segoeui.ttf`, `segoeuib.ttf`, `seguisb.ttf`.

- [ ] **RED availability:** tests for non-Windows, non-Estuary, missing TTF and parse error: scope is inactive, `.layout_filename == NetflixHome.xml`, no settings/file writes.
- [ ] **RED idempotence:** use temporary input Font.xml plus an addon profile. First activation inserts one `Nocturne` block and writes one original backup; second activation reuses it without a second block or rewrite.
- [ ] **RED conflict:** an existing non-owned `Nocturne` block does not get overwritten and never enables scope.
- [ ] **RED restoration:** original font `Default`/`Arial` is preserved and returned on exit; a failing fontset registration cannot leave `Nocturne` active.
- [ ] Implement the smallest `NocturneFontScope` satisfying those tests via a marker-delimited block and allowlisted alias table (same current approved preview values). Include `font13` fallback and these aliases: `font52_title=seguisb.ttf size 52`, `font30_title=segoeuib.ttf size 28`, `font20_title=seguisb.ttf size 22`, `font_flag=seguisb.ttf size 17`, `font10=segoeui.ttf size 17`, `nocturne_body=segoeui.ttf size 18`, `nocturne_plot=segoeui.ttf size 18 (linespacing 1.22)`, `nocturne_caption=segoeui.ttf size 14`, `nocturne_action=seguisb.ttf size 18`.
- [ ] Run `python -m unittest tests.test_nocturne_fontset -v` and require all RED cases green.

### Task 3: Default-window fontset lifecycle and paired layout

**Files:**
- Create: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `netflix_home.py`
- Modify: `tests/test_netflix_home.py`

**Interfaces:**
- Native `xbmcaddon.Addon` rejects arbitrary attributes. `NocturneFontScope` instead exposes `.layout_filename`, and `run` passes it explicitly to the window factory through the optional `layout_filename` argument. Default remains `NetflixHome.xml`; no global state or new service is introduced.
- Paired fontset layout uses `font52_title`, `font30_title`, `font20_title`, `font_flag`, `font10`, `nocturne_body`, `nocturne_plot`, `nocturne_caption`, `nocturne_action`. Preserve approved fractional pitch, focus overlay and all control IDs/routes.

- [ ] **RED lifecycle test:** successful activation records fontset registration and Nocturne before constructing WindowXML, followed by previous-font restoration before lifecycle `exited`.
- [ ] **RED exception test:** factory failure restores the exact previous font, closes resources, publishes only owned exit and does not prevent the exception propagation.
- [ ] Implement `with NocturneFontScope(addon)` around existing constructor/modal/destination/native-resource handoff (not around lifecycle acquisition). Every exit leaves previous selection; resource cleanup and existing navigation semantics stay intact.
- [ ] Add approved paired-layout cases: `1002 font52_title`; body/plot/caption/action aliases; plot `width=420,y=295`; metadata `y=270`; brand `y=19`; nav `y=21`. Other fonts/layout/control IDs unchanged.
- [ ] Add parser assertions that missing-fontscope defaults to `NetflixHome.xml` and active scope selects the paired filename. Run `python -m unittest tests.test_netflix_home tests.test_netflix_window -v` and require PASS.

### Task 4: Native acceptance, visual preview and delivery checks

**Files:**
- Modify: isolated `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\run_task4.py` probe only; no production instrumentation.
- Modify: `docs/verification/2026-11-27-nocturne-reference-comparison.md`

**Interfaces:**
- Native execution of the actual default and scoped Font.xml context, not a simulated preview or global profile mutation.
- Evidence includes screenshot, restored font value/readback, atomic marker count and exact runtime file hash inventory.

- [ ] Enable Nocturne and assert `NetflixFontsetHome.xml` was selected when all local required TTFs exist.
- [ ] Produce an unretouched native 1920×1080 capture with PrintWindow. Confirm the visually approved Semibold title shape and current two populated rails/six cards each, not a stretched/narrower title.
- [ ] Verify close path restores prior font (`Default` in isolated control), excludes OS taskbar and leaves exactly one marker-delimited Nocturne block.
- [ ] Run focused tests then `python -B -m unittest discover -s tests -v` and `python scripts/verify_release.py`; require all green and exit 0, plus `git diff --check`.
- [ ] Record exact MAE only if measured against the same A/B state; do not tender any metric as full pixel-identical proof. Document accepted title approval, fallback constraints, native restoration and that no archive/release was produced.

## Self-review

- Every requirement in the approved short design maps to one task and a specific test, including default UI, exact previous-font restoration, unsupported host fallback and one approved layout.
- There is no requirement to add broad skin registration, new background services, remote APIs, bundled font binaries or a new execution mechanism.
- The inline execution method has been supplied by the user; run tasks in this session using `executing-plans`, without handoff questions or a new worktree.
