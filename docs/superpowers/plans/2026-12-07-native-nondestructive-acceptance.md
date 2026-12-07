# Native Nondestructive Acceptance Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Complete the remaining native Kodi acceptance of Nocturne on the user's profile, excluding physical remote input and destructive account mutations.

**Architecture:** Drive the real Kodi 21.2 UI with pywinauto and correlate screenshots with privacy-limited, temporary control-ID/focus/action traces in the installed addon. Use real providers for ordinary browsing/search/playback; any separately identified fault injection is nonpersistent, has no account mutation and is never reported as a production provider failure.

**Tech Stack:** Kodi 21.2 Microsoft Store, Python 3.11 test-compatible production modules, Python 3.12 harness, pywinauto, Pillow, standard-library unittest and ZIP/XML tools.

**Spec:** `docs/verification/2026-12-07-nocturne-remote-router.md`, especially its native checklist and the user's exclusion of destructive actions and physical remote testing.

## Global Constraints

- Do not mutate Watchlist, watched state, Queue, download/account history or delete user data. Opening and normal playback of existing content is authorized.
- Do not read, print or persist credentials, account tokens or private resolved URLs. Traces may contain screen/control IDs, selected indices and scroll offsets only.
- Save instrumented installed files before modification. Restore all installed runtime files and `advancedsettings.xml` after testing; remove application-specific traces.
- A screenshot alone is not proof of the exact focused control or number of service calls. Every PASS needs trace, screenshot and where relevant playback/search event evidence.
- A failed or ambiguous automation sequence is not a production bug. Distinguish automation errors, product defects and unprovable states.
- No merge, push, tag, PR or worktree removal without explicit user direction.

## Review Focus

- **Native pre-dispatch focus:** compare action, focused ID and route result, not visual emphasis alone.
- **Async completion:** wait for stable content and retain newer user target across notifications.
- **Identity under slot recycling:** file/card activation must match its current slot target.
- **Exactly-once operations:** count Click/SELECT, searches and playback starts separately.
- **Instrumentation provenance:** label injected failures as simulated and verify final runtime against the packaged ZIP.

---

### Task 1: Reproducible native acceptance harness and navigation

**Files:**
- Create outside repository: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-live\acceptance_harness.py`.
- Create outside repository: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-live\acceptance-ledger.md`.
- Reference: `yawsp_app/nocturne_remote_router.py`, `yawsp_app/netflix_window.py` and both `resources/skins/default/720p/Netflix*Home.xml`.

**Interfaces:**
- Uses existing GUI callbacks `onFocus`, `onInit`, `onAction` and `onClick` for temporary ID-only traces.
- Produces saved PNGs and sanitized trace extracts for subsequent tasks.

- [ ] Verify baseline source commit and relevant tests, back up current installed runtime and user logging setting.
- [ ] Establish reliable plugin launch and stable-content waiting rather than treating fixed sleeps as proof.
- [ ] Exercise top-nav Left/Right boundaries and one activation of every top-level destination without autoplay.
- [ ] Exercise Home first empty/inert rail, hero, every visible card CTA, CTA boundary directions, More Up/Down/L/R, Show More activation and restored identity.

### Task 2: Search, utility, pagination and file identity

**Files:**
- Reference live Search/files rendering and `tests/test_netflix_webshare.py` native matrix.

- [ ] Exercise new Search, SELECT during loading, existing Search retry and utility destinations without account mutation.
- [ ] Exercise visible Search utility actions and Back to the prior Search presentation without a redundant query.
- [ ] Exercise first and second file-row Enter separately: exactly one activation, no duplicate search, correct restored row.
- [ ] Exercise PageUp/PageDown, wheel and scrollbar/focus recovery followed by Enter on the current slot target. Stop any started playback.
- [ ] Exercise long file labels, right-aligned sizes, six-column card layouts and a partial final row in available data.

### Task 3: Details, seasons, episodes and Playback outcomes

**Files:**
- Reference `yawsp_app/netflix_window.py` presentation history and `yawsp_app/runtime.py`.

- [x] Reach a series with seasons/episodes available and exercise detail → season → episode → files and exact Back layers.
- [x] Play and Stop one file, verify one start and restored snapshot without autoplay.
- [x] Seek near the end of a short available file and verify natural Ended restoration without autoplay; if no safe short file is available report the exact limitation.
- [x] Exercise an unresolved/failed stream through a clearly labelled nonpersistent fault injection if no natural failure occurs; verify message and stable retry/file target. Also complete the inherited Task 2 Search RETRY acceptance on the same Search query/page/sort through the real GUI, with explicitly simulated failure if no natural failure occurs.
- [x] Exercise silent/no-start handling and verify no unwanted restore; distinguish injected behavior from real-provider evidence.

### Task 4: Settings and asynchronous focus

**Files:**
- Reference `yawsp_app/nocturne_operation_coordinator.py` and installed real GUI only.

- [x] Open Settings during pending reads on Queue/History, return and verify required reads complete without autoplay or unintended account mutation.
- [x] Exercise Settings return on Home/Movies/Series/My List/Search/files/seasons/episodes as available; do not change account settings.
- [x] Deliberately move to newer top-nav or CTA targets while reads complete and verify late completions do not steal focus.

### Task 5: Native timing, second XML runtime and closeout

- [x] Exercise click-only, Click → SELECT, missing echo and fresh Enter around the correlation window using visible Kodi actions; record observed outcomes without treating 250 ms as a measured native universal constant. Completed with exact limits: click-only, real echo and fresh Enter passed; usable-token late missing-echo and true action-only variants were not naturally producible and remain INCONCLUSIVE.
- [x] Exercise the alternate Netflix XML variant if it can be selected without persistent account-facing settings changes; otherwise record a precise, static/runtime blocker. Normal Store font selection remains BLOCKED; a separate fresh FORCED_STRUCTURAL_XML run passed structural construction/navigation/close only, not production typography or normal selector behavior.
- [x] Restore every instrumented file and user logging configuration; compare final installed runtime content to the accepted ZIP, accounting only for normalized text line endings. Full 98-file pristine restore plus 42 compile checks completed; final ZIP installation comparison separately verified all 60 runtime members exactly, original advancedsettings hash and no diagnostic/fault/fixture markers.
- [x] Run the complete test suite, update verification documentation with PASS/FAIL/BLOCKED evidence, review any production change and regenerate the local ZIP only if source changes. Production remained 4d57d4; complete 1266-test suite passed with 3 skips, documentation was committed, and a fresh 60-member ZIP was generated and independently verified against HEAD.
- [x] Keep the externally managed worktree intact and report remaining limitations explicitly. Worktree remains detached and unmerged; physical remote/TV, destructive actions, ordinary provider-hosted playback, normal alternate-font selection and the precise timing/CTA observation limits remain documented.
