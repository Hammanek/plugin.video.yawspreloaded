# Nocturne audit remediation Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox syntax (`- [ ]`) tracking.

**Goal:** Implement all approved UX-01…UX-10 findings so every Nocturne subpage has obvious, usable actions and coherent presentation with Home, then prove them with fresh isolated native screenshots.

**Architecture:** Keep the existing WindowXML controller and synchronous provider callbacks. Add display-state helpers rather than invented media/backends. Preserve explicit presentation snapshots for Back, local session-only queue membership and existing API ownership. Native fixtures and dynamic observer wrappers remain outside runtime.

**Tech Stack:** Python 3.8-compatible `unittest`, Kodi 21.2 `WindowXML`, Estuary, Windows 1920×1080, JSON-RPC, native PrintWindow PNG and loopback TMDB/Webshare fixtures.

**Spec:** `docs/superpowers/specs/2026-11-28-nocturne-audit-remediation-design.md`

## Global Constraints

- Preserve Nocturne-default plus explicit Classic, `plugin.video.yawspreloaded`, `YAWsP Reloaded`, original icon/routes and `YAWSP` header.
- Preserve native hero label without glyphs/custom metrics; kicker `1012` stays empty+invisible. Preserve scoped Nocturne font with exact previous-font restoration and card/focus geometry.
- User-visible errors must be local and contextual, not raw private exception text. Retry must retain its existing arguments and bounded call counts.
- Membership is unknown until a real queue collection or confirmed mutation verifies it. No per-file-detail queue request and no new threads/services/transports.
- Preserve integer action widths/positions, existing interaction IDs and resource layouts. Hide rather than repurpose the compatibility kicker `1012`.
- All native proof is fresh isolated Kodi 21.2 / Windows / Estuary / 1920×1080 with synthetic loopback; no main profiles, accounts, production services or real mutations.
- No commits, merge, push, tag, GitHub release, installer or permanent release ZIP. Documentation is uncommitted working-tree evidence only.

## Review Focus

- Empty/Error/content plus unknown state must never masquerade as real media data or a clickable inert row: Task 2, states-04/05.
- Failure ordering must not corrupt the history stack or target retry to a new screen: Task 4 and TMDB retry fixtures.
- Back after changing physical slot or page restores semantic focus, rail window and cursor tuple atomically: Task 3 + native hierarchy.
- Account change/settings and stale queue reload must not create an incorrect dequeue: Task 5, provider/Settings regressions.
- Repeated card transitions and native selection callbacks must not turn hero away from the actual selection: Task 6 + original Home matrix and additional sequence checks.
- Without new user text, native search/queue toast lengths must stay complete: Task 5, short localized strings plus actual PNG.

---

### Task 1: Canonical source labels, localization and shared UI IDs

**Files:**
- Modify: `yawsp_app/netflix_data.py` (shared `CATALOG_LABEL_IDS` read-only mapping)
- Modify: `yawsp_app/netflix_providers.py:81-96`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Test: `tests/test_resources.py`, `tests/test_netflix_providers.py`, `tests/test_nocturne_fontset_home.py`

**Interfaces:**
- Produces: `CATALOG_LABEL_IDS`, known source IDs 30464/30480/30481/30482; retry 30476 (`Zkusit znovu`), TMDB error 30477, queue-added 30478, queue-removed 30479. New separate primary icon control ID `1013`.

- [ ] **Step 1:** Require `CATALOG_LABEL_IDS` for the same four source keys in window/provider; resource tests assert ID 30476=`Try again`/`Zkusit znovu`, 30477=`TMDB communication failed`/`Chyba při komunikaci s TMDB API`, 30478=`Added to queue`/`Přidáno do fronty`, 30479=`Removed from queue`/`Odebráno z fronty`, four canonical source labels and nonconflicting 1013.
- [ ] **Step 2:** Run the tests before the mapping/strings/controls exist and record RED. Check all catalogs remain strict UTF-8 with unique contexts and English fallback rules.
- [ ] **Step 3:** Add only those IDs/strings/mappings. Provider `_discovery_label` and `_Labels.source` must use the same ID for all statuses. `1013` is a parallel sibling of `1005`, hidden statically and tied later to actual media. Do not use `1012`.
- [ ] **Step 4:** Define optional **non-red native focus styling** for `1005` only using existing Nocturne primary texture and matching textcolor/focusedcolor values; preserve old XML geometry and fallback layout parity. Tests look for the existing primary-action texture and not the red `focus.png` on primary CTA.
- [ ] **Step 5:** Run `python -m unittest tests.test_resources tests.test_netflix_providers tests.test_nocturne_fontset_home -v` and require all included checks PASS.

### Task 2: Meaningful retry/empty representations and focus

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Produces: small `_selected_rail()` and `_placeholder()` display helpers, plus `_retry_or_focus` behavior for files-empty (`_ask_search`) and error (existing retry), without fabricating TMDB Card types or credentials.

