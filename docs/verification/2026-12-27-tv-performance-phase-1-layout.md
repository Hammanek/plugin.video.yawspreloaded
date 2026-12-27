# TV performance phase 1: hero/layout write deduplication

## Scope and evidence boundary

Activity was authorized and stopped at phase 1 only. Source optimization is commit `5fff9f2` on `tv-performance-phases`, initially based on released `1789476a5033f341aabdbcef7116c4a01f1a9706` / v2.4.3.

The counters below use the same existing `PresentationInvalidationTests` WindowXML model and full real Python production methods. They measure calls to fake native controls. They are **not** measurements of Kodi GPU, physical-TV CPU, frame timing, responsiveness, texture decoding or FPS. No remote service, new release, tag or publication is involved.

## Repeatable before/after gate

Baseline: `python -B -m unittest discover -s tests` returned **1453 tests, OK (skipped=4)**. The same fixture completed afterwards returned **1455 tests, OK (skipped=4)**.

| Unchanged operation | Before | After phase 1 |
| --- | ---: | ---: |
| `_render_rail_controls()` direct selected setter methods | 23 (12 `setPosition`, 11 `setVisible`) | 0 |
| `_update_hero()` navigation `setVisible` after fixture reset | 8 | 0 |

The production change builds the complete desired layout signature before writing, including actual native control identities. Unchanged signatures return before direct calls. The navigation signature additionally reads real `isVisible()` state and resets visibility when an actual control was hidden. A successful sequence assigns the new signature only after all writes. Resource close clears the signature.

## RED and regression evidence

Two new focused tests initially failed with exact **23 != 0** and **8 != 0**. After the initial optimization, both passed and the focused presentation scope reported **183 tests OK**. The initial whole-suite run correctly rejected that early version with:

1. Hidden navigation utilities stayed hidden when the unchanged calculation skipped restoration.
2. Replacing a native control with an attribute-free `KodiOnlyControl` left its native position unset because the requested-value signature alone did not include control identity.

The final implementation covers both boundaries without accessing Python `position` or `visible` attributes. The four focused tests then passed. Repeating the same measurement retained **23 → 0** and **8 → 0**, and the final full suite returned **1455 OK**. `git diff --check` returned no errors.

## Next gate

Do not infer a percentage speedup on any television. Proceed to metadata/prefetch work only after independent read-only review and explicit user approval of this report. Physical-TV measurements and live deployment were not part of this phase.
