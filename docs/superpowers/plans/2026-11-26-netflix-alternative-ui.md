# Netflix-like Alternative UI Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deliver an opt-in, remote-friendly Netflix-like interface for the whole add-on and prove its behavior in real isolated Kodi before calling it complete.

**Architecture:** A completed plugin root invocation launches a local on-demand `WindowXML` script. A process-scoped `pending → running → exited` lifecycle suppresses duplicate GUI effects of Kodi root reactivation and restores the existing native window during `running` reentry. A pure controller/view-model reuses existing discovery, watchlist-service and Webshare domain operations; classic handlers remain available and default.

**Tech Stack:** Kodi 21.2 WindowXML and plugin APIs, Python 3.8-compatible stdlib/requests, existing TMDB service/snapshot infrastructure, `unittest`, isolated loopback HTTP fixtures and native screenshot/input verification.

**Spec:** `docs/superpowers/specs/2026-11-26-netflix-alternative-ui-design.md` and approved lifecycle amendment `docs/superpowers/specs/2026-11-26-netflix-lifecycle-revision-design.md`

**Execution status:** initial Gate 0 **FAIL** is retained; the user-approved lifecycle revision passed disposable native Gate 0 (`state-03`, **26/26 checks PASS**) on 2026-11-26. Production Tasks 1–8 may proceed subject to each task's TDD and native gates.

## Global Constraints

- `ui_mode` is the logical `classic|netflix` mode, defaults to Classic and changes apply on the next add-on entry. Real Kodi localized select uses storage index `0=classic, 1=netflix`; the normalizer accepts that exact enabled index or logical `netflix`.
- Production custom-window implementation is permitted only by the approved revised Gate 0 PASS; rejected unguarded plugin-modal, addon-ID launcher and static/cache-only approaches must not be repeated.
- One root directory completion per invocation and one modal per accepted activation. Kodi may invoke root again, but `pending/running/exited` state must prevent duplicate GUI, consume `exited`, restore the existing 13000 window during `running`, and recover stale `pending` after 15 seconds.
- Kodi target for live proof is an isolated Kodi 21.2 profile; source remains Python 3.8-compatible. No main-profile deployment or real credentials.
- Existing TMDB service is the only TMDB HTTP/cache/snapshot writer; no second service, GUI worker thread or parent HTTP fallback.
- Existing four discovery paths, one-page bounds, watchlist identity/generation rules and Webshare filtering/pagination semantics stay unchanged.
- No autoplay, fake resume rail, global skin change, secret-bearing URLs/properties/logs or automatic tag/push/release.
- Native system settings, keyboard, textviewer, QR, notifications and playback are intentional; everything else listed in the design gets the custom presentation.
- No task may claim completion from unit tests alone. Netflix mode requires the native functional and screenshot matrix in Task 8.

## Review Focus

- **Activation/back races:** one user selection must not create two windows or two play/search handoffs; pinned by Gate 0 Steps 1–5 and Task 1 lifecycle tests.
- **Partial identity/cache failures:** one rail or second watchlist page must not overwrite valid data or poison other rails; pinned by Task 3 provider tests and Task 8 cold/warm/manual/failure matrix.
- **Worst-case titles/artwork:** missing posters, long Unicode titles and empty metadata must preserve focus, readable hero text and working actions; pinned by Task 2 model tests and Task 8 PNG review.
- **Misleading Webshare empty/pages:** filtering may empty a visible page without implying empty `raw_count`; pinned by Task 6 paging/empty tests.
- **Focus after deletion/mutation:** watched or empty rails need a valid nearby focus rather than a dead control; pinned by Task 2 controller tests and Task 8 native navigation.

---

### Task 0: Gate 0 — prove the new real Kodi execution model

**Files:**
- Create only outside the repository: an isolated Kodi clone/profile and disposable `GateZeroWindow.xml`/script fixtures under `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0`.
- Create after the run: `docs/verification/2026-11-26-netflix-gate0.md` (evidence only, sanitized).

