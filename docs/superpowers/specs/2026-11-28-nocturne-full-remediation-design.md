# Nocturne complete UX, rendering and performance remediation — design

Date: 2026-11-28
Status: builder check incorporated; pending user approval for implementation planning
Choice: **A — full staged remediation**, selected in conversation.

## Intent

Resolve all RA-UX-01 through RA-UX-06, the open RA-VIS-01 banding diagnosis and the measured synchronous-I/O/render/cache overhead from the repeat audit. Then repeat the same real, isolated native functional/visual/performance audit without hiding functional or rendering regressions.

The user-approved native spike proved that a worker-issued synthetic `Action(Select)` can arrive on the same GUI thread as Nocturne's `onInit` and be intercepted without forwarding a user media activation. Font restoration was `Default` and the process exited 0. This evidence supports a dispatcher, but does **not** by itself prove that an entire asynchronous implementation will preserve application state.

## Binding constraints and anti-goals

- Preserve the current linked worktree, uncommitted user work, current source as deployment input, real-profile isolation, no install/release/Git integration and no full media download.
- Main profile and installer are off limits. Clone-local harness/config evidence must never cross into the primary profile or host firewall configuration.
- No worker thread may hold, obtain or call any `xbmcgui` control, `WindowXML` UI method, focus/frame paint or native item recursion. Existing `xbmc.executebuiltin("Action(Select)")` may be used **only** after interception intercepts synthetic-operation delivery without forwarding it to the normal user primary action.
- No arbitrary callbacks serialized to the native TMDB service. Requests/payloads are typed, detached work and result data only.
- Do not rename behavior as fixed by sleeping, arbitrarily increasing timeouts, ignoring future results, synthesizing empty data, bypassing handoffs, altering host firewall rules, or treating nonblack/different screenshots as proof of correctness.
- Do not simplify data detachment, locale/refresh deadlines, scope verification, ordered/unseen updates or first-open missing-account resolution. No global long-lived shared result root.
- Do not cache content by `Rail.key`, media ID or set/mapping object identity where the underlying state can change in place.
- No unbounded queue/service/thread creation, result coroutines hidden in arbitrary `AlarmClock`, or half-joined background work during a modal shutdown.
- Do not force old unit tests to use real threads, races or timing. A deterministic result pump is mandatory.
- No font-value changes just because banding was observed. The renderer diagnosis selects whether a fix is justified.
- No broad Classic/legacy API replacement, API request timeout cancellation claims or unknown GUI threading behavior. Preserve blockable compatibility entry points and lifecycle/font/resource ownership as long as their contracts remain true.
- No altered queue/download/history behavior merely because those code paths can share helpers. Read-only operations regained by this plan must not unexpectedly write user queues/history or call non-whitelisted mutations.
- No releasing by counts alone. Every semantic action and UI result, including negative/cancellation cases, must be actually observed.

## Approach alternatives considered

### A — selected: stage functional correctness, identity-safe optimizations, then asynchronous dataflow using the proven dispatcher

Small independent reactive improvements are followed by generation-scoped provider operations and read-only output sharing. A window-owned coordinator—not a customer background service thread—submits typed jobs, bounds resource usage, forwards results to an event-drained UI continuation and acknowledges every terminal outcome, including stale ones.

### B — rejected: bounded synchronous simplification

Only fix small UX issues and reorder provider/cache work. This does not satisfy the requested complete asynchronous offload and retains blocking GUI callbacks.

### C — rejected: replace global launch/lifecycle architecture

Replacing core window lifecycle, Classic dispatch, TMDB worker or service transport would expand regressions beyond the audit's findings and discard useful existing isolation. Reuse both the existing durable service boundary and actual modal callback instead.

## Deliverables and ownership

### 1. Correct interactive commands and negative states

