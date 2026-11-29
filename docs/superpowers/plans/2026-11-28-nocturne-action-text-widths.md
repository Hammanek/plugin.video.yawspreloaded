# Nocturne Action Text Widths Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Size every Nocturne CTA from its current natively measured localized text while preserving icon space, full labels and nonoverlapping keyboard/navigation order.

**Architecture:** Calibrate the finite current action-label set externally in the real Kodi Nocturne font. Add a small pure action-layout value helper and feed its complete width/text-area/padding outputs through the existing `_action_presentation()` computation and output-signature memoization. No asynchronous provider or activation behavior changes.

**Tech Stack:** Kodi 21.2 Python/WindowXML, frozen/simple Python data values, unittest, existing isolated Portable Kodi/native DWM-PrintWindow capture.

**Spec:** `docs/superpowers/specs/2026-11-28-nocturne-action-text-widths-design.md` — approved by the user.

## Global Constraints

- Use actual native Nocturne-font measurements for the finite action labels; no character-count heuristic or Python replacement text shaping.
- Compute all visible CTA widths and the primary usable text region, not only `1005`/`1009`; preserve `x=32`, `y=329`, height 36, six-unit gaps and existing control/navigation IDs.
- Preserve full text and conservative no-clipping fallback for an unmeasured new label. No unrelated font/layout/CTA/playback/read-lifecycle changes.
- Keep both paired XML layouts consistent. All changed widths/text areas/paddings/positions participate in the output signature so memoization cannot render stale geometry after labels/locale/origin/retry/queue state changes.
- No third-party production dependency, synthetic native profile data, main Kodi/profile/credential/firewall modification, commit, merge, push, tag, installer or release.
- Current native acceptance runs are explicitly pre-change. The Task 10 controller and whole-range review are deferred until this plan's production change and final rerun complete.

## Review Focus

1. Short Czech `Přehrát`, longer `Najít na Webshare`, and unmeasured future text: first two must fit measured content with icon/no-icon padding; fallback never clips. Task 1 Steps 2–5.
2. Rich movie/TV/file/history/watchlist/TMDB-retry/paging visibility and subsequent same-window transitions: exact visible order and nonoverlap/focus must follow current widths. Task 1 Steps 2–5.
3. English/Czech/Slovak plus formatted season text and queue membership mutation: every actual label uses its own measured native extent and invalidates signature. Task 1 Steps 2–5 and native Task 2 Step 2.
4. Missing native `textwidth` setter versus fixed XML `textwidth=105`: prove supported dynamic text-area behavior before using it; don't mistake narrower texture for still-truncated text. Task 1 Steps 1, 4–5 and Task 2 Step 2.
5. Runtime/theme activation, native focus and notification generation unchanged after geometry writes; actual file Play/search and CTA handoff stay exact. Task 1 Steps 2–5 and Task 2 Steps 2–4.

---

### Task 1: Native-calibrated action geometry and memoization