**Interfaces:**
- Consumes: existing `ActionRunner.post_complete`, actual Kodi `RunScript(<absolute local path>)`, four-argument `WindowXML` binding and synthetic local artwork.
- Produces: explicit `PASS` or `FAIL` for root completion → local script → `onInit` → two horizontal rails/focused hero → one Back close → one handoff, with source hashes/log offsets/screenshot paths. The initial FAIL is superseded only by the separately approved running/exited reentry model in amendment `2026-11-26-netflix-lifecycle-revision-design.md`; revised `state-03` passed **26/26 checks**, including running restore and consumed exited reentry. No production API yet.

- [x] **Step 1: Build the disposable fixture and automated native checks.** Use a fixed local script path, no network/account, horizontal list controls only if the real binding accepts them, and record activation ids, `onInit`, focus changes, close count and handoff count.
- [x] **Step 2: Run the exact root/post-complete launcher in isolated Kodi 21.2.** Exercise one activation, Back, two explicit activations including rapid repetition, directional focus and a synthetic canonical plugin handoff. Save logs, machine-readable events and real PNGs.
- [x] **Step 3: Inspect actual screenshots and evidence.** PASS requires no Busy refusal, working hero/posters/focus/Unicode, one modal per explicit activation, no automatic reopen and no duplicate handoff. Any critical failure stops all following tasks and is reported as a blocker.
- [x] **Step 4: Record the verdict without claiming UI implementation.** Final initial verdict is **FAIL**; see `docs/verification/2026-11-26-netflix-gate0.md`. The report, plan and spec are committed without production changes.
- [x] **Step 5: Evaluate the approved lifecycle revision in a new throwaway matrix.** Reject `Action(Back)` and cache-only root variants; approve the process-state candidate only after `state-03` returns **26/26 PASS** with one existing-window restore, no automatic GUI after exited reentry, one handoff and clean exit 0. Record `docs/verification/2026-11-26-netflix-lifecycle-revision-gate0.md` and obtain explicit user approval before production.

### Task 1: Opt-in settings and production launcher boundary

**Files:**
- Create: `netflix_home.py`, `yawsp_app/netflix_launcher.py`, minimal `yawsp_app/netflix_window.py`, `resources/skins/default/720p/NetflixHome.xml`, `tests/test_netflix_launcher.py`.
- Modify: `yawsp_app/router.py`, `yawsp_app/runtime.py`, `resources/settings.xml`, `addon.xml`, `scripts/verify_release.py`, all three locale PO files and resource tests.

**Interfaces:**
- Produces: `netflix_requested(runtime) -> bool` accepting exact `netflix` or native select enabled index `1`; `launch_command(addon_path, script_name="netflix_home.py") -> str` using Gate 0 quoting; `next_lifecycle_action(value, now_ms) -> "launch|restore|consume|wait"` using `LIFECYCLE_PROPERTY = "yawspreloaded.netflix.lifecycle"` and `PENDING_TIMEOUT_MS = 15000`; and `build_netflix_root(runtime, lock_factory=None) -> DirectoryResult` with only the accepted post-completion action and an OS-locked read/write lifecycle transition (no GUI/HTTP under lock).
- Empty value or expired `pending:<epoch_ms>` → `launch`; valid pending → `wait`; `running` → `restore`; `exited` or malformed → `consume`. Launch stores fresh pending, restore executes only `ActivateWindow(13000)`, consume clears state and adds a non-action closed row, wait neither launches nor clears. Script marks `running` before window construction and `exited` in `finally`.
- Produces runtime window-property adapters and explicit `Addon("plugin.video.yawspreloaded")`. Preserves classic actions/bookmarks, unknown actions, current services and exactly one route completion per invocation.
- Task 4 later expands the minimal window/XML but does not change this lifecycle contract.