- Move actual watchlist Refresh ahead of the card-required return. Other card-only actions remain guarded.
- When entering Webshare from TMDB detail (movie/episode/query), push/preserve its complete presentation instead of discarding it. Current `NetflixController` and `_presentation_history` must both return to the originating detail before any earlier chain. Current `search`/`files` replacement semantics remain unchanged.
- After the first `onInit` render, apply `_focus_after_actions` again so empty/non-actionable rails cannot be focused solely because startup forced 5001. Empty startup falls back to real navigation/focus instead of a disabled card.
- Put loading presentation before synchronous-visible phases whose loaders currently run first. Each preview/discovery/seasosn/provider operation becomes a guarded loading/error rail (`Rail(...status="error"` or existing configuration subtype) rather than an uncaught startup failure. Preserve the expected labels and retry affordances without internal transport/token text.
- Install those rails **before starting provider work**, so the later async implementation has a truthful, visible loading state.
- Keep normal `onClick` single-select reentry protection. Async completions call neither `_primary` nor default media selection for synthetic operations.
- Show play icon only for actual file playback. Movie/episode/query Webshare-search remains visually a search action; alternative is no icon if no search asset is approved.

### 2. Bounded invocation-local read sharing

Define a small, private, per-build read context containing one detached **root document** returned by one `AtomicJsonCache.load()`.

- The scope exists only during one synchronous read phase and is explicitly not a view that tracks service writes.
- Obtain records by each exact `account_id`, snapshot `media`, language and schema key from that root; validate full completeness, generation/revision/created_at and evaluate `refresh_due` independently with each category's existing clock calls.
- Keep returned result rows detached/mutable in the existing API sense. Never alias returned `Snapshot.results` with the retained root, nor eliminate the documented detachment/peer-preservation behavior.
- The pure two-category nonmanual preview path shares one root read. Movie/show previews remain distinct, with their category-specific generations and warming decisions.
- A fast path for full two-category open can happen only if both scopes are concrete and present/valid in the shared root and neither needs service work. Otherwise fall back to the current sequential reads.
- Missing account identity is resolved sequentially as today: an earlier category may learn the account needed by a later one. Never eagerly compute the later scope from a missing identifier.
- Post-service, post-watched, manual-refresh, invalidation, generation conflict, identity/language change and service revision verification perform fresh reads in their existing order without stale root reuse.
- Share private read-only trailer/show/genre metadata reads only within this same bounded scope. The strict genre-file schema/admission rules stay intact. No new weak generic reader is substituted.

Add a small provider-compatible fallback so nonproduction fakes/custom stores that only implement current `refresh_state()`/`load()` retain their measurable behavior instead of being forced into a new method.

### 3. Bounded rendering reuse

Introduce only the proven redundant native-item write suppression:

- One window-local record per physical rail control holds a strong reference to the current immutable `Rail` and used `ListItem` content. Never reuse between controls or convert `MappingProxyType` to a mutable object.
- Only nonempty card lists are candidates. Loading/retry/empty placeholders are rebuilt through current localized label behavior.
- When `record.rail is rail`, same control can retain its populated `ListItem` array. Otherwise reset/rebuild it. Always clear unbound controls, reload immutably replaced rails and respect physical slot swaps.
- Even when reusing content, recompute display position, visibility, title/more visibility and selection. Clamp `_rail_positions` by logical `rail.key` and preserve native focus-frame and preserve-slot logic.
- Existing controller restore ordering (previous card/id → clamped index → first usable rail) remains canonical.
- Excessive re-render is acceptable if replacement semantics change; extra misses are preferable to stale pixels.

Split hero/action invalidation:

- Continue ordinary `_update_navigation()` and its own signature-based guard.
- A hero-content early return must include the **effective card's identity**, detail/home screen, service language/formatting, TMDB retry result for that card, selected placeholder and locale, screen/effective origin, queue membership values for that file, previous/next paging presence and relevant search/error state. A `None` card is a real replacement state and must clear all outputs.
- A hero fast path returns only after navigation/actions are evaluated, not before. `detail_card` is used only for `screen == "detail"`; screens use `controller.hero` normally.
- `_tmdb_matches` and details such as stale error transitions cannot be captured by the bare `_tmdb_operation_failed` bool alone.
- Keep the action/appearance state separate as a computed structure (labels, visibility, icon visibility, width/position and ordered visible controls). Compare the full computed output rather than guessing which subset of card context is sufficient. In-place queue membership updates and next/previous/back restore changes must force recalculation.
- Close-window/close_resources invalidates local signatures and rendered views; a reopened scope is not allowed to resurrect the old disposed content state.

