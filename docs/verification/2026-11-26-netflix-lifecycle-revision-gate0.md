# Netflix lifecycle revision — disposable Gate 0 evidence

**Date:** 2026-11-26

**Environment:** fresh isolated Kodi 21.2 / embedded CPython 3.8.15, Windows x64

**Status:** revised throwaway lifecycle candidate **PASS**; not production implementation

## Why a revision was needed

Initial Gate 0 (`full-09`) proved custom rendering/navigation but failed when Back automatically invoked root and created another custom window. The initial verdict is retained in `2026-11-26-netflix-gate0.md`; no evidence was rewritten.

Two bounded alternatives were then tested without a Back loop:

| Run | Candidate | Root count after Back | Custom windows after Back | Verdict |
|---|---|---:|---:|---|
| `exit-back-01` | close + `Action(Back)` | 2 | 2 | FAIL |
| `static-root-01` | static cacheable root item | 2 | 2 | FAIL |

Evidence is preserved in `runs\exit-back-01\summary.json`, `runs\static-root-01\summary.json` and their `probe-events.jsonl`. Neither alternative prevents Kodi directory reactivation.

## Revised candidate and final run

The final disposable fixture adds only process-scoped `pending/running/exited` state in `xbmcgui.Window(10000)`, reentry suppression and restoration of the already constructed native window at id 13000 after a concurrent root. It has no service or background thread.

Command:

```powershell
python C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\run_state_gate.py state-03
```

CLI result:

```text
verdict: PASS
failed: []
window_count: 3
modal_entry_count: 3
modal_exit_count: 3
request_count: 0
return_code: 0
forced_cleanup: false
```

Independent summary count: **26/26 checks PASS**.

The exact file `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\runs\state-03\summary.json` contains, among others:

- `duplicate_root_restores_existing_window_without_new_instance`: PASS;
- `auto_reentry_consumes_exited_without_new_gui`: PASS;
- `consumed_reentry_allows_new_explicit_window`: PASS;
- `second_close_is_also_bounded`: PASS;
- `second_back_does_not_reopen`: PASS;
- `one_canonical_handoff`: PASS;
- `handoff_does_not_create_another_modal_or_duplicate`: PASS;
- actual Kodi 21.2 / Python 3.8.15, clean process exit, no forced cleanup and zero HTTP requests: PASS.

Suppressed lifecycle observations include one `running` duplicate followed by three consumed `exited` reentries. Three explicit custom-window sessions are intentional and each has one modal entry and exit; no fourth/duplicate GUI appeared.

## Earlier state-run diagnostic boundary

`state-01` intentionally exposed that simply suppressing a running root without focus restoration strands the original custom window: its JSONL records cross-interpreter `running`, but external activation stole focus before Back. `state-02` removed only that artificial concurrent action and passed the basic session matrix. `state-03` added the actual `ActivateWindow(13000)` post-completion restore and passed with the concurrent action included. This is why running-state focus restoration is part of the candidate, not optional polish.

## Scope and limits

- The visual custom rails had already been manually inspected on real PNGs in `runs\full-09`; the revised lifecycle candidate changes launch/reentry behavior, not that fixture's poster layout.
- No pending-expiry, production addon or real account behavior is claimed from this spike. Those remain required in the revised design/plan.
- This was a disposable fixture outside the runtime source. There are still no production `netflix_home.py`, custom settings, manifest or UI modules.
- The exact production launcher/lifecycle must pass a new native matrix after TDD. The Gate 0 PASS permits planning that implementation; it is not evidence that the full add-on is now functional.
