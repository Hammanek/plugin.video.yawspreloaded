# Free Webshare buffered playback design

## Intent

Enable Nocturne playback on a Webshare account without paid VIP by using the same ordinary, throttled download that already works in Chrome. Do not pretend that a free CDN URL is seekable. Play an owned local buffer only after enough of that local copy exists, and wait for the complete copy when the media format requires it.

The immediate reproduction is the 30-second public MP4 with ident `YaXKCzQDic`, size 1.69 MB and bitrate 474 kb/s. The user's actual account reports `vip=0`.

## Verified facts and root cause

- The published 2.3.4 direct URL playback fails in FFmpeg with `CDVDDemuxFFmpeg::Open` in about two seconds, before bandwidth could be the cause.
- `user_data` returns `vip=0` and `vip_days=0`.
- For the small test MP4, an ordinary `GET` without `Range` returns `200 application/octet-stream`, the declared 1.69 MB length and a real `ftyp` header. This succeeds with the actual free token, with the production `device_uuid`, and independently with the exact browser request.
- A request for `Range: bytes=...` on that same link redirects to a Webshare HTML page with `error=UNKNOWN`.
- The successful Chrome download request has no `Range` header. It uses `file_download`, `force_https=1`, a device UUID and display dimensions. The public Webshare frontend calls the same official `file_link` endpoint used by the add-on.
- This is not a proof that `Range` can be spoofed to obtain free seeking. Free download bandwidth and lack of resumability remain in force.

## Chosen approach and rejected alternatives

### Chosen: full-download producer plus locally played buffer

Start one normal full-file download without `Range` into an add-on-owned temporary file. A local consumer hands that file to Kodi only when content and readiness checks allow it. While downloading, playback sees only bytes actually present locally. After Stop, natural end, a start failure, cancellation or Kodi shutdown, close the buffer producer and remove only its owned files.

### Rejected: full download before every playback

It is simpler and can be a useful fallback mode, but involves the same wait even for media whose headers are available near the beginning. The user explicitly selected progressive local playback after hearing this tradeoff.

### Rejected: direct-link parameter/header tweaks, fake Range or fake VIP

Reproduction already showed the successful distinction is the absence of `Range`, not a missing cookie, device size, `video_stream` versus `file_download`, anonymous versus free authentication arrangement, or a faster account. These would conceal the actual constraint and would not reliably change Kodi seeking behavior.

### Rejected: a public HTTP translation proxy

Opening a network listener for translated remote seeking adds an unnecessary security surface and can accidentally advertise fabricated ranges. No local or remote HTTP server is required for this feature.

## Scope

### Goals

- Cover the Nocturne Webshare Play action used in the user's Kodi profile.
- Keep default/VIP direct playback behavior unchanged when a verified `user_data` response reports VIP access.
- For a verified free account, download and play an owned local file without sending `Range` to Webshare.
- Start before full download only for media whose necessary opening metadata is already locally available; otherwise continue downloading and invoke native playback only after the complete local file exists.
- Validate the initial media signature and declared byte count. Do not ever feed an HTML `UNKNOWN` page or a partial/truncated declared download to the player as if it were valid media.
- Preserve the existing native restoration of the originating file list, focus and scroll position after Stop.
- Ensure cancellation, error paths, natural end and Kodi shutdown all close the response/worker and invoke idempotent, narrowly scoped cleanup.
- Exercise real free playback and file information in the user's Kodi 21.2 profile before declaring the experiment successful.

### Non-goals

- No acceleration, concurrent fetchers, bandwidth-limit bypass, account-tier spoofing, CAPTCHA bypass, waiting-time bypass, resumability bypass or removal of Webshare ads.
- No claim that a remote free URL supports direct streaming or seeking.
- No new public HTTP server and no permanent download-folder placement.
- No silent changes to Webshare queue/history membership beyond the service's normal download history.
- No changes to playback for other services, unrelated UI behavior or the 2.3.4 release metadata.
- Legacy UI can retain the current direct resolver in the first implementation; the user-facing free capability being tested is the Nocturne path. It must not be advertised as a verified legacy-UI capability.

## Account selection

`WebshareClient.revalidate()` already fetches and validates `user_data/vip`, but currently discards it. Preserve the existing token-return API and expose only a minimal non-secret account-capability value set from the same response. Do not log usernames, IDs, tokens or URLs.