### 4. Operation coordinator and typed result lifecycle

Create a narrow window-owned coordinator, for example `NocturneOperationCoordinator`.

#### Intent and generation

Each operation receives:

- modal object lifetime token;
- monotonically increasing presentation generation;
- operation kind and intent (rail key/category index when applicable);
- immutable search intent where applicable (query/category/sort/offset and queue epoch);
- unique per-window registration sequence;
- current presentation/source state necessary to prevent accepting into another screen or page.

A generation increments on a newer intent or close. Back, a changed query, different category/rail destination, settings and manual presentation replacement make older intents stale.

#### Work submission

Work kinds are explicitly allow-listed: nonmanual preview/open-watchlist/discovery, seasons/episodes, Webshare search and Webshare collection. A download operation is not implicitly admitted. Default local/on-demand worker size is two per modal, with duplicate-inflight suppression and an explicitly bounded pending registration queue. A rejected saturated queue produces the existing error/retry presentation, never an old or empty successful response.

Worker actions strictly return pure typed payloads detached from responses and controls, or a symbolic failure (`TMDB`, `Webshare`, `configuration`, `storage`, `unsupported`). UI code localizes existing placeholders/error messages from the UI-side operation record; no raw exception/URL/token is published to the shared GUI event queue.

The original provider method that returns one `Rail` must expose the normalized immutable `Card`/`Rail`, not a furthest-wrapped old response, sessions, exceptions or executable callbacks. Registry integration continues using the existing TMDB service-owned job/storage/drain contracts.

#### Main-thread delivery

`onAction` first drains pending terminal coordinator results **before native generic selection**, exactly like the proven spike:

- `Action(Select)` may travel from a worker with `xbmc.executebuiltin`, but is intercepted whenever an expected terminal result is queued.
- Once drained, **do not forward the synthetic operation's select or invoke Nocturne's default `onClick(1005)`**.
- A real subsequent user `Action(Select)` follows the original selector/reentry path without leaking another selection from the queue.

A drain applies to the modal object's GUI event queue. It must not make backend writes, invoke UI callbacks on an arbitrary worker, or run while the modal is still setting up an owned command.

For typed GUI assertions, record `threading.get_ident()`/result application identity outside production logs; the native spike established the initial callback identity, not unchecked poll draining correctness.

#### Terminal consumption and stale rules

Every posted terminal exactly once enters the consume/acknowledgement path. Fence only display application, not durable lifecycle cleanup:

- If current object lifetime, generation, intent identity and queue/search epoch match, map/merge result rail using the current transition ordering: replacement, slot sync, selection clamping, hero/focus recovery, output update.
- If stale/late/closed, discard presentation while still completing its terminal ACK exactly once. Do not apply to a different rail/query or restore old selections.
- If a request remains incomplete, its existing registration remains owned until its terminal/close contract; never close the host native TMDB service because one modal closed.

Window initiation scopes already have `_queue_epoch`; preserve its semantics while separating handle/generation from service's `retry_generation` and the launcher's `activation_id`.

#### On-demand worker closure

`close_resources()` and modal completion first mark the presentation closed, then stop further result application, drain registrations and detach only the modal's waiters through the existing client-close contract. The local worker(s) are bounded and daemon declared for unreclaimable network waits; do not advertise killing a hung web request that Python cannot safely cancel. A late pure result cannot call back into the closed controls. End with no new resident coordinator threads.

### 5. Existing TMDB nonblocking read path

Do not call the current private/blocking `_read_result()` on the GUI thread. Add a compatible client lifecycle with three public-or-internal observable operations:

