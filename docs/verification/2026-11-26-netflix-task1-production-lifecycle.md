# Netflix Task 1 — production launcher and lifecycle verification

**Date:** 2026-11-26

**Environment:** isolated Kodi 21.2, embedded Python 3.8.15, Windows x64, fresh profile per scenario

**Verdict:** **PASS** for the Task 1 launcher/lifecycle contract; not a completed Netflix content UI

## Source and deployment

The harness copied current production runtime files from the task worktree to a disposable portable profile. `source-identity.json` records their hashes and worktree status. `main.py` and `netflix_home.py` were observed through thin test wrappers; the original `netflix_home.py` logic was retained as `production_netflix_home.py` and executed. No account, real credentials or real remote requests were used. The Kodi executable SHA-256 matches the previously approved Kodi 21.2 clone.

Evidence root:

```text
C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task1
```

## Native corrections made before the final passes

- Kodi rejected `values="classic|netflix"` combined with localized `lvalues`. The production select now uses standard index storage `0=classic,1=netflix`, while `netflix_requested` also accepts logical `netflix`.
- Simultaneous root invocations initially both read empty state and launched two windows. An existing OS/RLock adapter now protects only the lifecycle read/write critical section. Final concurrent decisions are `launch` and `wait`; RunScript/GUI execute outside the lock.
- Root navigation timing and restore reinitialization were separated into fresh-profile scenarios. Restore may call `onInit` again on the same native object; this is not a second constructor or second `RunScript`.

## Startup scenario: `startup-08`

Command:

```powershell
python C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task1\run_task1.py startup-08
```

Result:

```text
verdict: PASS
checks: 17/17
window_count: 1
modal_exit_count: 1
script_attempt_count: 1
request_count: 0
return_code: 0
forced_cleanup: false
```

Verified behavior:

- rapid pending startup creates one window and one RunScript, not two;
- first Back produces `exited`, consumes it in a subsequent root, and presents the non-action closed row without reopening custom GUI;
- clean Kodi exit and zero network requests.

Inspected real PNGs in `runs\startup-08`:

- `01-production-placeholder.png`: native custom placeholder `Starting Netflix-like mode`;
- `02-closed-native-state.png`: ordinary native closed state `Netflix-like mode was closed` with no second custom window.

## Recovery scenario: `recovery-11`

Command:

```powershell
python C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task1\run_task1.py recovery-11
```

Result:

```text
verdict: PASS
checks: 19/19
window_count: 1
modal_exit_count: 1
script_attempt_count: 2
request_count: 0
return_code: 0
forced_cleanup: false
```

Verified behavior:

- one injected constructor failure publishes `exited` and does not construct a stale window;
- consumption of that failed activation is followed by a fresh explicit retry;
- one successful window object is then constructed;
- a duplicate root during `running` takes `restore`, executes `ActivateWindow(13000)`, and returns to that same object without another `RunScript`;
- two `onInit` observations share one activation ID and one `window_constructed` event because native restore reinitialized the same instance;
- closing causes one modal exit, consumes `exited`, and exits Kodi normally with zero HTTP requests.

Machine evidence:

- `task1-result-startup-08.json`
- `task1-result-recovery-11.json`
- `runs\startup-08\summary.json`
- `runs\recovery-11\summary.json`
- `runs\startup-08\probe-events.jsonl`
- `runs\recovery-11\probe-events.jsonl`

Earlier failed attempts remain in the same disposable evidence tree for diagnosis; they are not final-pass claims. The two named JSON verdicts are canonical for Task 1.

## Scope limit

Task 1 covers opt-in settings, launcher registration, process lifecycle, pending/running/exited handling and placeholder WindowXML. Movie/watchlist/Webshare content, final poster rails and handoff interactions belong to later tasks and are not claimed verified here.
