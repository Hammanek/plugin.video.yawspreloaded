# Free playback without complete-download fallback

Approved direction: user approval on 2026-12-26 after the explicit no-complete-download proposal.

## Intent and why

A free user must never wait for an entire file merely because the selected file cannot be played safely before EOF. Instead, preparation ends without playback and explains: **„Tento soubor nelze s free účtem přehrát“**. The previous `v2.4.1` complete-download fallbacks and their documentation need to be replaced, not only hidden in the GUI.

## Goals

- Hand off only a strictly prefix-sized reserve from a known finite total, valid bitrate metadata, measured finite throughput and a safe supported structure.
- Fail without `OpenFile` when metadata is unknown, structure requires EOF, or the calculated reserve reaches the declared total.
- Clean owned cache and preserve GUI responsiveness and Back cancellation.
- Use one specific localized rejection; do not invent an estimate or percentage.
- Release the same processing tests through both Python 3.8 and 3.12 hosted CI.

## Non-goals and anti-goals

- No complete file downloaded as a fallback, including unknown bitrate/size, MKV, MP4 tail/no `moov`, and a rate/deficit target equal to file size.
- No public HTTP proxy, Range/account/bandwidth bypass, invented progressive seek, or playback opened before producer handoff.
- VIP/direct/legacy behavior remains untouched.
- No generic error message for the new explicit free rejection.

## Approaches considered

1. **Chosen: fail unsupported free preparation early.** Stop when a required byte target cannot be smaller than total. Existing lease/error cleanup handles resources; a domain-specific error reaches a dedicated Kodi notification.
2. Retain complete-download fallback under a progress-only message. Rejected because users still wait for the entire file and this violates the request.
3. Hand off with guessed media metadata or incomplete structure. Rejected because it recreates the original unsafe growing-file EOF problem.
4. Play MKV/AVI from simply recognized prefixes without the adaptive reserve. Rejected because recognition alone is not safety evidence.

## Implementation constraints

- Keep immutable numeric/state progress. A dedicated terminal error type is needed; do not encode this condition as a transient `full_download` phase.
- The provider maps only the new unsupported-free exception to a dedicated action status and localized notification. Other producer failures retain existing redaction/behavior.
- Transition existing tests off successful complete-download acceptance while retaining valid progressive AVI and early-`moov` MP4 coverage and all invalid-header/cancellation/ownership checks.
- Correct the two hosted CI test-fixture races independently: initial `total=None` is valid progress and a deliberately serialized callback must not be awaited while held blocked.
- Scope README/technical text, addon news and versioned release notes to the new behavior. A subsequent release requires a new patch version rather than moving the published `v2.4.1` tag.

## Acceptance

- No unsupported case hands off or downloads the complete payload.
- Unknown bitrate/size and MKV stop immediately after necessary response metadata; MP4 can stop as soon as byte readiness requires unavailable tail `moov`.
- Exact Czech message is shown, cache is removed, and no native `OpenFile` occurs.
- Supported AVI/early-`moov` MP4 can still hand off before declared completion and continue downloading under the current owned lease.
- Both Python matrix jobs and release verifier pass on the release candidate; verify installed archive bytes and target commit before any new GitHub release.