1. `begin_operation(operation, arguments)` uses existing registration/type validation but returns its job/waiter identity.
2. `poll_if_terminal(identity)` returns `None` only while no valid terminal exists. When a validated result is ready, it returns a deep detached typed payload. Terminal reads must use the existing result-candidate/metadata digest checks and 1 MiB protocol bounds, not repeated raw manifest reads while pending.
3. `acknowledge_terminal(identity)` delegates to the existing per-waiter ACK/reconciliation behavior and cannot be duplicated by callback invocation.

Each accepted terminal receives exactly one ACK path, including stale/error/closed presentation. If an await deadline is missed, give the UI an error outcome while respecting the service's eventual terminal and existing close/detach rules rather than orphaning a registration or misreporting success.

Maintain the existing `_execute()` blocking wrapper for unrelated consumers by composing this lifecycle instead of receiving two async execution journeys. Actual nonblocking polls, terminal result identity and ACK detach state are tested independently of UI logic. Any bounded terminal read/deserialization overhead must be measured separately and not advertised as zero-cost.

### 6. Webshare boundary

Keep its token/session semantics and existing Webshare API payload, category/sort/history behavior and cap of **500** per result call. Offload search/retrieval/XML parsing/conversion work to the **window-local bounded worker**, not the TMDB service. Token revalidation happens in the same ordered operation as current code. Parsed values become detached cards at the worker boundary and are installed only if their intent is current.

The first optimization iteration preserves exact `previous`/`next` pagination values, valid-result counts and existing limit 500. No hidden API limit drop and no streaming protocol rewrite. Response sizes/raw XML/file-card counts should be recorded as per-operation metrics before contemplating protocol/payload optimization.

### 7. RA-VIS-01 diagnostic, not speculative font editing

Run a disposable native diagnostic plan in the clone:

1. Analyze existing PNG rows locally for each title/meta/plot control. Classify anomalies at control boundary, wrapped-row boundary, glyph-local rows and frame width. Use current font style, shadow, width and origin rather than resizing the whole image.
2. Match the same card in Home and detail, with identical text/artwork and actual `lookandfeel.font` while modal is open. Measure geometry/update counts and direct first-open versus repeated transitions.
3. A/B matched native probes with generous height, smaller one-line content, same wrapped width at current 1.136 versus larger diagnostic spacing. Tessellated/baseline ink positions distinguish outer clipping from row overlap.
4. Shadow-on versus shadow-off probes against an identical flat native panel. Compare duplicate same-text native controls at different positions.
5. Verify real deployed source and XML hashes, absence of old glyph slots 6101–6164 and absent stale metric modules. This excludes old per-glyph pipelines only when those facts hold on the offending runtime.

If evidence proves clipping, spacing, stale-cache invalidation or shadow compositing, narrow the eventual fix to that mechanism and perform a matched before/after PNG comparison. If ordinary repeated redraw or update churn is responsible, use the new hero/action signatures to reduce it only where the measured defect disappears. If the result remains unproven, keep it listed as open rather than obscure it with an unverified font change.

### 8. Documentation paths

Plan trajectory:
`docs/superpowers/plans/2026-11-28-nocturne-full-remediation.md`.

Progressive no-secret verification:
`docs/verification/2026-11-28-nocturne-full-remediation.md`, including exact RED→GREEN transitions,

additional measured callback counts, frame/thread identities and any remaining known limitations. README needs no release version change because no release has been authorized; any future release preparation must obey the project release checklist instead of treating the design as a release.

## Measurement and acceptance matrix

### Functional/static gates

- New negative tests cover watchlist empty/error Refresh, origin detail Back, initial actionable focus, startup exception to localized error rail, and search-icon semantics.
- Root-record invocation load counts show the two category previews share one document for warm concrete scopes, with separate state/deadlines/normalized results and unwanted identity changes never sharing one view.
- Render counters show same-exact-rail renders skip `reset/addItems/ListItem` but replacement/loading/empty/slot exchange correctly invalidate and restore/index selection. Rendering counters may never become zero in global; required first content must still appear.
- Hero/action values stay correct when same card object is retained but locale/retry/origin/queue/paging/placeholder changes and for card→None transitions.
- Full existing suite passes with no count inflation claims; new tests are measured upon execution and reported by count skip status.

