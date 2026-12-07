# Retained Window Owner Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Preserve the actual original native Nocturne window owner across playback, with correct current provider/coordinator/runtime behavior and working subsequent input.

**Final architecture:** Production `4d57d4adc2ae95b9ee58d7f2caadb680315f4b78` uses the persistent original-owner path. The default file-playback starter runs on the existing GUI callback and keeps the original modal open; ordinary successful playback does not create/rebind a second restore owner or assign a replay destination. The earlier retained fresh-context rebind remains a reviewed legacy/fallback compatibility path for nonpersistent destinations, with existing four-argument construction/custom-factory behavior intact. **Persistent original-owner production supersedes retained close-and-reopen for ordinary file playback.**

**Tech Stack:** Kodi 21.2 `xbmcgui.WindowXML`, Python 3.11-compatible addon code, unittest, pywinauto/Pillow external acceptance.

**Spec:** `docs/superpowers/specs/2026-12-07-retained-window-owner-design.md` plus the feasible actual-object spike in `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-live\retained-owner-spike-report.md`.

## Global Constraints

- Reuse the actual original window only through the default Nocturne factory; preserve the original native WindowXML base and exact XML layout filename.
- Do not create a second restore owner, invoke `onInit` manually, force focus, relax the closed guard, or change Stopped/Ended pump timing in this work.
- Each restore uses fresh current addon/providers/labels/coordinator/dispatcher/outcome handling/snapshot/resource closer. Do not retain stale provider contexts.
- Custom `window_factory` behavior, arguments and resource ownership remain unchanged.
- All product changes start with a failing regression. Independently review code before live deployment. No merge, push, tag or remote publication.
- No destructive account mutations, physical remote claims, credentials, private stream URLs or persistent diagnostic code.

## Review Focus

- **First/native constructor count:** first construction has exactly four layout args and there is no second restore allocation.
- **Actual identity, not class identity:** restored object must be the original instance, but its providers/coordinator/closer must be current.
- **Resource cleanup:** each environment closes once, including constructor/binder failure and custom-factory branches.
- **Real GUI ownership:** subsequent Back/Search/directions must address the retained live owner, not its former closed state.

---

### Task 1: Retain the actual default window owner

**Files:**
- Modify `netflix_home.py` playback loop/default-factory invocation.
- Modify `yawsp_app/netflix_window.py:create_window` and layout/constructor state only as needed.
- Modify `tests/test_netflix_home.py` and narrowly related lifecycle tests.

**Interfaces:**
- Add optional `retained_window` to default-window creation only. `None` preserves current construction. A supplied supported instance is rebound via `_bind_window_context`; its exact original XML layout is required.
- Maintain existing custom `window_factory` behavior and do not ask it to implement this protocol.

- [x] Add a failing regression against current production `run` + real default `create_window`: assert native construction once and *actual same object* on restore, fresh current providers/coordinators/snapshot/dispatcher and each environment closed once. If existing ownership regressions assert a second restore instance, revise them to stronger retained-instance requirements without dropping fresh-context/cleanup checks.
- [x] Run the regression against the untouched candidate and capture RED caused by a distinct restore owner.
- [x] Track the original retained object through owned `playback_waiter == "restore"` only for the default factory. Rebind it through the current window factory, validate exact layout and do not alter custom-factory reconstruction.
- [x] Add failure/lifecycle/custom-factory controls demonstrating no stale context or leaked resources.
- [x] Run exact regression and `tests.test_netflix_window tests.test_netflix_home tests.test_nocturne_playback`; preserve all four-argument constructor and no-start/error cases.
- [x] Obtain scoped independent source review, then commit only the reviewed lifecycle change.

### Task 3: Persistent-modal owned playback

**Files:**
- Modify `netflix_home.py` default-factory hook injection only.
- Modify `yawsp_app/netflix_window.py` successful playback handoff/start exception handling only.
- Add focused regressions in playback/window tests.

- [x] Add failing regression for a supplied playback starter: successful file resolution calls it exactly once on the GUI callback, keeps the native owner open/initialized and leaves no replay destination. Current code closes instead.
- [x] Add exact legacy controls: absent starter preserves close/destination/custom-factory behavior; starter exception safely notifies without deferred replay, window closure or new query.
- [x] Supply netflix_home's existing `_start_owned_playback` only to the default factory and bind per invocation. Successful resolution uses the starter once on the existing GUI thread. No second modal/lifecycle reset or restored owner allocation in this path.
- [x] Run exact regressions and full relevant playback/window scope; retain all native four-argument and fail-closed retained-fallback controls. Obtain independent review before deploying.
- [x] Natively prove first and second file rows and current-slot playback with real fullscreen video, Stop restoration and subsequent navigation, then natural Ended. Never classify an unfinished start as real playback. Accepted LOCAL_MEDIA_FIXTURE evidence has the natural-Ended visual limitation recorded in the verification report.
- [x] Confirm failure/no-start resolves retain the current files, do not replay/autosearch and close resources once. Continue remaining native acceptance after these gates. Negative paths used separately identified simulation/inert starts, not real-provider failure claims.

### Task 2: Verify restored live-owner GUI behavior (historical retained-reopen track)

**Disposition:** The earlier retained-reopen track passed one row but failed natural second-modal readiness on another and is superseded by Task 3 persistent production below. Its remaining unchecked native reopen steps are intentionally not marked complete or treated as gaps in the final persistent architecture.

**Files:**
- Update external evidence and the acceptance report, not production code unless a newly proven defect exists.

- [ ] Deploy exact reviewed runtime with additive installed-only ID traces, preserving pristine backups and media resolver substitution identification.
- [ ] Prove first-row LOCAL_MEDIA_FIXTURE fullscreen Stop restores the same owner/index 0 and accepts Back/Search plus one saved-query reopen without extra playback/search.
- [ ] Prove second-row index 1 and current-slot index 2 separately, including true rendered video before Stop. Do not use a no-frame substitute.
- [ ] Verify fresh provider coordinator drives the reopen and both environments close once. Run full tests after final source state and, if source is unchanged, reuse the exact complete output rather than running a redundant concurrent copy.
- [ ] Continue natural Ended and the remaining independent acceptance plan only after this retained-owner acceptance is independently reviewed.
