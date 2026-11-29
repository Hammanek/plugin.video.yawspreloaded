# Nocturne primary playback, plot clipping and proof-of-video — design

Date: 2026-11-28
Status: proposed
Workspace: existing isolated `8ce1a2` worktree, detached HEAD managed externally

## Intent and evidence

Restore the real Nocturne file→detail→`Přehrát` path so it opens Kodi's player, remove the visible clipped fragment of a third plot line and produce a valid native proof of actual playback. The current runtime was reproduced with both an instrumented window runner and an unmodified production `RunScript`; no synthetic provider data will be used for native acceptance.

Baseline before edits: **878 unittest cases passed, 3 skipped**.

## Goals

1. Preserve the existing single-close and returned `destination` behavior. Only a file play destination belonging to this addon changes from `Container.Update` to `PlayMedia`.
2. Leave directory, media search, trailer and all non-play destinations on `Container.Update`. Never print or persist a play URL, token or credential.
3. Keep the Nocturne plot to complete rows without a clipped fragment; do not move CTA, rail coordinates or Classic layout.
4. Add failing-first regression coverage through the public `netflix_home.run()` dispatch path and for the Nocturne textbox geometry.
5. Re-run actual production `RunScript` on the isolated real-profile clone, require real playback advancement through 15 seconds and invoke `Player.Stop` in `finally`.
6. Replace the video-only invalid-black `PrintWindow` result with an ownership-guarded fullscreen DWM capture outside the production repository.

## Non-goals and anti-goals

- No redesign of the Nocturne window lifecycle, plugin resolver, queue, history, downloads, watchlist or Classic layout.
- No blanket replacement of `Container.Update` and no conversion of other destinations to playback.
- No synthesized account data for native acceptance, no query/history mutations and no full media download.
- No capture of another process, another monitor or an overlaid desktop region merely to obtain a nonempty PNG.
- No commit, merge, tag, push, release, installer, permanent archive or README release preparation.

## Approaches considered

### A — selected: dispatch only actual addon play destinations through `PlayMedia`

`netflix_home.run()` preserves doModal, single-close, resource/font cleanup and returned destination. Parsing the destination chooses `PlayMedia` only when all of these hold:

- `plugin` URL scheme;
- authority equals `plugin.video.yawspreloaded`;
- decoded `action` parameter is exactly `play`.

Every other value retains `Container.Update`. Invalid or duplicate action values do not opt into playback. The raw URL is never logged. This is the smallest change and uses the command that actually opened the real backend in the completed diagnostic.

### B — rejected: call `RunPlugin` directly from `_primary`

This would keep Nocturne open underneath the player and change the intentional close-once contract. It gives the file detail a new lifecycle and does not address the already proven returned-destination boundary as narrowly as A.

### C — rejected: broaden videos or enlarge/reflow the whole hero

Moving CTA and rails or changing Classic to fit more plot text would create broad layout risk unrelated to the functional handoff failure. The requested repair is limited to the production default Nocturne presentation and its native proof.

## Implementation outline

### 1. Playback destination dispatch

In `netflix_home.py`, add a narrowly scoped destination-command selector using existing Kodi-compatible urllib parsing. `run()` formats and executes that selected command unchanged apart from the selector. It still returns the original destination and performs resource/font teardown in current order.

Unit tests first demonstrate:

- the real addon `action=play` destination reaches `xbmc.executebuiltin` as `PlayMedia` while still being returned;
- search/other actions, another addon authority, a non-plugin scheme, a malformed/duplicate play action and ordinary containers remain `Container.Update`;
- no sensitive destination is logged;
- existing lifecycle, scope and `netflix_webshare` close-once tests stay green.

### 2. Complete plot rows

Only `resources/skins/default/720p/NetflixFontsetHome.xml` control `1004` changes. The currently declared plot metrics are size `18`, `linespacing=1.136`; two lines total `40.896` logical pixels. **41** is the evidence-driven starting height intended to contain two complete rows and eliminate the third-line fragment while retaining the nine-pixel gap before CTA at `y=329` (`278 + 41 + 10 = 329`). If actual native glyph bounds refute that value, the builder may make the smallest metric adjustment within the existing 45-pixel allocation and record the evidence.

Classic `NetflixHome.xml`, CTA and rail positions remain unchanged. Add geometry coverage for the selected height and compare a real long plot before/after; a source-only assertion does not substitute for the PNG review.

### 3. Ownership-guarded native video proof

The external `capture_owned_window.py` helper keeps the current owned-PID and foreground checks and the existing valid GUI `PrintWindow` method. Only the specific rejected all-black DirectX result falls back to DWM `ImageGrab`:

- foreground HWND must still belong to the owned clone PID;
- obtain client rectangle and translate its origin to screen coordinates;
- require exact 1920×1080 client bounds occupying the primary screen at `(0,0)`;
- refuse partial, background, off-screen or other-monitor coverage;
- capture exactly that client rectangle and reject an invalid all-black image;
- persist PNG size/hash plus an explicit capture method distinguishing DWM from `PrintWindow`.

No production dependency is added. The external Python environment already provides Pillow. The fallback does not silently replace unrelated errors and does not weaken ownership/pixel validation.

## Verification and acceptance

1. Focused tests show RED before each production fix, then GREEN after that fix.
2. Full Python suite passes without regressions; compare count and explicit skips with the clean baseline.
3. Existing native-layout/static resource checks pass.
4. Deploy only the changed runtime files to the external isolated clone, preserving the first audit's evidence and never changing the main Store profile/install.
5. Use the ordinary, unmodified production `RunScript` with a real watchlist movie → Webshare file detail → `Přehrát`; do **not** issue a diagnostic `PlayMedia` bypass in acceptance code.
6. Require active video and `player.getTime()` advancement. Measure 15 seconds from confirmed playback, call `Player.Stop` in `finally`, and require inactive player afterward.
7. Capture a real movie/long-plot PNG and a DWM video PNG at **1920×1080**, review both, and record any residual limitation rather than claiming a pass from nonblack pixels alone.
8. Verify clone/source runtime hashes after deployment, SQLite `quick_check`, no download/queue/history/settings mutation commands, original font restoration, RPC/process shutdown and unchanged primary profile as far as the existing evidence permits.

The work is accepted only with native evidence that the ordinary Nocturne CTA—not a test-only bypass—starts and stops real playback, a clean full plot ending, and either a valid reviewed video image or an explicitly reported remaining capture limitation.