- [x] **Step 1: Write failing tests** for default/malformed classic, exact opt-in, next-open semantics, every `next_lifecycle_action` boundary (0/14999/15000ms/malformed), launch/restore/consume/wait side effects, path quoting with spaces/Unicode, root completion order, no launcher on explicit/unknown actions and script/resource archive inclusion. Also covered native numeric setting storage and OS-lock boundaries measured during integration.
- [x] **Step 2: Run focused tests and verify RED.** Missing launcher/locales and independent native storage/race regressions returned expected RED before the fixes.
- [x] **Step 3: Implement minimal settings, lifecycle, launcher and placeholder window.** Used four-argument subclass binding, independent `ControlList` elements, `xbmc.python.script`, lazy window facade and OS-limited read/write locking without changing `service.py`.
- [x] **Step 4: Run focused tests and the full suite.** Focused launcher/resource/release checks PASS; final `python -B -m unittest discover -s tests -v` returned **619 tests, 0 failures, 3 skipped**. Release verification runs against the committed inventory below.
- [x] **Step 5: Smoke the exact production lifecycle in isolated Kodi.** `startup-08` returned **17/17 PASS** and `recovery-11` **19/19 PASS**, covering pending race, constructor recovery, running restore, consumed Back state and clean Kodi exit 0 with zero HTTP. See `docs/verification/2026-11-26-netflix-task1-production-lifecycle.md`.

### Task 2: Pure card model and controller/focus state

**Files:**
- Create: `yawsp_app/netflix_data.py`, `yawsp_app/netflix_controller.py`, `tests/test_netflix_data.py`, `tests/test_netflix_controller.py`.
- Test/integrate: existing `DiscoveryRecord`, metadata/search helpers and detached TMDB values.

**Interfaces:**
- Produces immutable detached `Card(media, media_id, title, original_title, year, genres, rating, plot, art, action)` and `Rail(key, title, cards, status, error)` values.
- Produces `NetflixController` methods `show_home()`, `focus(section_index, card_index)`, `activate()`, `back()`, `replace_rail(rail)` and `retry_rail(key)`; provider calls are explicit named methods, never image/focus side effects.
- Hero/action selection is derived from the focused card, and after replacement focus clamps to the nearest valid card or rail navigation.

- [x] **Step 1: Write failing normalization tests** for every discovery/watchlist/episode/file field, malformed ids/ratings/art, long Unicode/missing titles, empty cards and canonical largest/original-title/episode actions.
- [x] **Step 2: Write failing controller tests** for focus-derived hero, rail bounds, Back hierarchy, retry keys, repeated activate suppression during a handoff, watched deletion focus, empty/error rail navigation and no HTTP on focus/render.
- [x] **Step 3: Run both modules to verify RED**, then implement only the pure state/model logic with no `xbmc*` imports.
- [x] **Step 4: Run both modules and existing discovery/watchlist unit suites.** New model/controller and 77 focused discovery/TMDB tests PASS; full suite **631/631 PASS** with unchanged canonical URL behavior. Commit `feat(ui): add Netflix card and navigation models`.

### Task 3: Home/catalog/watchlist providers and lazy rails

**Files:**
- Create: `yawsp_app/netflix_providers.py`, `tests/test_netflix_providers.py`.
- Modify only if extraction is necessary: `yawsp_app/discovery_ui.py`, `yawsp_app/tmdb_ui.py`; retain their public handler signatures and behavior.

**Interfaces:**
- Consumes `TMDBServiceClient`, existing `protocol` descriptors, `SnapshotStore`, `CATALOG_SOURCES`, locale mapper and immutable card/rail models.
- Produces provider methods `load_discovery(source_name)`, `read_watchlist_preview(category)`, `open_watchlist(category, manual_refresh=False)`, `open_seasons(show_id, category="shows")` and `open_episodes(show_id, season, series_title)` returning detached cards/details, plus metadata-cache read/submit adapters with the same scope and limits as classic mode.

