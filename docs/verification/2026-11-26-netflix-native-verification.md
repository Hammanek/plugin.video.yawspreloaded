# Nocturne — native verification record

**Status:** development verification complete; final exact-archive Task 8 acceptance is a separate mandatory gate. This record will be completed with final identifiers. No automatic release, push, merge or main-profile deployment is part of this work.

## Environment and isolation

- Isolated Kodi 21.2 (Omega) / CPython 3.8.15, Windows Store x64, stock Estuary.
- Fresh `kodi-netflix-task4` process clones and portable profiles. No real account, session or production Kodi profile.
- HTTP and artwork are redirected to loopback only. TMDB mutations use synthetic identity `42`; Webshare uses a synthetic token which is neither logged nor transferred into UI URLs/properties.
- Native input is executed via real Kodi RPC/built-ins. Earlier screenshot captures with Chrome pixels are **withdrawn**. Current capture requires `GetForegroundWindow() == owned Kodi HWND`; otherwise it fails instead of saving misleading evidence.

## Functional verification during implementation

- `home-29`: 19/19 PASS, including lifecycle, six lazy rails, watched operation and foreground screenshots.
- `series-15`: 18/18 PASS, including real detail/season/episode requests, current hero, canonical `Verifier Show Original S01E04` search inside the custom results and no second modal or close.
- `webshare-08`: 25/25 PASS, 21 loopback requests, native keyboard, valid files, raw-count paging, info, queue add/remove, history add-to-queue/removal, invalid download-folder validation, one play close and existing file-link resolution. Playback uses synthetic returned links, not real media/account playback claims.
- Earlier `cold-02`: 14/14 PASS for a genuinely absent snapshot, full loading and manual refresh. Earlier `fallback-02`: 14/14 PASS for a failed later watchlist page retaining a usable local snapshot. These are implementation-stage proofs and are rerun when required by the final matrix.

The disposable native harness preserves event streams, requests, process exit, real on-screen PNGs and machine-readable summary under `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\`. These paths are verification locations, not embedded production links.

## Verified regression findings

- A watched service continuation can publish a newer revision before the parent reads it; the provider accepts only a complete authoritative snapshot with revision **at least** the mutation revision and preserves identity/generation guards.
- Public discovery `tv` normalizes to the same `tvshow` branch as the watchlist; series no longer turn into movie searches.
- Native Select routes through the same guarded activation as `onClick`; season/episode rendering updates the hero even without another native focus callback.
- Search origin and Back state synchronize with the pure controller. Stale details do not carry history removal into unrelated search screens.
- Raw Webshare paging follows the unfiltered `raw_count`, not the count of displayed rows. History dedupe uses whole content while deletion gathers actual `download_id` values.
- Nocturne six-digit color values lacked an alpha channel. Logical labels existed while their pixels were transparent. Nav and metadata now use named colors or explicit `FF` alpha. Unsupported `font30` was replaced by existing bold `font36_title`.
- Local textures provide transparent navigation, left/bottom hero scrim, readable card shade, primary/secondary actions and a missing-art placeholder. No mockup/browser image is presented as production output.

## Nocturne geometry

The approved browser design is translated to a 1280×720 WindowXML layout: compact top navigation; full-screen backdrop with a left/bottom dark scrim; readable hero metadata and actions; two rows of landscape `192×120` cards and a red focused outline. Other actions remain context-specific in detail, queue, history or search screens. This does not alter the default Classic UI or global skin files.

## Limits

No claim is made from this development record alone about final exact-archive acceptance, all lifecycle edge cases, real remote accounts, real media playback or downloads, power loss, Kodi 19, other skins/resolutions, Linux/POSIX, ARM, SMB/NFS, arbitrary astronomical glyphs or assistive technology. Unit tests and doubles do not replace real Gate 8 verification. Never print credentials or service tokens in the evidence.

## Final Task 8 acceptance

Pending: exact tracked archive identity, complete final matrix, final log/PNG review, fresh independent whole-branch review and final counts. Until these are recorded as PASS, the exact feature is **not** claimed 100% complete.