- [ ] **Step 1:** Add tests: each error displays its error copy separately from unchanged canonical rail title and proposes `Zkusit znovu`; placeholder selection has actual focus geometry. Ordinary queue/history empty has no item or false selected card, no CTA, and falls back to navigation 2001. Files-empty exposes `Nové hledání`, not inert `Žádné výsledky` duplicates.
- [ ] **Step 2:** Run those tests before implementation; require FAIL on the earlier inert selected label and no error-/nav focus.
- [ ] **Step 3:** Modify placeholder rendering while keeping `rail.status`: `loading=Načítám…`, error=`Zkusit znovu`, empty Webshare=`Nové hledání`, noninteractive queue/history=zero list items. `_selected_rail` maps valid select/control only, never `5001` fallback out-of-window. Permit error focus geometry despite no data cards.
- [ ] **Step 4:** Empty Webshare click opens the existing keyboard; cancel preserves query/offset; confirm resets query/category/sort. Queue/history `_focus_after_actions` uses valid rail/retry/empty-file target, otherwise 2001. Error text and private exception logs remain separate.
- [ ] **Step 5:** Run `python -m unittest tests.test_netflix_window tests.test_netflix_webshare -v` and require the new plus existing retry tests PASS.

### Task 3: Snapshot the semantic focus through Back