- [x] **Step 1: Write failing request-budget tests** for all four exact paths, one-page/one-genre behavior, no account lookup for public data, 20-card previews and once-per-session lazy loading.
- [x] **Step 2: Write failing watchlist tests** for missing API/session CTA, independent errors/retry, sort/hide-unreleased, global preview slicing, cold/warm/manual/failure fallback, identity/language changes during operations, bounded metadata, watched invalidation, detached season ordering and exact episode actions. Personal configuration is also required before seasons, episodes and watched mutations.
- [x] **Step 3: Verify RED and implement providers through existing clients/services.** Reused typed protocol/normalizers with no new parent TMDB transport or snapshot writer; kept Kodi URL-builder and static localization contracts.
- [x] **Step 4: Run new tests plus discovery/TMDB/Webshare suites and the full suite.** 12 provider tests, 22 provider/localization tests and **643/643 full tests PASS**. Commit `feat(ui): provide lazy Netflix media rails`.

### Task 4: WindowXML home, browsing and watchlist interaction

**Files:**
- Create: minimal local textures under `resources/skins/default/media/`, `tests/test_netflix_window.py`.
- Modify: the Task 1 minimal `yawsp_app/netflix_window.py` and `resources/skins/default/720p/NetflixHome.xml`, `netflix_home.py`, locale files and archive/resource tests.

**Interfaces:**
- Consumes the controller/providers and Gate 0 proven window constructor/control ids.
- Produces a single window capable of Home, Movies, Shows and My List; selection opens title details and existing show routes can request season/episode values through the provider.

- [x] **Step 1: Write failing window/control tests with strict Kodi doubles** for registered IDs/layouts, navigation, poster/backdrop mapping, empty/error/retry, title detail actions, watched refresh, seasons/episodes and one-close guards. Doubles must expose only methods supported by Gate 0 Kodi.
- [x] **Step 2: Verify RED, then implement XML and window callbacks.** Use a dark local 720p layout, horizontal fixed lists, focused/unfocused poster layouts, readable focus indicator, primary actions and localized labels. Network/data loading stays in controller/providers.
- [x] **Step 3: Run focused tests, static XML/PO checks and full suite.** Require PASS and no unsupported Kodi API assumptions in production.
- [x] **Step 4: Run native Home/Movies/Shows/My List smoke using loopback data.** Save and inspect PNGs for every rail, hero, poster focus, details, seasons, episodes, watched and cold/warm/manual/fallback states; fix and rerun failures before commit `feat(ui): render Netflix media experience`.

### Task 5: Shared Webshare domain operations for custom and classic modes

**Files:**
- Create: `yawsp_app/webshare_operations.py`, `tests/test_webshare_operations.py`.
- Modify: `yawsp_app/webshare_ui.py`, `yawsp_app/runtime.py` only for explicit narrow action completion if needed, `yawsp_app/router.py` for registered new action names.

**Interfaces:**
- Produces detached search/file/queue/history operations around existing `WebshareClient`: query/search-history reads and updates, one-page search mapping, queue/dequeue and history remove/toqueue results.
- Produces no new playback/download transport; custom UI continues to existing `play`, `download`, `info` and `tmdb_trailer` actions. Any added mutation route has explicit `CompletionKind.ACTION` and exactly one resolved-url completion.

- [x] **Step 1: Characterize existing behavior in failing extraction tests** for history size/file identity, default category/sort, query normalization, Unicode matching, 500 limit, raw-count pages, invalid rows, complete history-content dedupe, download-id removal and real success/failure reporting.
- [x] **Step 2: Verify RED and extract shared operations without changing classic call order.** Keep queue/history Webshare operations in the current authenticated client boundary; do not expose tokens in detached values.
- [x] **Step 3: Run new tests and all Webshare/router/runtime suites**, compare captured classic rows/requests against pre-change expectations, then run the full suite. Commit `refactor(webshare): share listing operations with Netflix UI`.

### Task 6: Custom search, file actions, queue and history screens

**Files:**
- Modify: `yawsp_app/netflix_controller.py`, `yawsp_app/netflix_window.py`, `netflix_home.py`, locale PO files.
- Create: `tests/test_netflix_webshare.py`.

**Interfaces:**
- Consumes Task 2 controller, Task 4 window and Task 5 operations; preserves existing playback/download/info/trailer action URLs and owner boundaries.