### Async/event-lifecycle gates

- Synthetic completions are consumed on the GUI thread but do not make an extra real user choice.
- `begin/poll/ack` proves nonblocking pending results, terminal body detachment, terminal uniqueness and accepted try/ack/retry semantics. If a nonterminal registered result exists, close drops only the modal's waiter and never the host service.
- Show loading appears before completion. The test proves actual current `getControl(5001)` selected position/label and, separately, no nonterminal GUI blocking call.
- A stale or late result cannot replace another generation/query/rail or overwrite card selection. It does enter terminal consume/ACK exactly once.
- A saturated or closing queue fails locally with localized error instead of a frozen modal or accepted success. Closed callback controls are neither read nor modified by late work.

### Visual and performance gates

- Repeat actual Nocturne Home→Movies→Shows→details→seasons→episodes→Back→watchlist→Webshare→file detail. No synthetic account fixture.
- `action=play` path continues the confirmed Nocturne primary file play. One new accepted real 15-second playback with stop, `player.getTime()` advancing, no harness `PlayMedia` bypass and `audit=completed` only after actual stopped.
- Fresh valid full-screen pictures show both complete plot lines, no third-row fragment, white navigation/card focus without foreign red outline, and search-not-play icon appearance for Webshare search action. All nonblack/overlay checks are subject to a manual review, not substituted for it.
- RA-VIS-01 must have a measured cause/fix comparison or explicitly remain an unresolved finding. Never do a font tweak only because a screenshot looks different.
- Record native callbacks `onInit`, exact onClick types, operation-wait time outside GUI callback, first visible frame and content-ready frame separately. These cannot all be conflated with total I/O or screenshot overhead.
- Compare count of actual root JSON reads and request descriptors/source call cardinality: preview root is one bounded solve or its explicit sequential fallback is used when identity/cold service requires it. Parse raw response/XML and file-card counts for Webshare separately.
- Collect identical points for process CPU/RSS (at Home, categories ready, start/stop of playback), rather than claiming a memory leak from one sample. Compare rendering counters rather than speculating about needless pixel writes if no direct native counter exists.
- Keep baseline and post-change tests in new timestamped evidence so earlier results are not overwritten. No count claim of “x times faster” unless the exact same operation, results and environment are held materially equivalent.

## Definition of complete

Every RA-UX behavior is demonstrated in real or focused unit-negative cases, asynchronous jobs cannot write outside window ownership or lose terminal lifecycle state, cache and render invariants are preserved, source-family callbacks avoid blocking except terminal decode/canvas, functional playback stops exactly, and the newly measured perf report states actual improvement in callback latency and unnecessary-read function/write reductions.

RA-VIS-01 is the only allowed explicitly unresolved finding, and only if the measurement sequence really does not isolate its cause. Its documentation must include what was ruled out, the collected local/native pixels and the next discriminating test rather than a claim of completion.

## Builder-check resolutions incorporated before approval

### Real selections versus synthetic completions and close races

The first spike deliberately asked whether an event can be delivered without being forwarded, not whether it is a correct completion protocol. It does **not** authorize using `Action(Select)` for production asynchronous completions.

The final design instead uses a dedicated Nocturne **notification-control focus**. Both Nocturne layouts will carry a small noninteractive notification control with a unique ID in this addon, using a zero-impact reserved geometry—not a primary/action/list control. A pending worker posts `Control.SetFocus(<NocturneNotificationControlID>)`, and `onFocus` recognizes it as the continuance for `OperationCoordinator.drain()`:

- Any genuine Enter/Select, `SendClick`, mouse click or existing `onClick` pair keeps its own native `_native_select_control` and `_select_in_progress` ownership. Workers never create or synchronize those user-action flags.
- A notification-control event is drain-only. It never asks a rail, selects media, focuses a CTA, calls `_primary`, hands off destination or invokes the original user `onClick` for an unrelated active control.
- The prepared notification control exists in the same Nocturne XML only while that custom modal owns notifications. It is not in native classification, pagination, hero, action or any visible navigation mapping, and no user-provided text/media is used as its label.
- At close, `resources_closed` is published before waiting/draining. No new wakeup can be registered. A queued delivery whose record contains an invalid lifetime token is ignored along any GUI path; any stale terminal is only consumed by safe lifecycle code, never applied to another presentation or current other window.
- Object lifetime is part of the event identity. A notification introduced by another modal object/closed owned sequence is inert even if it arrives after activation transitions. Its nonexistent/unopened notification registration is never treated as reason to navigate, play or reinitialize `onInit`.

