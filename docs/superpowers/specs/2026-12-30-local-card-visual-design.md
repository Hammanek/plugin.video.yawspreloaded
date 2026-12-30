# Local Card Visual Design

## Intent and why

Play actions must look identical for local SMB media and existing file playback. Cards without TMDB artwork must be opaque, readable components rather than transparent holes over the hero fanart.

## Approved approach

- Use one shared play-icon origin (`PLAY_ICON_X = 38`) in the skin defaults and runtime hero layout. The existing text origin is `ACTION_X + PRIMARY_TEXT_OFFSET_X = 54`; an 8-unit icon therefore leaves an 8-unit gap.
- Replace the transparent `poster-empty.png` pixel with an opaque `#17171A` pixel.
- For cards without `fanart`, `thumb` or `poster`, show centered, low-contrast typographic initials: first characters of the first two title words, or the first two characters of a single-word title. `Křik 7` becomes `K7`; `Yellowjackets` becomes `YE`.
- Episode cards use `SxxExx`, zero-padded to two digits when season and episode numbers are known.
- Keep the existing card title and all artwork-bearing cards unchanged. Missing artwork alone must never display `Unrecognized` or claim that TMDB matching failed.

## Boundaries and non-goals

- No generated posters, video-frame extraction, external assets, new dependencies, settings, or new services.
- Use existing bounded card pools and `font30_title` with `#45454C` initials in both Nocturne XML layouts.
- Hide and clear fallback labels whenever a slot is empty or receives artwork so stale initials cannot leak between cards.

## Rejected approaches

- A transparent texture: rejected because the hero fanart bleeds through the card.
- A generic `Unrecognized` badge: rejected because missing artwork is not failed recognition.
- A film-icon fallback: acceptable visually, but less distinctive than title-derived initials.
- Reusing the current hero fanart: rejected because it does not identify the card's media and can mislead the user.

## Verification

Automated tests pin the play-icon gap, opaque fallback pixel, monogram derivation, stale-slot cleanup and both XML control pools. Live Kodi checks cover play-file/local action parity and the real `Křik 7` card in both available Nocturne layouts.
