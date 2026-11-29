# Nocturne action text width design

Date: 2026-11-28
Status: Approved by the user following the proposal to size all CTAs from natively measured text. No release or commit is authorized.

## Intent and observed problem

Short commands such as `Přehrát` retain a disproportionately long button because `NetflixWindow._action_presentation()` assigns primary/secondary widths from fixed constants (`149`, `174`, a TV-only `186`, and special paging/history cases). Only the primary/trailer widths are written at runtime. The width of every visible CTA therefore depends mainly on the source template rather than its actual localized label.

## Goals

- Every visible action button (`1005..1011`) uses its actual current localized/formatted label and the existing native Nocturne font to determine its rendered button width and usable text area.
- Preserve intentional icon allowance, comfortable left/right padding and the existing 6-unit inter-action gap. Text remains complete; no ellipsizing caused by insufficient width.
- Position following visible actions from their actual widths, with no overlap and the existing `x=32`, `y=329`, height, order, keyboard/navigation and native focus behavior.
- Verify primary file Play/search, show/season/episode actions, Webshare utility, queue/dequeue, Refresh, trailer/remove-history, TMDB retry and previous/next localization states in supported languages.

## Non-goals and constraints

- No fixed shrink of only `Přehrát`; every visible CTA follows the same content rule.
- No character-count heuristic, Unicode-point replacement, custom text shaping or guessed stem widths. Actual measurements come from the real native Nocturne font/state, not an unrelated system/default font.
- No global redesign of action IDs, activation, playback handoff, Webshare ordering, async read lifecycle, generation/ACK semantics, renderer identity or current plot geometry.
- Keep both paired Nocturne XMLs semantically consistent. Preserve general layout/resource direction; width/text-area adjustments are specifically authorized, not unrelated positional/font changes.
- Hidden actions must not consume layout space. Later visibility/label/locale/queue/retry/origin changes recompute the full output; the hero/action memoization signature includes all widths, text areas/paddings and positions, not just the current primary/trailer overrides.
- No main Kodi/profile/credential/firewall changes, synthetic profile fixture, new third-party dependency, commit, tag or release. Native experiments use the approved isolated clone.

## Approaches considered

1. **Native text metrics for the finite action-label set, then value-based CTA layout (selected).** Enumerate all current localized and formatted action outputs, measure their real text extents in the Nocturne font, and use measured content plus explicit fixed padding/icon terms in production. This handles actual glyph widths without pretending that character count equals width. Results remain computed values in the existing action-presentation/memoization pipeline.
2. Replace only 149 for Play with a smaller constant. Rejected: it leaves every secondary/utility/localized action and longer translation with the original defect.
3. Implement Python character-count or custom glyph-shaping widths. Rejected: it estimates the wrong thing and reintroduces an unmaintainable alternate text formatter instead of using Kodi-native shaping.

## Construction decisions

- First inspect supported Kodi ControlButton text/width APIs and measure the finite real labels externally. Select the smallest supported way to set the button and usable text region. The existing fixed primary `textwidth=105` must not cap longer dynamically sized labels; short file labels must not retain an oversized text region/background merely from that template.
- Use a narrow pure layout value/function or directly computed field in the existing action-presentation path. Inputs include actual label text, button ID/current media/icon requirements and measured metrics/fallback. Outputs include complete width/text area or padding and ordered position for every action. Keep a conservative full-text fallback for genuinely unmeasured new labels rather than clipping them.
- Static XML defaults must describe a valid complete baseline, with both layouts agreeing. Runtime changes cover all visible CTA widths/text areas as supported, not only `1005` and `1009`.
- Preserve `x=32`, `y=329`, height 36 and six-unit gaps unless actual native evidence exposes a direct conflict, which must be documented rather than silently absorbed.
- Real icon 1013 stays only on actual file Play and remains properly inside its primary button. Other search/utility actions do not acquire its play icon or activation behavior.

## Verification

1. Add RED tests before production edits for short Play versus longer labels, all visibility combinations, locale changes, icon/no-icon padding, complete text-area capacity, later positions/no overlaps and full-signature invalidation after actual width/text-area changes.
2. Validate XML/runtime API compatibility and synchronous/async focus preservation with focused action/window/webshare/layout suites, then full unittest discovery.
3. Perform clone-only native text measurements and before/after screenshots for at least file Play, TV seasons, movie detail, watchlist Refresh, history removal and paging if available. Manually inspect complete label text, background width, icon/padding and no overlap.
4. Repeat final native play/stop and profiling acceptance after the production change; previous Task 10 measurements are pre-change evidence, never renamed as final.
5. Independent task-specific review, then whole-range review including async ownership, visual cause bounds and the new width behavior.

## Builder latitude

The builder may choose the smallest safe internal representation for measured label metrics and native text-area adjustment after inspecting actual Kodi APIs/current test fakes. Any truly unavailable measurement capability must be reported and resolved by an explicit native-calibrated finite-label approach, not a per-character approximation. Unexpected new action labels must use the conservative no-clipping fallback and be added to the finite metric coverage during review.