- [x] **Step 1: Write failing interaction tests** for keyboard cancel/confirm, query history add/remove, recent/largest browsing, visible-empty versus following page, malformed files, queue add/remove, history remove/toqueue and focus restoration.
- [x] **Step 2: Write failing handoff tests** proving one play/download/info/trailer invocation, no duplicate after repeated Enter, no token in URLs/properties, downloads/settings validation and no window close for non-play actions.
- [x] **Step 3: Verify RED and implement the custom screens/actions.** Use compact rows/cards rather than fabricated TMDB metadata, retain native info/settings/keyboard and reuse the exact file action query parameters.
- [x] **Step 4: Run focused tests, all runtime/router/Webshare suites, full suite and archive verification.** Require PASS.
- [x] **Step 5: Execute native Webshare interaction tests with synthetic loopback files.** Inspect results, paging, empty state, queue/history updates and playback-return logs/PNGs; fix and rerun before commit `feat(ui): complete Netflix Webshare workflows`.

### Task 7: Complete repository quality gates and release-facing source documentation

**Files:**
- Modify: `README.md`, architecture/resource tests and design/plan checkboxes only where evidence exists; no version/release changes unless separately requested.
- Create: `docs/verification/2026-11-26-netflix-native-verification.md` with machine/log/PNG references and explicit environment limits.

- [ ] **Step 1: Add missing regression tests found during native runs before each fix.** Every reproduced defect gets a focused failing test, minimal fix and focused PASS.
- [ ] **Step 2: Run complete offline gates**: `python -B -m unittest discover -s tests -v`, Python 3.8 AST compilation of every runtime `.py`, XML/PO parsing/resource tests, `git diff --check`, and `python -B scripts/verify_release.py`; preserve outputs.
- [ ] **Step 3: Update README feature/setup behavior accurately** without changing 2.1.0 release badges/links or claiming untested platforms. Document opt-in switching, scope, supported native version and test limits.
- [ ] **Step 4: Request independent code/security/lifecycle review**, remediate all task-blocking findings with tests and rerun every gate. Commit `docs: document verified Netflix alternative UI` only after source and verification agree.

### Task 8: Final 100% acceptance matrix on exact source

**Files:**
- Create/update: native verification evidence and sanitized machine-readable results in the isolated verification location and `docs/verification/2026-11-26-netflix-native-verification.md`; no production fixture credentials in git.

**Interfaces:**
- Consumes the exact final tracked source archive produced by `verify_release.py`, a fresh isolated Kodi 21.2 profile and loopback TMDB/Webshare fixtures.
- Produces an explicit result for every design acceptance line, with no `UNCHECKED` row for claimed functionality.

- [ ] **Step 1: Install the exact verified archive into a fresh isolated profile and prove source identity/version.** Do not reuse modified fixture Python/XML from earlier gates.
- [ ] **Step 2: Run and inspect the complete media matrix**: six home rails/lazy request counts; public errors/empty/retry; missing API/session; all cold/warm/manual/fallback watchlist paths; watched; all four catalogs; original-title/trailer; seasons/episodes and Unicode/long/missing-art cards.
- [ ] **Step 3: Run and inspect the complete Webshare matrix**: search/history/defaults/paging/empty; file info/download/queue/play; remote queue add/remove; history dedupe/remove/toqueue; actual accepted/failed outcomes without real account claims.
- [ ] **Step 4: Run lifecycle and compatibility checks**: all directions, Back at each depth, pending startup race/TTL recovery, running duplicate restoration, repeated activation, restore after mutation, playback return, Kodi shutdown and switch back to classic plus existing native bookmarks.
- [ ] **Step 5: Review actual PNGs and logs for every screen/state**, including focus/clipping/contrast/missing textures and absence of secrets/unexpected endpoints. Any FAIL or unchecked claimed behavior returns to the owning task; rerun the full affected native matrix and offline gates after remediation.
- [ ] **Step 6: Finish only with 100% of the defined matrix PASS on the exact archive and all offline gates PASS.** Report commands, counts, evidence paths and limitations explicitly; do not tag, push, release or modify the main Kodi profile.
