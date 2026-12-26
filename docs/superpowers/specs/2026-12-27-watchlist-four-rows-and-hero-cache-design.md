# Watchlist four rows, inline Show all and cached hero

Decision: the user explicitly rejected a 50-item preview, selected visual **B** from three rendered mockups — a dark full-size card in the last grid position — and then reduced the approved five-row proposal to four rows. The approved plan includes verification and publication of a new release; the already published `v2.4.2` remains immutable.

## Intent

Keep television browsing bounded to four rows per separate preview section without hiding the full collection action. Avoid repeated full-screen hero artwork decode enabled by bypassing Kodi's existing image cache.

## Goals and behavior

- Each `Moje filmy` and `Moje seriály` preview places at most **23 genuine media cards**, in existing upstream `created_at.desc` order.
- Append a localized `zobrazit vše ›` action as the final, **24th** card. Four rows of six slots therefore have a fixed upper bound of 24 positions per preview; the action is the last item of the final content row even with fewer media.
- Use a real immutable `Card` in the existing six-column grid. The chosen dark full-size treatment inherits the same 194×120 native card dimensions and focus as its media counterparts. Existing resource `30456` supplies the action label; no hardcoded English subtitle or new text style is required.
- Clicking the action calls the existing `open_show_more(section_index)` route. No second search or new provider/network operation is introduced. The full watchlist still returns all media and applies the user's global sort setting.
- Standard heading-level `zobrazit vše` is removed for these preview sections to prevent a duplicate action. Unrelated catalogs and the full watchlist retain their existing heading action and layout.
- The bounded preview is created before `_cards` and metadata preloading; there is no metadata fetch for the synthetic action beyond the selected genuine media.
- The hero uses `setImage(image, True)`, enabling Kodi's existing texture cache rather than an addon-owned cache. A distinct new image still replaces the old hero; a repeated A → B → A path is the regression contract.

## Approaches

1. **Chosen: sentinel action Card.** Add an immutable `media="show_all"` card after limiting genuine media, then handle the existing detail/primary click path for that kind. The grid preserves native placement, focus and bounded offscreen slot behavior. Heading rendering skips its duplicate when this sentinel is present.
2. Relocate native `5301–5306` action buttons into a computed final row. Rejected: it needs preview-specific rail metadata propagated through two wrapper paths, custom heading-cap tracking, focus geometry changes and new alignment code without providing a better user outcome.
3. Keep 20/50, use five rows, or move the full collection action to a following row. Rejected by the user: the maximum is exactly four rows and the action is in the final slot of that last row, not outside it.

## Non-goals and constraints

- No changes to VIP/free playback, original font families or primary button designs outside the inline/hero scope.
- No cache of artwork in addon code, persistent image files, new networking, modified URLs or placeholder artwork generation.
- No claim that cache activation has measured TV FPS benefit without device-specific proof.
- No move or republication of the existing `v2.4.2` tag or ZIP. A new release follows only after the complete verification and release checklist.

## Acceptance evidence

- Two 51-item snapshot scopes produce preview sections with **24 cards each: 23 genuine media followed by `show_all`**, preserving correct first/last genuine titles.
- The synthetic action resolves to the correct movie/show `open_show_more` section; heading duplicates disappear. Full pages retain 51 genuine items and global rating order, not the preview sentinel.
- Unit/real-window behavior shows native card dimensions/focus and final-row placement, not merely dataset lengths. A ≤23-item preview still appends the action immediately after its last media without introducing a fifth row.
- Regression assertions require the three hero paths A/B/A with caching enabled and correct distinct image URLs in order.
- Full unittest discovery, an independent narrow review, bounded live Kodi inspection, README/version updates, archive verification and post-publication checks precede completion of the new release.