- `vip=0` selects the new buffer path for Nocturne Webshare Play.
- `vip>0` selects the existing direct URL path.
- Unknown/unavailable capability must not silently relabel free as VIP. Authentication and validation failures still fail closed through existing typed failures.
- Do not infer the account tier from a CDN hostname.
- No additional periodic account-data request is needed merely to make this routing decision.

## Buffer component boundary

Add a Kodi-independent buffer component with injected HTTP/session, filesystem and cancellation/wait primitives. Keep it separate from credentials, private URL handoff formatting and native Kodi controls. The production composition injects a worker HTTP session containing the same privacy-preserving headers as other Webshare jobs.

A buffer instance owns exactly:

- its generated opaque instance identifier, never the user's filename as a directory name;
- a dedicated directory below the current add-on profile's free-playback cache;
- the source filename's validated media extension for the temporary local file;
- one HTTP producer/response and one worker;
- the currently reported number of durable bytes, source completion/error state and a condition used by readiness/cancellation;
- the readiness decision for that media format;
- a close/release operation that is idempotent and can be called more than once.

Only one coherent free playback operation may be active per Nocturne activation. A fresh Play decision must either own the single lease or reject cleanly. Do not let close of a UI window silently leak an orphaned producer.

A final builder choice is whether the buffer owns its thread directly or uses a narrow dedicated download job adapter. Any use of the existing `DownloadJobManager` must preserve its conflict/copying semantics and independent worker session. The ordinary Download CTA is not changed.

## Download protocol

1. Authenticate and resolve the URL using the existing official `file_link` path.
2. Start a streaming `GET` without a `Range` header, using the supported download type and existing device identity. Do not issue a second revalidation just to add display metadata; it is not needed for the demonstrated free-token success.
3. Validate HTTP status before writing anything.
4. Stream bounded chunks to the owned temporary file using all-write progress checks. Update consumer-visible durable progress only after data is successfully written.
5. When a timeout permits, response close/cancellation must wake readiness waiters. Do not leave the GUI or a cleanup thread waiting indefinitely for a condition notification.
6. On natural EOF, compare bytes written with the declared `Content-Length` when supplied. A mismatch is a download failure, not a successful media playback.
7. Close response, session/file handles and deliver a typed terminal state to the readiness logic. Sanitize errors: no credentials, query strings or definitive playback URLs in logs or reports.

Content verification cannot rely on the server saying octet-stream alone. Use the source extension and initial bytes to reject HTML/XML responses. Recognize at least MP4 `ftyp`, Matroska EBML and AVI RIFF/`AVI ` forms. An unknown signature prevents early playback and fails closed with a normal user notification.

## Readiness and incomplete media

The implementation must not rely on a fixed sleep or pretend that every video can start after a few KiB.

- Before handoff, at least one complete, recognized header signature must already exist locally.
- For MP4, locate the complete `moov` box in the locally downloaded bytes before handing over the partial file. If it is not available by declared completion, the complete file is the handoff condition. No seek to a remote free endpoint may be attempted to fetch `moov`.
- For MKV/AVI, a minimal structurally valid initial signature plus enough readable initial data may allow early local handoff. The implementation's exact threshold and validation are its own tested choice, subject to the live proof. It may conservatively wait for full completion if it cannot prove a local start will work.
- A download error before readiness fails the attempt without opening the player. A failure after native playback starts stops consumer readiness/events and leads to cleanup; the player's own Stop/error handler must still drive the original restore path.
- Waiting for readiness runs on the existing action worker, not the Kodi GUI thread. Back/abandonment must cancel the wait and owned producer without a misleading error toast after the user has left the screen.
- Large MP4 files with `moov` at the end can therefore take as long as a full download at the free rate. This limitation must be shown in documentation and release notes, not hidden.

## Playback lifecycle and resource ownership

The existing private handoff must remain one-use and must never put the definitive remote source URL into cloneable action receipts or logs. Transport a playback lease together with the already private `ResolvedPlayback`; public result rendering still receives only a local path and display name.

The activation-level playback loop in `netflix_home.py` is the eventual lease owner:

- The Nocturne action worker creates/downloads the buffer and hands the local path plus lease through the existing private one-use channel.
- If the outcome is stale, superseded, rejected or the window abandoned before native start, the lease is released immediately rather than left in a discarded private payload.
- `_start_owned_playback` still invokes Kodi only once per Play. Do not restart playback to work around a format failure.
- `wait_for_playback_return` (or its direct-start equivalent) is followed by lease release on every return path: Stop, natural end, player error, never-started timeout, abort, exception and restore.
- A restore of the Nocturne window does not inherit the old playback's source download. A later deliberate Play creates a fresh lease and fresh URL resolution.
- Closing an ordinary provider/UI resource scope does not prematurely kill a producer already transferred to the activation's active playback lease. The activation releases it after the playback decision.
- Worker close and file removal must not race each other or remove a path being consumed. Narrow synchronization should make one owner responsible for teardown, with no deletion of arbitrary files outside the owned UUID directory.
- On another startup, stale artifacts from a prior crash may be deleted only under the owned free-playback cache with the exact generated naming convention and an explicit conservative age bound. Ordinary downloads and user files are never swept.

## UX and compatibility

- The existing operation loading presentation remains active while readiness is being established; avoid blocking or rebuilding the native grid each chunk.
- Do not report successful playback until Kodi actually starts the local file.
- A free-specific preparation message may indicate a temporary local copy is being prepared. No percentage readout is required for the first version.
- Existing authentication, unavailable-file, download-error and cancellation notifications remain distinct enough that the user is not told free bandwidth is the cause when the downloader actually failed.
- No paid Webshare behavior is live-tested on a paid account; preserve it by unchanged code paths and unit contracts instead of claiming a paid-account live test.
- The previously accepted `file_info` fix is a separate commit and must remain intact even if the buffer experiment is rolled back.

## Test-first implementation and acceptance

### Unit/integration tests (new failures before implementation)

1. Account mapping: `vip=0` selects buffering, VIP preserves direct behavior; capability/token/URL/header values are not exposed in logs.
2. Producer uses no `Range` request and closes response/file/session exactly once on completion, rejection, cancellation and exception.
3. Valid MP4/MKV/AVI bytes are recognized and HTML/malformed prefixes are never accepted as media.
4. Readiness rules do not allow early MP4 handoff before a complete usable `moov`, but allow proven early-stream cases; incomplete media falls back to full completion.
5. Short writes, wrong declared length and early EOF fail rather than start playback.
6. Back/cancel before readiness wakes consumers and calls cleanup exactly once; stale/superseded private outcomes clean up too.
7. Stop/natural end/error/abort releases ownership and closes producer before removing owned files. Files remain usable while native playback is active.
8. Existing direct resolver, single playback start, restoration snapshots and ordinary Download CTA contracts stay green.
9. Crash-stale cleanup matches only owned stale buffer artifacts and leaves lookalike user files untouched.

Run the complete existing `python -B -m unittest discover -s tests`, then `git diff --check` and `python -B scripts/verify_release.py` without producing or publishing a release.

### Live Kodi acceptance

Using the actual `vip=0` profile and documented live Kodi harness:

1. From the current real file list, confirm the already fixed **Informace o souboru** dialog for the selected file and Back without errors.
2. Navigate/search to the identified small 30-second MP4 rather than using high-bitrate 4K evidence for a bandwidth conclusion.
3. Start Play once. Verify from `kodi.log` and screenshots that Kodi actually reaches decoded local video/PIX output, not merely a closed add-on window. It must not open the HTML redirect as media.
4. Let playback run long enough to distinguish buffering/no video/freeze from real playback. Compare prepared local byte count and visible playback behavior as appropriate without logging the source URL.
5. Stop after real progress. Verify that the original file row, hero and scroll offset are restored, no second playback begins and no traceback/error is logged.
6. Confirm owned temporary artifacts and producer state are cleaned after Stop, while any preexisting lookalike file is untouched.
7. If this test fails, sync only the known-good baseline files back to Kodi and report exactly which stage failed (download, readiness, native open, playback continuity, Stop or cleanup). Keep the accepted `file_info` repair separate from that rollback.

Success requires not just a local file existing but actual video progress, clean Stop/restoration, zero new errors and verified lifecycle cleanup. Paid Webshare behavior remains a separate unverified live claim.