**Files:**
- Modify: `yawsp_app/netflix_window.py:624-667`
- Modify: `yawsp_app/netflix_controller.py` only if an existing history accessor needs a compatibility-preserving extension
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`.

**Interfaces:**
- Extends `_capture_presentation()` with `focus_id`; `_restore_back` maps that semantic rail index/CTA to current visible controls, never changing controller's existing back stack return contract.

- [ ] **Step 1:** Add Back tests with different original foci: second public rail/card, CTA, Webshare previous page and a lost target. Require semantic rail/card restoration and reachable focus after detail->back; existing `1005` TV detail special case must remain. Existing original show media and paging query/offset/cursors must remain.
- [ ] **Step 2:** Run and require the currently loose visible-element behavior to FAIL the desired exact focus/origin assertions.
- [ ] **Step 3:** Save `focus_id` with its current presentation snapshot (and `_active_rail_control` when relevant). Restore preferred rail using `controller.section_index`/new slots, else CTA if visible, otherwise a reachable non-cold card or nav. Continue to preserve all original index/cursor fields.
- [ ] **Step 4:** Run `python -m unittest tests.test_netflix_window tests.test_netflix_webshare -v` and require complete Back-chain `episodes → seasons → detail → source category` plus paging and second-rail activation PASS.

### Task 4: TMDB domain errors and retry without corrupting navigation

**Files:**
- Modify: `yawsp_app/netflix_window.py` provider-primary paths and public click exception handler.
- Modify: `yawsp_app/netflix_providers.py` only to surface existing typed TMDB errors unchanged.
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Produces: operation-scoped TMDB error field, its primary `Zkusit znovu` and target-specific `TMDB communication failed` copy, while keeping existing `_primary` and typed failure flows.

- [ ] **Step 1:** Stub `open_seasons` to fail first and succeed next time. Assert TV `detail` and unchanged stack, `1005=Zkusit znovu`, TMDB label 30477 and only one failed-first call; the second CTA succeeds with usual seasons navigation. Do same for `open_episodes` from seasons, without prior `push_screen("episodes")` before success.
- [ ] **Step 2:** Run and require failure on the previous screen-advance-before-success and Webshare-notification mismatch.
- [ ] **Step 3:** Execute provider season/episode fetch before push/reset. Let TMDB exceptions select localized 30477 instead of default 30107, leaving card and back history unchanged. Existing primary action retries that same operation only; clear transient operation error after a successful provider call/new navigation.
- [ ] **Step 4:** Keep click guard and per-control Select semantics; no new worker or network helper. Run window/Webshare modules and require TMDB errors not to include raw exception/private paths in hero, notification or rail.

### Task 5: Queue membership and short native notifications

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `yawsp_app/netflix_providers.py:504-522`
- Modify: same three strings.po files via Task 1 IDs
- Test: `tests/test_netflix_webshare.py`, relevant provider tests

**Interfaces:**
- Produces: Window-only membership values `None`/set of verified file IDs. `_show_collection("queue")` verifies from existing collection cards; successful add/removal updates verified state locally; Settings resets to `None`. No new provider calls in detail.

- [ ] **Step 1:** Add tests for initial-unknown add, after-collection add/remove toggle, failure preserving membership, successful local add becoming remove, local remove becoming add and `openSettings` resetting to unknown. Collection identity comes from existing `card.media_id`, not names. Expect exactly the existing fetch per opened queue, no implicit additional collection in file detail.
- [ ] **Step 2:** Run initial tests and require stale add/accurate toggle assertions FAIL.
- [ ] **Step 3:** Implement membership verification and actual add/dequeue operation choice without reloading detail unnecessarily. `history` continues remove-history only, not queue toggle. `_show_collection("queue")` refreshes from real entries and remains single call; membership dies with Window/account Settings.
- [ ] **Step 4:** Provider notifications use already localized Task 1 30478 for success-add and 30479 for success-remove, only when corresponding operation confirmed. `remove_history` keeps 30104. Run tests and require short source strings and retry/paging behavior PASS.

### Task 6: Active section, hero artwork, semantics and stability

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: both XML layouts already coordinated in Task 1
- Test: `tests/test_netflix_window.py`, `tests/test_nocturne_fontset_home.py`

**Interfaces:**
- Produces: `_active_navigation()` -> `2001` home, `2002` movies, `2003` shows (+seasons/episodes), `2004` watchlist, `2005` search, `2006` queue, `2007` history; `detail_origin` takes precedence for detail/TV context. Hero lists available fanart/thumb/poster in this order.

- [ ] **Step 1:** Tests assert active section only at each screen/detail origin, non-home source retains geometry, season/episode maps to shows. Hero without fanart but with populated `thumb` uses that valid artwork; otherwise poster. Never fabricate missing artwork.
- [ ] **Step 2:** Test `new_query` primary=`Nové hledání`; TV show/season/new_query container navigation hides 1013 while movie/file/episode search/play semantic actions show it. Existing size, label style, main focus and Nocturne source canonical IDs remain.
- [ ] **Step 3:** Run these tests and require active-nav/semantic/icon failures before implementation.
- [ ] **Step 4:** Implement one `_update_navigation` hook from `_update_hero`, shared hero image fallback and dynamic `1013` visibility. Keep existing labels, elsewhere-compatible double layouts, scoped font and position/cursor behavior. Run relevant modules, layout/resources and full suite, then re-check 25+ scoped font owner cases.
- [ ] **Step 5:** Repeat the controller sequence for the original Home first-card/second-card/second-rail/Matrix/Interstellar and compare hero/controller/native selection and focus geometry. No relaxation of identity assertions.

### Task 7: Native UX proof, review and delivery

**Files:**
- Create outside runtime: `C:/Users/jkrat/AppData/Local/Temp/opencode/kodi-audit-remediation/run_nocturne_audit.py` (or minimally extend existing isolated `kodi-netflix-task4` harness)
- Modify outside runtime only when needed: existing independent GUI observer/helper and fixtures
- Modify: `docs/verification/2026-11-28-nocturne-audit-remediation.md`
- Modify: `README.md` to describe true user-visible outcomes without claiming a release

**Interfaces:**
- Uses current runtime bytes from the linked working tree into existing disposable Kodi clones, native focus/action callback readbacks and byte-exact PNGs. New failure fixtures are loopback only and distinguish TMDB from Webshare responses.

- [ ] **Step 1:** Freshly prepare independent profiles and timeout-bounded actions; prove each click had a visible control/valid focused target before invoking it. Distinguish UI status/focus from older hero snapshots and leave Kodi with the previous `Default` or `Arial` restored.
- [ ] **Step 2:** Capture main/home/watchlist/TV/season/episodes and Back. Add exact new search-empty, error retry with visible focus, TMDB error->retry, queue toggle plus short intact toast, hero artwork and active-nav screenshots. Check text locally in native readback and actual image, not only mocked clicks.
- [ ] **Step 3:** Re-run `nocturne_subpages_main`, `nocturne_subpages_webshare`, `nocturne_subpages_states`, and original `nocturne` home 26 gates under the changed canonical source labels and new state texts. Explicitly assert nonactionable empty view has no pseudo-card and focus is on valid navigation; zero results provides `Nové hledání` rather than a dead message item.
- [ ] **Step 4:** Inspect representative full-resolution PNGs for consistency: header, hero typography, buttons/focus, spacing, artwork, readable notification, no truncation. Record old diagnostic FAILs separately and do not hide them or treat UI status matches of outdated snapshots as final acceptance.
- [ ] **Step 5:** Run full `python -m unittest discover`, `python scripts/verify_release.py`, `git diff --check`, resource/property-file scopes and a fresh read-only whole-diff review against the approved design plus full spec. Critical/Important regressions require separate RED→GREEN corrections within this approved scope, not silent redesign.
- [ ] **Step 6:** Update README and verification report only with commands/results actually executed, total counts, paths to accepted PNG and remaining limits (real accounts, playback/download completion and other devices). Do not commit, tag, push or create a release archive.

## Plan implementation method

Inline execution is recommended because Tasks 2–6 deliberately share one controller and presentation-state contract. Each task has its own RED→GREEN gate and end-module checks; final whole-diff review is a separate read-only review without automatically issuing a release or committing any change.
