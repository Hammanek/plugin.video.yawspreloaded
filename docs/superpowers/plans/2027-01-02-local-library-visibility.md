# Conditional Local Library Visibility Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hide Nocturne's Local library navigation when its SMB path is blank and safely leave local screens after that path is cleared, then release 2.5.8.

**Architecture:** Reuse `addon.getSetting`, `_update_navigation`, visibility-aware remote routing and `_show_home`; no new component or setting. Refresh the existing navigation signature after closing Settings, cancel stale local reads and redirect only local screens to Home if the path is blank.

**Tech Stack:** Python 3.8+, stdlib `unittest`, Kodi WindowXML/Settings; existing release and GitHub Pages workflows.

**Spec:** [Conditional Local Library Visibility design](../specs/2027-01-02-local-library-visibility-design.md)

## Global Constraints

- Blank or whitespace-only `local_path` hides control 2009; any nonblank path preserves visibility without network validation.
- Opening/saving Settings reflects both configurations without restarting Kodi. Clearing a path while on `_LOCAL_SCREENS` leaves local content on Home with ordinary focus.
- Preserve nonlocal screens, other navigation, local playback/identity/cache, credentials and Classic mode. No dependency or new setting.
- Release immutable 2.5.8 only after independent actionable-findings review, full tests and live Kodi verification; retain 2.5.7 and older assets.

## Review Focus

- Whitespace, unicode whitespace and missing keys hide Local library; malformed nonblank values do not silently change configuration.
- Changing visibility must reach `_update_navigation` even when labels, screen and navigation geometry are unchanged.
- Left/right navigation from 2005 to 2006 must skip hidden 2009; clearing active local detail/screens must not leave a hidden or invalid focus.
- Reopening settings and callback exceptions/reentrancy must preserve the existing lifecycle/error behavior.
- Default tests must retain a configured local path rather than replacing previous Local-library coverage with the new blank-state branch.

---

### Task 1: Dynamically hide Local library and preserve focus

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: existing `getSetting("local_path") -> str`, `_LOCAL_SCREENS`, `_update_navigation()`, `_show_home()`, `isVisible()`-based route targets.
- Produces: visible control 2009 iff `local_path.strip()` is truthy; no changed public signatures or saved schemas.

- [ ] **Step 1: Write RED tests.** Add `local_path: "smb://server/share"` to the test Addon default. Test that blank and `" \t "` create hidden 2009 and that saving `smb://server/share` through `_open_settings()` immediately shows it. Assert 2006 remains visible. From 2005 the right target is 2006; with a path the existing target remains 2009.
- [ ] **Step 2: Verify RED.** Run focused new `NativeWindowTests` cases; expect control 2009 still visible and routing through 2009.
- [ ] **Step 3: Implement navigation visibility.** In `_update_navigation`, derive configured state with `bool(getSetting("local_path").strip())`, apply it only to 2009 and include it in the navigation signature so unchanged screens still react. Do not change layout, labels or route order constants.
- [ ] **Step 4: Verify initial GREEN and regressions.** Run focused navigation tests and all local-library window tests; expect other controls and existing local navigation to remain green.
- [ ] **Step 5: Write RED clearing/focus tests.** Open a local library screen with the default fixture, set focus to a real grid control, clear `local_path`, invoke and drain `_open_settings()`, then assert Home, hidden 2009 and visible valid focus. Add blank Settings handling on a nonlocal screen proving no Home redirect. Exercise delayed local completion only if the redirect changes its existing invalidation semantics.
- [ ] **Step 6: Verify RED.** Run the new cases and confirm current code stays in the prior local screen.
- [ ] **Step 7: Implement Settings clearing handling.** In the existing `finally`, if the path is blank and screen is in `_LOCAL_SCREENS`, clear pending local read descriptors, invalidate outstanding reads and call `_show_home()`; otherwise call `_update_navigation()` before existing polling. Keep exception propagation and ordinary read refresh unchanged.
- [ ] **Step 8: Verify GREEN.** Run focused `NativeWindowTests`, `LocalLibraryWindowTests`, `DelayedReadWindowTests`, `LocalDelayedReadWindowTests`, `RetainedWindowLifecycleTests` and the complete tests file. Require OK without excluding prior local tests.
- [ ] **Step 9: Commit reviewed implementation.** Commit exact implementation/tests (`feat: show local library only when configured`) after a task-scoped independent reviewer returns 0 actionable findings; if fixes occur, repeat RED→GREEN and review.

### Task 2: Release and publish 2.5.8

**Files:**
- Modify: `addon.xml`, `README.md`, `tests/test_documentation.py`
- Create: `docs/verification/2027-01-02-local-library-visibility.md`
- Deploy: existing verified `v2.5.8` archive and existing Pages publication workflow.

**Interfaces:**
- Consumes: merged, reviewed Task 1 behavior.
- Produces: annotated stable tag `v2.5.8`, immutable GitHub asset, appended Pages catalog and verified shared installation ZIP.

- [ ] **Step 1: RED documentation tests.** Update version assertions to 2.5.8 and add an ordinary-user contract that Local library appears only after saving a nonblank SMB path, reflects clearing without restart and leaves no credentials in visible copy. Verify RED before editing docs.
- [ ] **Step 2: GREEN documentation and verification record.** Update the version news, badge and current ZIP/release instructions; preserve previous-release history. Record exact local fixture and sanitized live evidence, and distinguish no-network visibility from actual SMB playback verification. Run documentation tests.
- [ ] **Step 3: Full verification and review.** Run `python -B -m unittest discover -s tests`, `python -B scripts/verify_release.py` and `git diff --check`; require OK, 2.5.8 and exactly tracked runtime bytes. Use the prescribed `scripts/kodi_live_harness.py` on the backed-up live Kodi 21.2 to verify blank/hide, saved/show, cleared/Home/focus and 2005→2006 without restart; restore no private configuration in logs. Obtain a final independent 0-actionable-findings review.
- [ ] **Step 4: Immutable release.** Create the release-preparation commit, build archive, fast-forward main and push; require hosted Python 3.8/3.12. Tag the verified release commit, publish with ordinary-user notes, attach exact archive, dispatch/tag through the existing shared Pages workflow and verify successful append without changing 2.5.7.
- [ ] **Step 5: Verify public delivery.** Independently check release target/asset, public XML/MD5/ZIP byte identity and both versions. Copy verified `plugin.video.yawspreloaded-2.5.8.zip` to the primary shared checkout; verify byte equality then delete only older installation ZIPs there if appropriate. Finish clean Git checks and explicitly report unverified SMB playback or unattended-update limits.
