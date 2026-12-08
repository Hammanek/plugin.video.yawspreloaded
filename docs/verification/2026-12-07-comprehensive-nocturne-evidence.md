# Comprehensive Nocturne 2.3.3 — authoritative evidence index

- **Datum closeoutu phase 1:** 2026-12-08 (plán a primární evidence jsou datované 2026-12-07).
- **Plan/spec:** [implementation plan](../superpowers/plans/2026-12-07-complete-nocturne-verification.md), [design](../superpowers/specs/2026-12-07-complete-nocturne-verification-design.md).
- **Base comprehensive větve:** `1be8d18f41bb1f38c9b3dd204a4ec3a9b0fb3732`.
- **Jediná reviewed produkční změna nad base:** pointer coordinate handling v `yawsp_app/netflix_window.py`, SHA-256 `930a1305bd74a303d9c3b76b258a2696fdf9bf5a16a0f23cad0e786737f3c35f`; odpovídající regrese `tests/test_netflix_window.py`, SHA-256 `7eda62e58f49901895d88b75bc7ef141df93a8d72749a851eeb3aa3ef81602b9`.
- **Zachovaná úprava plánu:** pouze explicitně odděluje cold-entry a supporting existing-screen CTA a definuje empty-inert jako obousměrné přeskočení inertního statusu; není to rozšíření nativního výsledku.
- **Ověřený package/source HEAD fáze 2:** `f11ff78d80fcb6c61c5b8dda292b0a75610fa42c`.
- **Aktuální FINAL ZIP:** `plugin.video.yawspreloaded-2.3.3.zip`, verze **2.3.3**, **301013 bajtů**, **60 members**, SHA-256 **`e517e844f195d6a7a2e6f46209ea33950910a5e866014ccd7c05f6108b9020b9`**. Nezávislé CRC/safety/source kontroly prošly 60/60 a jedna ordinary Store GUI instalace skončila s 60/60 installed-runtime bajtovými shodami a čistým uzavřeným procesním stavem. **Phase 2 mechanical PASS je pouze archive/install/runtime PASS, nikoli upgrade native verdiktů.** Absolutní report path: `C:\Users\jkrat\.local\share\opencode\worktree\8ce1a2\nocturne-remote-router\.superpowers\sdd\2026-12-07-complete-nocturne-verification\task-8-phase2-report.md`; primární artefakty jsou v externím `C:\Users\jkrat\AppData\Local\Temp\opencode\complete-nocturne\release-evidence\phase2\` a `release-evidence\phase2-commands\`.
- **Původní baseline ZIP — pouze historie:** 300852 bajtů, 60 members, SHA-256 `836a8fc03faad94541e19efc5878056de9b47e1c5d4343549472aa8924982121`. Je zachován externě a není aktuální balíček.
- **Oddělený docs closeout:** případný pozdější dokumentační commit mění pouze README/docs a není zdrojem ani obsahem bajtů FINAL archivu; package/source HEAD zůstává `f11ff78…`.
- **Evidence root:** `C:\Users\jkrat\AppData\Local\Temp\opencode\complete-nocturne\`. Per-task SDD zprávy jsou v `.superpowers/sdd/2026-12-07-complete-nocturne-verification/` a nejsou součástí release commitu.

Tento dokument uvádí **current reviewed dispositions**. Nepřevádí `NOT_REACHED`, `NOT_RUN`, timeout nebo harness/setup limit na PASS. Unit/mock/offline validátor ověřuje pouze svůj kontrakt; `SYNTHETIC_FIXTURE`, `SIMULATED_FAULT`, `SIMULATED_PENDING_READ` a `ISOLATED_ENVIRONMENT` se nikdy neslučují se skutečným provider playbackem, reálným účtem nebo fyzickou TV akceptací.

## Task 1 — reálný provider playback a Stop

| Scénář | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| Ordinary Nocturne resolver→owned starter→player | **BLOCKED/INCONCLUSIVE** | Jeden resolve `success`, jeden starter a jeden `player.play`; jeden native `Started` s `is_video=0`, `time_ms=0`, `duration_ms=0`. |
| Skutečná video akceptace | **NOT REACHED / no actual playback PASS** | Během bounded 45 s `AVStarted=0`, fullscreen/progress/rendered frames `0`. Nebyl použit local fixture ani náhradní stream. |
| Visible Stop a original-row restore | **NOT_RUN; žádný Stop PASS** | `visible_stop_count=0`. Spontánní/player failure-path `Stopped` nastal 1016 ms po `Started` a 44172 ms před prvním viditelným Alt+F4; není to visible Stop, natural Ended ani důkaz obnovy řádku. |
| Classic A/B a bounded response diagnostika | **INCONCLUSIVE pro příčinu** | Classic rovněž selhal před AV se dvěma generic demux/decoder-class záznamy. Samostatný diagnostic probe bez player startu obdržel HTTP 206 po jednom redirectu, `content_type_class=html`, nejistý `UNKNOWN` read; nedokazuje HTML/video/container, provider outage ani produkční defect. Neexistuje nezávislá A↔B immutable-identity korelace. |
| Helper a restoration | **Helper-only PASS / cleanup PASS** | Stop validator `5/5` synthetic expected outcomes; native success validation nebyla spuštěna. Restore 83/83 installed files a 60/60 archive, original `advancedsettings.xml` SHA-256 `1ee0fb225d625a37da28dc903817f16310ac43ca5bfc1961b28c6b013574bd45`. Cleanup není playback acceptance. |

Primární evidence: SDD `task-1-report.md`; `provider-playback-evidence/provider-player-attempt-1.json` SHA-256 `49ba1bc567f5770ade2d8fe05a7facdea60df5459192143ec32d8dded1d6bf81`; `classic-ab-final/classic-run.json`; `remote-response/response-run.json`; `final-response-and-restoration.json`. Review přijal BLOCKED a nedoporučil produkční opravu bez důkazu.

## Task 2 — reálný provider natural Ended

| Scénář | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| Positive-playback prerequisite | **BLOCKED** | Task 1 nemá AVStarted, kladný progress, fullscreen/rendered frame, finite playable duration ani real Stop restore. HTTP 206 ani `Started` prerequisite nenahrazují. |
| Visible seek→natural Ended→restore | **NOT_EXECUTED / BLOCKED prerequisite** | Nebyl vybrán další soubor, spuštěn Kodi, proveden seek ani vyvolán či pozorován natural Ended. Stop, close, fixture nebo privátní callback nebyly použity jako náhrada. |
| Native `validate_provider_ended()` | **NOT_RUN** | Neexistuje native Task 2 record; restore, post-end arrows/Back, no-replay a no-leak se proto nehodnotí jako native PASS. |
| Offline helper | **44/44 synthetic expected outcomes** | Dva valid synthetic variants a 42 rejected variants po dvou reviewed oracle opravách; ověřuje mimo jiné `AVStarted < visible seek < seek_observed`, EOF timing a cleanup ordering. Není native evidence. |

Primární evidence: SDD `task-2-report.md`; `provider-playback-evidence/ended-prerequisite-verification.json`; `ended-validator-self-tests-fix2-green.stdout.txt`; final helper `provider_playback_harness.py` SHA-256 `507fa1e51944e70c22cec9e083ff2432a9694a7769d4327aa1b1bd6369f4c708`. Real outcome zůstává **BLOCKED**, ne PASS.

## Task 3 — CTA/focus, scrollbar a stable-empty UI

### Per-scenario dispositions

| Scénář | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| Wheel down/up, PageDown/PageUp | **bounded PASS** | Measured offsets wheel `169→301`, PageDown `301→747`, PageUp `747→117`; nebyly odvozeny z dragu. |
| Current exposed object a read-only aktivace | **bounded PASS** | Control/focus 5612, section/card 2/12, offset 117, všechny current-slot/focus/object identity booleans 1; právě jedna intended aktivace do detailu. |
| amount2 drag conversion | **bounded PASS pouze Kodi 21.2, 1920×1080, public fixture** | Pět action-106 scrollů `169→221→249→276→331→384`; computed target = actual pokaždé. Platí pro dosažené 720/1080 heights, ne pro DPI/windowed/other-resolution obecně. |
| První trough click | **FAIL — unresolved** | Po první opravě stale 386 vytvořil `384→384`. Po druhé opravě se 990 převedlo na 660 a cache se změnila 386→660, ale skutečný CLICK5703 a `384→384` skončily **31 ms před** action-100 refresh. Verifier stále vrací `no effective changed offset for trough_click`. |
| Celkový scrollbar requirement | **FAIL** | Drag, wheel a Page nečiní první trough úspěšným; žádná třetí produkční oprava ani další aktivace nebyla vykonána. |
| Home CTA před NEW PRESENT | **INCONCLUSIVE** | Skutečný read/PRESENT proběhl, ale bounded input neprošel visible pre-PRESENT CTA příležitostí. |
| Movies a cold-entry CTA | **INCONCLUSIVE / native condition not established** | Setup zůstal na Home, pozdější follow-up nepředal scenario input. Cold-entry není prokázán. |
| Supporting existing-screen CTA | **INCONCLUSIVE_SETUP; není cold-entry coverage** | Movies existovala, ale focus zůstal 2002 bez identity-consistent grid card a selected cold-read case nezačal. |
| Stable empty-inert bidirectional skip | **INCONCLUSIVE_AUTOMATION_ARROW_DELIVERY** | Acceptance slice nemá required Down→section 4→Up. Down začal po native přechodu na 1005; žádný section-4 landing ani následný Up nebyl pozorován. |
| Six-column/partial/long/fallback rendering | **PASS, rendering-only** | Partial rows, clipping dlouhého public labelu, localized 30408 fallback a žádný naměřený overlap/slot mismatch. Neprokazuje stable directional focus. |

### Dvě reviewed source opravy — skutečná RED→GREEN historie, ne „vyřešeno“

1. **amount2 render-pixel→logical conversion:** nové regrese nejprve RED (tři amount2 subcases zůstaly offset 0; `Ran 2 tests`, `FAILED (failures=3)`). Po minimální konverzi a zachovaných fallbackech focused `4/4`, relevant window/webshare `422/422`, full `1272` tests `OK (skipped=3)`. Native acceptance pak prokázala bounded drag PASS, ale trough FAIL kvůli stale cache.
2. **action-100 pre-cache:** nový real trough-sequence test nejprve RED `269 != 519`; po změně focused `5/5`, relevant `425/425`, full `1275` tests `OK (skipped=3)`. Druhá native acceptance opět prokázala drag PASS, ale **první trough FAIL**: refresh přišel až po skutečném click/scroll. Unit GREEN proto není native solved claim.

Reviewed aktuální zdroj zachovává obě malé změny; reviewed smyčka byla po dvou opravách zastavena. Primární evidence: SDD `task-3-report.md`, `task-3-pointer-tdd-report.md`, `task-3-trough-tdd-report.md`, `task-3-pointer-native-acceptance-report.md`, `task-3-cta-empty-completion-report.md`; `ui-edge-evidence/targeted/pointer-native-acceptance.json` a `pointer-native-acceptance-round2.json`; `existing-screen-cta-completion.json`; `empty-skip-completion.json`. Poslední external helper výsledky `53/53`, targeted `13/13`, base `18/18` jsou offline supporting checks, nikoli upgrade native dispositions.

## Task 4 — izolovaný native Click/SELECT

| Scénář | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| Click-only | **PASS, supporting only** | První odděleně hodnocený physical click: jeden CLICK, jeden ACTIVATE, zero SELECT, public identity 910014 a jedno Home→detail. Pozdější exploratory attempts se neagregují. |
| `Input.ExecuteAction({"action":"select"})` | **BLOCKED before service/call** | Kodi 21.2 nemá doložený loopback-only bind control; web server nebyl povolen, credentials/calls 0. |
| `Input.Select` | **BLOCKED before service/call** | Samostatná metoda se stejným service blockerem; nebyla zavolána ani přejmenována na ExecuteAction. |
| Fresh matching Click→SELECT echo | **INCONCLUSIVE** | Dedicated process měl zero Click a zero ACTIVATE; absenci SELECT nelze hodnotit jako semantic echo. |
| Missing/expired token + fresh Enter | **INCONCLUSIVE** | ACTION100 spotřeboval token před opožděným Enterem; pozdější SELECT měl 437000 µs od click-handler tokenu (native SELECT 562000 µs), ale `token_present=0`. Není to expired-live-token PASS/FAIL. |
| Fresh independent non-SELECT cancel | **INCONCLUSIVE** | ACTION100 již vymazal token před RIGHT; RIGHT tedy nerušil živý fresh Click token. |
| Early Enter while token valid | **INCONCLUSIVE / intentional ambiguity** | Offline oracle povoluje NOP i ACTIVATE s odpovídajícím count; native outcome se nevyrábí. |
| Isolated setup/cleanup | **PASS, environment-only** | Oficiální portable Kodi 21.2, services nakonec disabled, Kodi process 0, Store profile/archive/settings zachovány. Nepodporuje žádnou Input API PASS. |

Offline missing-token oracle byl po review opraven RED→GREEN na **25/25**, včetně genuinely no-Click/no-history fresh Enter. Tato oprava externího pomocníka native verdikt nemění. Primární evidence: SDD `task-4-report.md`; `native-input-evidence/final-dispositions.json`; `exploratory-combined/click-only-validation.json`; `fresh-missing/missing-attempt-01.json`; `fresh-cancel/cancel-attempt-01.json`; `fix-round1-green.txt`; `task-4-fix-round1-review.diff`.

## Task 5 — skutečný fontscope, XML a obrazovky

| Scénář | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| Production `NocturneFontScope` a XML | **bounded PASS v ISOLATED_ENVIRONMENT** | `production_scope_used=1`, `NetflixFontsetHome.xml`, jedna activation, žádný forced no-op, classic retained owner ani mid-activation layout switch. |
| Registrace písem | **bounded PASS** | Jedna managed fontset s exact 11 aliases a skutečnými font files; jde o public synthetic content, ne Store typography. |
| Home | **bounded PASS** | Quiescent stable layout, public card 910001/focus 5600, CTA 1005/1006/1007/1009; long public label bez pozorovaného overlapu. |
| Media grid | **bounded PASS** | Public card 910101/focus 5614 po native Right, readable labels a žádný pozorovaný overlap v daném capture. |
| Media-grid hero-specific fallback 910002 | **INCONCLUSIVE/NOT_REACHED** | CTA fallback rendering existoval, ale required target/`hero_fallback=1` nebyl dosažen před `TRACE_TIMEOUT`. Pozdější Home telemetry není náhrada. |
| Detail, Search, files | **INCONCLUSIVE/NOT_REACHED** | Žádné callbacky/screenshots/files reads; bounded route skončil `RuntimeError:TRACE_TIMEOUT`, activation count 1/retry 0. |
| Previous-font/resource/profile restoration | **PASS pro jednu vykonanou activation** | `previous_font_restored=1`, `RESOURCES_CLOSED=1`, managed backup hash zachován, active/pending/workers/live 0, 1482 portable files a Store stav restored. Nepokrývá nespozorované obrazovky. |

Overall Task 5 je **INCONCLUSIVE**, nikoli full-screen PASS. Primární evidence: SDD `task-5-report.md`; `fontscope-evidence/native-summary.json`, `callback-traces.json`, `cleanup-verification.json`; public screenshots `01-home-long-public-label.public-fixture.png` SHA-256 `a0e47e489e3af75da7277aa690533060c1e1eeb62a1042dde73c602711134225` a `02-media-grid.public-fixture.png` SHA-256 `59a8f75f6ce6227c89876e5923f5fb4d19ec43ed014291fd77b7c8bfb22d96e5`.

## Task 6 — alternativní Kodi release a skin

| Prostředí | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| Kodi 21.3 / Estuary 4.0.0 | **INCONCLUSIVE** | Jedna process activation, zero retries; zero F12/public input, WindowXML bind/onInit, screens a screenshots. Finalizer `KODI_WINDOW_NOT_FOUND_FOR_DISPOSABLE_PID` přepsal primary exception, která je proto UNKNOWN. |
| Kodi 21.2 / Confluence 5.0.9 | **INCONCLUSIVE** | Jedna process activation, zero retries; `SetForegroundWindow` selhal před F12; zero WindowXML callbacks/screenshots. |
| Font activation/fallback, Home/media/Search/files/focus/Back | **INCONCLUSIVE/NOT_REACHED v obou řádcích** | Static prerequisites a selected expected layout nejsou native observation. Žádný compatibility PASS ani product FAIL není doložen. |
| Cleanup | **PASS, environment-only** | Prepared portable/Font.xml/Store restore, process list empty. Forced disposable-process cleanup není Nocturne graceful-close evidence. |

Primární evidence: SDD `task-6-report.md`; `alternate-environment-evidence/release-21.3-estuary/native-process.json` a `skin-21.2-confluence/native-process.json`; per-row `environment-manifest.json`; `global-restoration.json`. Official Kodi 21.3 artifact SHA-256 `2c46c2bd60b38bb60eb0a5e3468bfd43e9235521eae2910b8c81455e46335c5c`, Confluence 5.0.9 ZIP SHA-256 `c7a7f7410ebf9caff10bf30c4616c3585183b4116249749e342489e02adceb96`. Offline derivation RED 3/10→GREEN **10/10** opravil supported-input/error metadata, ne native výsledek.

## Task 7 — controlled mutation a lifecycle

| Scénář/skupina | Current disposition | Přesný důkaz a mez |
| --- | --- | --- |
| `focus_navigation_no_mutation` | **native PASS pouze pro tento scénář** | Skutečná Home→Movies (2002)→Home (2001) visible CLICK route, discovery/previews only, mutation/watched/real counters 0. |
| `browse_no_watched` | **INCONCLUSIVE/NOT_REACHED** | Recent-files browse proof absent. |
| `enqueue`, `dequeue_queue_mapping`, `history_removal` | **INCONCLUSIVE/NOT_REACHED** | Žádný native resolver/terminal/membership/label→dispatch důkaz. |
| `watched_success`, `watched_error`, `watched_bounded_retry`, `watched_empty_inert` | **INCONCLUSIVE/NOT_REACHED** | Žádný native watched write/fault/retry/refreshed membership; offline `SIMULATED_FAULT` není native invocation. |
| `held_mutation_stale_epoch` | **INCONCLUSIVE/NOT_REACHED** | Žádný held result, epoch transition, later intent, ACK/stale terminal/replay proof. |
| `settings_return_no_mutation`, `synthetic_playback_return_no_watched` | **INCONCLUSIVE/NOT_REACHED** | Žádný native Settings cyklus; zero `SYNTHETIC_PLAYBACK_RETURN` events. synthetic fixture playback se nestává provider playbackem. |
| Real-account/live-account acceptance | **NOT ESTABLISHED** | Žádný real provider/network/account/playback/query call; žádná live mutace se neprováděla. |
| Native restore | **PASS, cleanup-only** | RUN_EXIT/RESOURCES_CLOSED, resources 0, restore 83/83 a 60/60, original advancedsettings. Neupgradeuje žádný unreached case. |

Offline external oracle po dvou reviewed fix rounds **18/18** testuje outcome provenance, bounded retry linkage, membership a pending-action guards. Focused production tests **182/182** byly dřívější supporting evidence, ne nová native mutace. Primární evidence: SDD `task-7-report.md`; `mutation-evidence/case-outcomes.json`, `native-public-trace.json`, `native-run-summary.json`, `post-restore-validation.json`; screenshot `focus_navigation_no_mutation.png` SHA-256 `295c2197dfeecb9b156d15eb114ab93821b513978896f1f408690a2c06895284`; scoped diffs `task-7-fix-round1-review.diff`, `task-7-fix-round2-review.diff`.

## Deferred Minor položky — explicitně ponecháno, žádná skrytá oprava

- **Task 3 test attribution:** invalid-screen-height cases sdílejí `_grid_pointer_y`, takže pozdější subcases mohou použít cache namísto fresh fallback. Neblocking test-limit; reviewed source se kvůli němu neměnil a nepoužívá se k native generalizaci.
- **Task 4 RPC ingestion:** public allowlist neobsahuje `RPC_RESPONSE`, `request_id` a `method`, které by budoucí direct validator potřeboval. RPC nyní neběžel a zůstal BLOCKED; žádná implementace se v Task 8 neschovává do přípravy release.
- **Task 4 cancel metadata:** odvozený summary má null route/token, zatímco retained RIGHT record ukazuje `NOP`, `token_present=0`, `remaining=0`. Nativní variant je nadále INCONCLUSIVE; metadata se vydává jako omezení, ne jako nová acceptance.
- **Task 5 hero telemetry:** pozdější Home fallback neplní media-grid hero target 910002. Ten zůstává NOT_REACHED.
- **Task 5 unobserved fields:** prázdné `screen_layout_changed` a vacuous quiescent hodnoty nejsou důkaz Search/files/detail. Rozhodující je `observed=0` a výše uvedené NOT_REACHED.
- **Task 6 window binding:** nepoužitý `process` parameter neprokazuje PID-bound window lookup. Confluence visible-window poznámka ani release cleanup se neupgradují na native availability/layout claim.
- **Task 7 operator identity mismatch:** operator použil unused file-ID `940060` místo fixture `930060`. Jde o harness limitation, ne product failure a ne důvod k další aktivaci; native mutation dispositions se nemění.

Task 8 phase 1 prováděla pouze tuto dokumentaci, fyzický checklist, lokální commit již reviewed runtime/test/plan změn a poté test/integrity evidence na commitnutém HEAD. Neobsahovala žádnou nepřiznanou remediation, novou native aktivaci, Tasks 1–7 rerun, ZIP rebuild/move/install, tag, push, merge, publikaci ani worktree removal.

## Test a release vrstvy

- Base comprehensive: `1266` tests `OK (skipped=3)`; první pointer TDD: `1272`; druhý pointer TDD: `1275` tests `OK (skipped=3)`. To jsou **historické source-fix evidence**, nikoli automaticky výsledek phase-1 commitnutého HEAD.
- Phase-1 focused + `python -B -m unittest discover -s tests -q`, `git diff --check`, status a source/doc hashes byly zapsány do externího `release-evidence` a SDD phase-1 reportu. Žádný z těchto běhů není nativní důkaz.
- Starší archiv/instalace 60/60 uvedené v [hlavní historické zprávě](2026-12-07-nocturne-remote-router.md) patří commitům před comprehensive plánem. **Phase 2 je nyní dokončená s bounded mechanical PASS:** FINAL archiv `e517e844…`/301013 bajtů má 60/60 CRC, safe-member a package/source-HEAD shody a jedna ordinary GUI instalace potvrdila 60/60 installed bajtů proti ZIP i HEAD `f11ff78…`, čistý profil a Kodi procesy 0. Pozdější docs-closeout commit mění jen dokumentaci, nikoli archiv/runtime.
- Fyzická TV/remote akceptace je samostatný [nezaškrtnutý uživatelský checklist](2026-12-07-nocturne-manual-tv-checklist.md). Agent netvrdí žádný fyzický hardware výsledek.