**Files:**
- Create: `yawsp_app/nocturne_action_layout.py`
- Create external only in approved audit folder: `repeat-audit/action-width-probe/` calibration controller, records and baseline captures.
- Modify: `yawsp_app/netflix_window.py` `_action_presentation()` / `_update_action_buttons()`.
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`, `NetflixHome.xml`.
- Tests: `tests/test_nocturne_action_layout.py`, `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`, `tests/test_nocturne_fontset_home.py`, `tests/test_nocturne_natural_text.py`.

**Interfaces:**
- Pure layout helper consumes layout family, actual localized label, numeric native text extent (px), button role/file-icon boolean and returns integer `(width, usable_text_width, text_offset_x)` appropriate to the control. No network/window/client input.
- `_action_presentation()` returns the existing tuple shape, but its computed signature includes every width/text area/offset and position. `_update_action_buttons()` applies these values through the supported native API; hidden actions do not affect positions.
- Existing actual `1005..1011` methods/history/CTA destinations remain unchanged.

- [ ] **Step 1: Establish native measurements and API facts before changing production**

In the external clone record current action controls with actual real routes, native font identity/current dimensions and raw baseline captures. Enumerate all finite current labels in cs/en/sk, formatted season examples and file/no-icon primary states. Measure native text-pixel extents with the actual font/control, not OS-default substitution. Inspect supported Kodi ControlButton APIs and explicitly test whether `setWidth()` changes the fixed `textwidth=105` text region; if it does not, verify removal of the fixed XML `textwidth` yields dynamic no-clip sizing or document the precise supported alternative. Record per-label extents and the selected behavior in external nonsecret JSON. No production change in this step.

- [ ] **Step 2: Write failing pure layout and XML tests**

Inject representative measured extents (a small test value for Play, a larger one for Webshare) and assert: file primary includes its icon offset and no-icon primary does not; both retain a measured usable text width and fixed right padding; unknown label uses documented conservative complete-text fallback rather than character arithmetic. Integer positions accumulate visible widths + 6 from x=32, hidden actions consume zero, no overlap and the expected keyboard-visible sequence remains. Add XML assertions that the fixed primary `textwidth=105` no longer restricts runtime behavior (or the exact supported alternative selected in Step 1).

Run: `python -m unittest tests.test_nocturne_action_layout tests.test_nocturne_fontset_home -v`.
Expected: fixed-width/new-helper-modifying-XML behavior fails for actual specified reasons, not a fabricated empty fixture.

- [ ] **Step 3: Write failing integration/memoization tests**

For each primary file Play/search, TV/season, refresh, download, queue/dequeue, trailer/history removal, paging and TMDB retry, use genuine current Window/provider fixtures and patch only the metric lookup with known extents. Assert complete physical widths/text areas/offsets and subsequent native positions, file-only icon and button labels/actions. Explicitly modify locale/metric result, origin/history, queue membership, retry and paging states and assert changed output applies even with the same card object. Add unchanged-signature spy checks that no writes are repeated only when all computed output truly matches. Update prior expectations that deliberately assert obsolete fixed widths/positions to the user-approved new contract; do not keep them solely to preserve old values.

Run the new cases against current production and capture RED: unchanged 149/174/fixed text region and/or incomplete width signature.

- [ ] **Step 4: Implement the pure helper and calibrated finite metric table**

Create the small layout helper from Step 2's decided interface. Populate only actually measured current labels/extents for the relevant active Nocturne font/layout family from Step 1; preserve identical labels by real measured text, not guessed character counts. Use consistent primary icon allowance: text offset x=30 for file Play, a normal no-icon left pad, right pad 14, inter-action gap 6, height 36, x=32/y=329. Secondary centered actions use their native supported text region. The fallback retains appropriate complete legacy width rather than truncating an unknown label. The table must not contain source URLs, private labels or media titles.

- [ ] **Step 5: Apply complete output values in Window and align XML**

Change `_action_presentation()` to compute the full action geometry for all `1005..1011`; update `_update_action_buttons()` to apply labels, visibility, widths/text areas/offsets and positions through the verified supported API or XML/default mechanism. Include every value in the signature while recomputing `_visible_actions` before early return. Make paired XML defaults/primary text area consistent and verify icon 1013 only accompanies actual file Play. Keep all direct activation/provider/coordinator code unchanged.

Run:
`python -m unittest tests.test_nocturne_action_layout tests.test_netflix_window tests.test_netflix_webshare tests.test_nocturne_fontset_home tests.test_nocturne_natural_text -v`
then `python -m unittest discover -s tests`.
Record focused/full counts, skips and any expected intentional error fixtures. Do not claim native visual correctness without Step 2/Task 2 captures.

- [ ] **Step 6: Independent task review, no commit**

Produce `.superpowers/sdd/2026-11-28-nocturne-action-text-widths/task-1-report.md` and a scoped review package with metric provenance, RED/GREEN, layout combinations, fallback and runtime API evidence. The controller dispatches review; do not commit. Any Critical/Important finding enters regression-tested fix/re-review before final native acceptance.

### Task 2: Native visual/functional width acceptance and whole-range revalidation

**Files:**
- Create external only under `repeat-audit/action-width-probe/` and a new unique `repeat-audit/full-remediation/` final run.
- Update: `docs/verification/2026-11-28-nocturne-full-remediation.md` append only.
- Create `.superpowers/sdd/2026-11-28-nocturne-action-text-widths/task-2-report.md` and final review package.

**Interfaces:**
- Consumes Task 1's reviewed candidate source, native-calibrated label records and Task 8's schema-validated instrumentation.
- Produces fresh pre/post visual evidence, native CTA play/stop acceptance and complete whole-range review material; no production behavior changes in this task.

- [ ] **Step 1: Verify candidate and native layout paths**

Verify source vs isolated-clone deployment hashes and deployment scope, Default font, owned helper restoration, RPC/process cleanup. Capture actual before/after routes for file Play/search, TV detail, movie detail, watchlist/history and paging if the real provider supports them. Do not force focus merely to satisfy assertions or alter real profile data.

- [ ] **Step 2: Manually inspect before/after CTA measurements**

Use image-reading tools on raw fullscreen and local ROIs. Assert complete text and sensible background width for short Play and longer actions, correct file icon/internal padding, no overlapping adjacent CTA, no clipped text and preserved unrelated hero/rail geometry. Compare the actual selected font/control extents to Task 1 metrics. A texture shrink without full usable text-resolution evidence fails the gate.

- [ ] **Step 3: Repeat functional, lifecycle, performance and playback acceptance**

Repeat real navigation/origin-detail Back, saved-query/history where reachable, drain/close/stale negative gates, ordinary file-card Nocturne CTA to real active/time-advancing playback for approximately 15 seconds and `Player.Stop` to real inactive status. Never call harness `PlayMedia`. Re-run Task 8 instrumentation, worker/ACK/focus counts and tests with fresh actual values. Keep earlier datasets pre-change.

- [ ] **Step 4: Project integrity and final independent reviews**

Run `python -m unittest discover -s tests`, external validators, `git diff --check`, source/deployment hash comparison and no-main-profile/RPC/process/font checks. Append raw paths, image findings, actual dimensions, play/stop timing, tests/skips, comparative metrics and remaining caveats to the verification document. No README version/setup edits, archive, release or commit.

The controller performs an independent native/layout task review and then the deferred whole-range final reviewer. Every Critical/Important finding gets a targeted RED→GREEN correction and scoped re-review before declaring the program complete.
