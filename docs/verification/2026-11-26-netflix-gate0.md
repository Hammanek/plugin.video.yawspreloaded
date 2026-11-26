# Netflix alternative UI — Gate 0 verdict

**Date:** 2026-11-26  
**Environment:** isolated Kodi 21.2 / embedded CPython 3.8.15, fresh portable profile, Windows x64  
**Source baseline:** `ddc19eeb32e2ff297c3c9377a7feee86076822d4` plus uncommitted design/plan documents only  
**Verdict:** **FAIL — production implementation is not permitted by the approved stop condition**

## Tested boundary

A disposable add-on, without a service, accounts, credentials or production HTTP clients, ran:

1. ordinary plugin directory through the real `ActionRunner`;
2. one successful `endOfDirectory`;
3. `post_complete` → `RunScript("<absolute local path>")`;
4. a four-argument `WindowXML` instance and one modal;
5. two horizontal poster rails, focused hero and directional input;
6. Back and subsequent explicit activations.

The final fixture run is `full-09`. Machine evidence:

- `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\gate0-result-full-09.json`
- `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\runs\full-09\summary.json`
- `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\runs\full-09\probe-events.jsonl`
- `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\runs\full-09\portable_data\kodi.log`

These are disposable local evidence paths, not packaged runtime dependencies.

## What passed

The following native checks returned PASS in the final run summary:

- actual Kodi version 21.2 and embedded Python 3.8.15;
- script extension registration and absolute-local-path script entry;
- `end_directory_before` timestamp precedes `post_complete_before_run_script`, which precedes `oninit_after`;
- custom window 13000 reached `onInit` with two rails of four cards each;
- Czech title/hero readback (`Příliš žluťoučký 1`);
- Right changed the actual independent `ControlList` selection from 0 to 1 and the hero to `Příliš žluťoučký 2`;
- Down focused the second rail and changed the hero to `Druhá řada 1`;
- first Back closed that script's modal once and did not create a handoff;
- no fixture HTTP requests, no add-on `setInfo` deprecation and no Busy 10138 refusal in the successful initial display.

I opened and inspected all three real 1920×1080 PNGs captured by the Win32/Pillow harness. They show the initial hero, second focused card and second rail focus with readable Czech text. This is visual proof of the disposable fixture only, not a production UI.

## Blocking failure: Back reactivates the root plugin

The final check `one_activation_one_modal_and_no_back_reopen` is **FAIL**.

Chronology from `probe-events.jsonl`:

1. Rows 26–30: Back closes activation `0d0e…`, one `do_modal_after`, one `script_finally`.
2. Rows 31–41: a new root invocation with handle **2** completes and launches `RunScript` **before the harness issues its next rapid activation operation** (the operation timestamp is `1795723790346837000`, later than this second root invocation).
3. Rows 42–49: activation `6201…` constructs another window and reaches `onInit`.
4. Additional root/script entries follow. The row 64 event uses custom window **13001**, showing that another custom modal is active.

This violates the binding requirement that Back close one window once without reopening the root. Repeated Back would continue the reopen cycle. The same class of lifecycle failure had already rejected the older post-completion approach; this new direct-path RunScript variant does not solve it.

Because the activation cycle did not terminate, the harness could not safely complete later handoff/shutdown checks. I stopped only the exact owned clone process outside `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\app`; final return `4294967295` and dependent shutdown/harness FAILs describe that forced termination. The summary's `forced_cleanup:false` is only the harness's internal flag and cannot override the explicit external cleanup record here. No main Kodi process was touched.

## Earlier fixture diagnostics (not production successes)

The retained failed runs document how the final display/control proof was reached:

- `full-01`: constructing a `WindowXML` subclass without passing arguments to the subclass constructor failed before Python `__init__`;
- `full-02`: direct-path script needs explicit `xbmcaddon.Addon("plugin.video.yawspreloaded")`, not implicit `Addon()` context;
- `full-03`–`full-08`: independent list selection, global container behavior and callback ordering were diagnosed;
- `full-09`: correct per-control selection and visual navigation passed the initial checks, then Back/reopen failed the hard gate.

These are throwaway fixture corrections, not alternate production launcher attempts.

## Decision and scope

`production_implementation_permitted=false` in the machine verdict is binding. Per the approved design, Tasks 1–8 were **not started** and no production Python, settings, manifest, localization or README behavior was changed. There is no Netflix-like production implementation to install or use, and no 100% functionality claim is possible.

Continuing would require a new user decision to revise the approved architecture and stop condition. Automatically trying another launcher, keeping a re-opening window or silently falling back to InfoWall would contradict the approved design.
