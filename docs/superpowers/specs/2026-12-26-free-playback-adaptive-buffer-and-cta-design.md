# Free adaptive playback buffer and Nocturne CTA corrections

## Intent

Fix free Webshare playback that currently opens AVI after only 4 KiB and starts MP4 with too little media data, causing immediate EOF, missing video, audio-only playback and an apparently uncontrollable Kodi window. The user explicitly rejected waiting for every complete download. Playback should start after a calculated safe reserve, keep downloading during playback and show a live estimated start time.

Also compact the Play action, ensure no hero CTA has a white idle background and retain the existing movie/show split in Můj seznam.

## Goals

- Calculate an adaptive readiness threshold from validated file size/bitrate and measured local download throughput.
- Keep the existing structural gates, including complete MP4 `moov`; never pass HTML, invalid media or incomplete required metadata to Kodi.
- Include ten seconds of playback data as safety reserve and enough additional bytes to cover a throughput deficit through the end of the media.
- Recalculate the estimate from current measurements about once per second; show honest changes rather than an artificial timer.
- Present preparation progress in Nocturne without blocking the GUI; ordinary Back/cancellation cancels the producer and hides the progress state.
- Start native playback once when the reserve is ready, keep the producer alive throughout playback and preserve existing restore/cleanup ownership.
- Compact Nocturne Play to 85 units with complete text and change idle primary CTAs to the existing dark secondary texture.
- Preserve and verify the two existing full watchlist rails, Moje filmy and Moje seriály.

## Non-goals and constraints

- No public/local HTTP streaming server, Range spoofing, account/bandwidth bypass or parallel CDN fetchers.
- No claim that the estimate guarantees uninterrupted playback if throughput later collapses.
- No artificial countdown when size/bitrate or throughput cannot support an estimate; fall back to complete download with honest byte/percent progress.
- No wait for complete media when validated metadata and the calculated reserve are sufficient.
- No unrelated watchlist/API/navigation redesign, release or tag.

## Approaches

1. **Selected: adaptive deficit-aware local-file readiness.** Measure real download throughput, calculate the reserve and start the growing local file only after structural and byte requirements pass. This preserves the existing transport and ownership model and addresses the log-proven insufficient-prefix defect.
2. Rejected: always wait for complete download. Reliable but explicitly rejected by the user.
3. Rejected: larger fixed prefix or fixed sleep. Both ignore media bitrate and variable free throughput and reproduce the same failure class.
4. Rejected: loopback HTTP translation server. Adds a listener, lifecycle and seeking/security surface without being necessary for the selected local-buffer design.

## Calculation and readiness

Use bytes/second throughout the calculation. Let `S` be validated total media bytes, `B` media bitrate in bytes/second, `T = S / B`, `R` conservatively measured download throughput and `H = 10` seconds.

`required = min(S, max(structural_minimum, B*H + max(0, S - R*T)))`

The first term is ten seconds of media. The second is the final-playback deficit when downloading more slowly than playback. Start only when durable bytes reach `required` and the media-specific structural gate passes. The displayed remaining estimate is `max(0, required - durable_bytes) / R`. Recompute from measurements; do not merely decrement a stored number.

For MP4, complete top-level `moov` remains mandatory and may require the full file. For AVI/MKV, retain recognized signatures and prove their early-start behavior in real Kodi; missing proof or metadata must use the complete-download fallback. Missing or inconsistent size/bitrate prevents a time estimate and selects the same fallback.

## Progress architecture

Keep HTTP production and readiness on the existing action worker. A private, non-cloneable thread-safe progress channel belongs to the window/play action and publishes only bounded numeric/state values, never tokens or URLs. Reuse the existing native notification dispatcher and hidden kicker control `1012`; GUI callbacks consume snapshots, update preparation text approximately once per second and restore the previous focus. No new timer thread, modal progress dialog or grid rebuild per chunk.

Terminal success, failure, cancellation and close all clear preparation presentation exactly once. Existing private playback lease semantics remain authoritative.

## CTA and watchlist

Reduce the paired primary text origin from 30 to 22 units on both sides, move the play icon accordingly and retain calibrated text extents/boundary slack. Nocturne Play becomes `40 + 22 + 22 + 1 = 85`; Default Play becomes `45 + 22 + 22 + 2 = 91`. Other primary labels use the same rule without a per-string width hack.

For both paired XML layouts, primary CTA `1005` uses `secondary-action.png` for its idle texture and light idle text; focused texture/text remain the existing white background/dark text. Secondary actions stay dark while idle.

Můj seznam already creates `watchlist_movies` and `watchlist_shows` together and the legacy route already offers Filmy/Seriály separately. Do not add another navigation level; regression tests preserve those contracts.

## Verification

- RED tests first for the adaptive formula, readiness/fallback, live estimates, stale/cancelled progress, ownership and CTA/XML changes.
- Run focused suites, then the full unittest discovery and `git diff --check`.
- Use the documented live Kodi harness and real free account without exposing credentials or URLs: verify visible countdown, continuing GUI control, actual video and audio after readiness, continued downloading, Stop restoration and cache cleanup.
- Exercise MP4 and a suitable AVI/MKV case where practical. If a format cannot start safely before completion, retain its fallback rather than claiming universal progressive support.
- Capture both focused and idle CTA states and inspect Můj seznam movie/show sections. Run `scripts/verify_release.py` only as a non-publishing verification.