Required proof includes a race with a genuine `SendClick` already in flight, notification-focus delivery to the correct window, a delivery that arrives after `close_resources`, and a delivery arriving on no active result owner. In these tests there must be exactly one intended real select and no extra primary/play invocation. A summary cannot use a mere harmless recording of `window._close_once()` as evidence of correct closing.

`Action(Select)` is not allowed in the production coordinator as the wake-up mechanism, although the initial exploratory spike may remain in its external audit evidence as a rejected candidate.

### Explicit operation boundary

The default allow-list is read-only plus-refresh only:

- read-watchlist preview and ordinary async open;
- **manual watchlist Refresh**, including the separate service-called fresh revision/final snapshot validation;
- public/discovery lazy rails;
- seasons and episodes;
- Webshare search and collection.

Keep synchronous: `mark_watched`, queue/dequeue/remove-history, settings changes, search-history mutations, per-operation text input and direct `RunPlugin` downloads/trailer/info. A synchronous mutation never shares an orchestration ticket with a read that started before its commit. Its existing effect is finalized first, exactly as today. Only then can the next wear/read—such as updated watchlist opening or search refresh—use a fresh coordinator generation. In-place mutations such as queue membership still directly update local presentation state/current action labels and invalidate hero-appearance signatures on the GUI thread.

The async coordinator API is not a general executor for arbitrary user callbacks. API operations and their builders map only to the allow-listed pure values. Typed fresh-data payloads are `Rail`, a bounded tuple thereof, service normalized records or typed error codes/labels; downloading or accepting a generic event of executable application behavior is out of scope.

### Read-core asynchronous criterion versus strict worker shutdown

The source-family callback may complete after deferred notify/drain, with bounded terminal decode time. It must not spin for service results on the GUI thread or repeat blocking joint manifest/file reads. A worker may not merely be wrapped future that still culminates in blocking `_read_result()` on the GUI path.

Shutdown has two gates:

1. `CLOSE_DRAIN_BUDGET_MS = 500`, which is a **wait budget, not an authorization to look unresponsive**. `close_resources()` marks window lifetime closed, refuses new jobs and unregisters per-modal pending waiters. The coordinator asks joinable active/queued workers to finish pending terminal lifecycle cleanup. It does not render, execute callbacks or enter provider UI during this budget.
2. No residual coordinator worker waits after that budget are accepted as normal completion. If worker termination cannot join because a provider blocks, the run records `WORKER_LIFECYCLE_TIMEOUT` and **fails** the worker-lifecycle acceptance requirement. It must never claim a completed clean shutdown, cancellation, or thread-free status.

There is no daemon-thread loophole hidden in the completion definition. A worker remains bounded by its provider API and execution timeout contracts; if it lingers past the test budget, the state is explicit and completion remains blocked. Supporting tests validate the true joinable-worker count after closure, not just text output from an ignored `is_alive` check or existence of a heartbeat. A test whose blocked worker does not end must remain red rather than silently permitting residual workers as a limitation.

RA-VIS-01 therefore remains the **only possible documented unresolved component**, and only after all scheduled diagnostic evidence is actually gathered. The lifecycle timeout cannot be waived or renamed as an acceptable note.

The shutdown tests cover cancellation before posting, while a synthetic is in flight, during final drain and during an uncancellable provider's behavior. They assert no wakeups after `resources_closed`, no additional accepted result, no unexpected new presentation, no duplicate ACK and no worker roster left alive by design. If the provider itself cannot be closed safely, the test demonstrates the failure instead of pretending its daemon behavior is solved.
