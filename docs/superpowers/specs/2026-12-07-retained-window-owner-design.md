# Retained native window owner design

## Goal

Preserve one native Nocturne window owner across playback so Kodi cannot deliver restore initialization or subsequent input to a closed original Python wrapper.

## Evidence and constraint

Stopping fullscreen playback closes the original native window correctly. Kodi later initializes a Nocturne layout for a restored instance but can send `onInit`, focus and subsequent actions to the closed original wrapper. A fixed Stopped pump repairs one case only. Retaining the Python type and refreshing its constructor context allowed natural snapshot restoration of the first row, but subsequent input still targeted the closed wrapper. These local approaches did not solve the owner lifecycle. The user explicitly approved a broader retained-owner change, including a fresh coordinator and provider lifecycle.

## Chosen approach under evaluation

Retain the *actual original window instance* for a restore and bind fresh current resources to it before another native modal entry. The instance receives a new coordinator, provider/runtime context, dispatcher, outcome handler and presentation snapshot. The existing closed guard stays intact while the window is closed. No manual `onInit`, forced focus, direct `onInit` simulation, or extra timer is permitted. Each independently built environment has exactly one resource closer.

## Custom factories and layout

The retained-owner protocol applies only to the default Nocturne window that explicitly supports its lifecycle binder. Existing injected/custom `window_factory` behavior remains on its current legacy reconstruction path: their accepted keyword arguments, resource ownership and callback behavior must not change. Do not call a binder on an arbitrary custom wrapper. The retained instance must also keep its original XML layout and native WindowXML base; a new layout is not permitted during reuse.

## Alternative rejected for the first experiment

Starting playback while leaving the original modal visible requires moving `player.play` into GUI action handling and changing event/wait coordination. It would be a broader concurrency/UI-architecture change. Preserving the Python type without preserving its actual owner was already shown insufficient.

## Tolerated spike and stop conditions

The approved first experiment is installed-only instrumentation. It reuses the real original NativeNetflixWindow after `doModal` returns, binds the new context and asks Kodi to re-enter a modal naturally. The `closed` and `initialized` state may be reset by a dedicated lifecycle binder; onInit itself must remain native-delivery driven. If Kodi merely returns immediately, blocks, leaves `initialized=0`, routes input elsewhere, or rejects reuse, the experiment fails. Calling `onInit`, forcing focus or allowing the closed guard to process input are not acceptable continuations.

## Required production results

1. The actual original owner is reused; no restore constructor creates a second native owner.
2. Natural initialization and snapshot restoration preserve exact file/card identity and grid offset.
3. A fresh active coordinator/provider context and dispatcher drive restored reads; no worker uses the old coordinator.
4. Current addon, labels, private handoff and resource closer match the restore environment; old resources close exactly once and current resources close exactly once at final exit.
5. Subsequent Back, Search and directional input reaches the restored live owner, with no stale closed-window callbacks responsible for routing.
6. Existing construction/custom factory semantics and no-start/error/abort behavior remain unchanged.
7. If the retained modal cannot initialize naturally, production implementation stops and evidence is reported rather than simulating initialization.

## Persistently live owner — selected after retained-reopen failure

Production retained reuse completely passed one row but a second row did not naturally initialize its second modal. A further installed-only spike proved a stronger retained-owner model: invoke real playback from the existing successful action callback on the GUI thread while keeping the original modal initialized and open. Actual fullscreen displayed, and Stop automatically exposed the same exact live row with working direction and Back actions. No second modal, restore constructor, lifecycle reset or snapshot handler was involved.

The production design therefore uses an explicit playback-starter hook on the default Nocturne window. After successful resolution, this default path starts the owned player exactly once on the GUI thread and does not assign a replay destination or close the original modal. Legacy custom factories retain existing reconstruction/retained fallback contracts and existing safe retained behavior is not removed. Resolve/start failures show a safe notification and retain the current file presentation; they do not trigger another owner reconstruction or another search. Native viewport teardown/show behavior is left to Kodi rather than delegated to a concurrent GUI-creating observer. Startup exceptions must not leave a deferred playback destination that would replay on later modal exit.

For this truly persistent model there is no per-playback restore environment: the current context lives through the modal/playback lifecycle and closes once at eventual exit. Existing freshly rebound contexts for fallback retained reconstruction retain their tested independent lifecycle. Unit tests must not replace actual proof of native rendering, Stop, Ended and follow-up keyboard behavior.

## Tests to add after a valid native feasibility experiment

- Unit regressions for retained owner identity and fresh per-restore contexts, with strict four-layout-argument construction when constructing first instances.
- A local-video fullscreen Stop and a natural Ended each restore the correct file/episode target and accept subsequent keyboard navigation.
- First and second file-row separately restore and remain navigable, without duplicate search/play or automatic restore on silent/error/abort outcomes.
- Existing all-suite checks and independent source review precede any local commit or regenerated ZIP.

## Final production disposition

Production commit `4d57d4adc2ae95b9ee58d7f2caadb680315f4b78` implements the **persistent original-owner** design: ordinary successful default-window file playback starts on the existing GUI callback, keeps that original native modal open and uses no second restore constructor, rebind or deferred replay destination. This is the accepted ordinary production path and **supersedes the earlier close-and-retained-reopen experiment** described above. The independently reviewed retained-rebind implementation remains only as the legacy/fallback compatibility path for destinations that still reconstruct a window; it is not re-entered for the accepted persistent starter path.

Native `LOCAL_MEDIA_FIXTURE` evidence accepted Stop restoration for 5800/5801/current-slot 5802 and behavioral natural Ended, subsequent input, exact Back layers and isolated simulated/no-start negative cases. Ordinary provider-hosted playback, provider uptime and physical TV/remote behavior remain unverified; the natural-Ended case has no separate fullscreen PNG. These limits do not change the production architecture selection.
