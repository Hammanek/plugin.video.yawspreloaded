# Nocturne Remote Router 2.3.3 — ověření a nativní akceptace

- **Datum:** 2026-12-07
- **Připravovaná verze:** `2.3.3`
- **Historický produkční základ předchozí nativní akceptace:** `4d57d4adc2ae95b9ee58d7f2caadb680315f4b78`; nepopisuje samostatně novou comprehensive matici
- **Základ comprehensive plánu:** `1be8d18f41bb1f38c9b3dd204a4ec3a9b0fb3732`; reviewed kandidát Tasks 3/8 k němu přidává pouze pointer konverzi/action-100 cache, jejich regrese a upřesněný plán
- **Reviewed pointer zdroj/test před phase-1 commitem:** `yawsp_app/netflix_window.py` SHA-256 `930a1305bd74a303d9c3b76b258a2696fdf9bf5a16a0f23cad0e786737f3c35f`; `tests/test_netflix_window.py` SHA-256 `7eda62e58f49901895d88b75bc7ef141df93a8d72749a851eeb3aa3ef81602b9`
- **Historický router základ:** `5ed56542850e5cf1e439d500283ca03a5c2c265f`; starší výsledky níže zůstávají jako historie oprav, nikoli poslední native/runtime stav
- **Aktuální authoritative souhrn:** [comprehensive evidence](2026-12-07-comprehensive-nocturne-evidence.md); následující aktuální tabulka má přednost před přechodovými texty v historických sekcích
- **Rozsah:** centrální remote router, WindowXML prezentace, retry/Settings, playback/mutace a deterministická navigační matice

## Aktuální verdikt po reviewed Tasks 1–7 (2026-12-08)

| Task | Aktuální dispečink, bez slučování scénářů |
| --- | --- |
| 1 — reálný provider, playback a Stop | **BLOCKED/INCONCLUSIVE před AVStarted; žádné skutečné video ani viditelný Stop PASS.** Resolver a starter proběhly jednou, ale `AVStarted=0`, pozitivní progress/fullscreen/frames nebyly doloženy a `visible_stop_count=0`. Pozdější spontánní `Stopped` není uživatelský Stop ani obnova původního řádku. |
| 2 — reálný provider natural Ended | **BLOCKED prerequisite; native Ended/seek/restore NOT_EXECUTED.** Chybí povinná skutečná přehrávaná media z Task 1. Offline validator má po dvou opravách `44/44`; není to důkaz Ended. |
| 3 — CTA, pointer, rendering a empty-inert | Wheel/PageUp/PageDown a current-object aktivace **bounded PASS**; amount2 drag konverze na Kodi 21.2/1920×1080 **bounded PASS**; partial/long/fallback rendering **PASS**. **První trough click po obou reviewed opravách stále FAIL a není vyřešen.** Home/Movies/cold-entry a supporting CTA jsou **INCONCLUSIVE**; empty-inert Up/Down je **INCONCLUSIVE AUTOMATION_ARROW_DELIVERY**. Celkový scrollbar požadavek je **FAIL**. |
| 4 — izolovaný Click/SELECT | **Overall INCONCLUSIVE.** Pouze click-only má supporting **PASS**. `Input.ExecuteAction` i samostatné `Input.Select` jsou **BLOCKED před spuštěním služby/jakýmkoli callem** kvůli nedoložitelnému loopback-only bindu. Matching echo, expired/missing token a independent cancel zůstávají **INCONCLUSIVE**; opravený offline missing-token oracle `25/25` nativní verdikt nemění. |
| 5 — fonty a obrazovky | Skutečný produkční `NocturneFontScope`, **11 aliasů**, `NetflixFontsetHome.xml`, Home a media grid mají **bounded PASS v ISOLATED_ENVIRONMENT/SYNTHETIC_FIXTURE**; restorace a quiescence **PASS**. Hero-specifický media-grid fallback, detail, Search/files jsou **INCONCLUSIVE/NOT_REACHED** po `TRACE_TIMEOUT`; overall **INCONCLUSIVE**. |
| 6 — alternativní prostředí | Kodi **21.3/Estuary 4.0.0** i Kodi **21.2/Confluence 5.0.9** jsou **INCONCLUSIVE**: nula WindowXML callbacků a screenshotů, žádné F12 ani dodaný vstup. Offline opravený derivation summary `10/10` nezakládá compatibility PASS ani produktový FAIL. |
| 7 — kontrolované mutace | Pouze `focus_navigation_no_mutation` Home→Movies→Home je native **PASS**. Enqueue, dequeue/mapping, history removal, watched success/error/retry/empty-inert, held stale-epoch, Settings return, synthetic playback return a browse-no-watched jsou všechny **INCONCLUSIVE/NOT_REACHED**. Offline oracle `18/18` nezakládá native synthetic-mutation ani live-account acceptance. |

Podrobné scénáře, primární evidence, pointer RED→GREEN historie a všechny deferred Minor poznámky jsou v [samostatném comprehensive indexu](2026-12-07-comprehensive-nocturne-evidence.md). [Fyzický TV/remote checklist](2026-12-07-nocturne-manual-tv-checklist.md) zůstává celý nezaškrtnutý a čeká na uživatele. Původní lokální ZIP (`300852` bajtů, SHA-256 `836a8fc03faad94541e19efc5878056de9b47e1c5d4343549472aa8924982121`) zůstal v phase 1 bajtově nedotčený; **neobsahuje reviewed pointer diff z Task 3 a není fresh archivem phase-1 kandidáta**. Žádný tag, push, merge, publikace, ZIP rebuild ani nová instalace nebyly v phase 1 provedeny.

## Nástupný Phase 2 — aktuální FINAL artefakt a instalace

Na package/source HEAD **`f11ff78d80fcb6c61c5b8dda292b0a75610fa42c`** vznikl po whole-branch review nový FINAL `plugin.video.yawspreloaded-2.3.3.zip`: verze **2.3.3**, **301013 bajtů**, **60 members**, SHA-256 **`e517e844f195d6a7a2e6f46209ea33950910a5e866014ccd7c05f6108b9020b9`**. Původní `836a8fc…`/300852 je pouze externě zachovaná baseline historie. Nezávislé CRC/safety/source kontroly prošly 60/60 a jedna ordinary Microsoft Store GUI instalace skončila normálním uzavřením, 60/60 installed-runtime shodami proti FINAL ZIP i HEAD, žádným diagnostic/generated residual a Kodi procesy 0. **Phase 2 mechanical PASS** se týká pouze balíčku, instalace a clean runtime; nemění žádný native verdikt výše. Report je `C:\Users\jkrat\.local\share\opencode\worktree\8ce1a2\nocturne-remote-router\.superpowers\sdd\2026-12-07-complete-nocturne-verification\task-8-phase2-report.md`, primární důkazy externí `C:\Users\jkrat\AppData\Local\Temp\opencode\complete-nocturne\release-evidence\phase2\` a `release-evidence\phase2-commands\`. Případný docs-closeout commit mění pouze dokumentaci, nikoli archiv/runtime, a package/source HEAD zůstává `f11ff78…`.

## Hranice důkazu

Původní část této zprávy je **unit/mock verified**. Používá Python unit testy, skutečné produkční WindowXML/native-router adaptéry v testovacím harnessu, Kodi nativní dvojníky, kontrolované providery a injektované monotonické hodiny. Samo o sobě neověřuje GPU/texturu, nativní doručení vstupu ani vzdálenou službu.

Před dodatečnou kontrolou platil historický stav: **Nebyl spuštěn žádný reálný Kodi, TV test, fyzický dálkový ovladač, síťový provider ani skutečné přehrávání pro tuto novou routerovou matici.** Dodatečná živá kontrola v Kodi 21.2 s reálným uživatelským profilem a daty je zaznamenána odděleně níže. Nebyl proveden TV test s fyzickým dálkovým ovladačem; vstup šel přes Windows do skutečného Kodi okna. Starší nativní zprávy v `docs/verification/` dokumentují jiné historické stavy a nejsou důkazem aktuálního routeru.

Hodnota `0.250` sekundy je laditelný počáteční implementační parametr SELECT korelace. Hodnoty `0.249` a `0.250` v testech ověřují hranici `elapsed < 0.250` s fake clock; **nejde o měření Kodi**, skutečného Click → SELECT zpoždění ani univerzální potvrzení přítomnosti či pořadí echo události. Test `59999` je nativní focus double a drain kontrakt, ne důkaz skutečného Kodi fokusu. Úspěšný unit/mock výsledek proto neznamená dokončenou TV akceptaci.

## Testovaná matice

### Deterministická matice z Task 8A a produkčních oprav

| Oblast | Přesný rozsah a kontrolované hodnoty | Výsledek v dodané evidenci |
| --- | --- | --- |
| Dlouhá cesta všemi obrazovkami | Reálné WindowXML/native-router cesty přes Home, Movies, Series, Watchlist, Search, Queue, History, detail, seasons, episodes a files. Seeded arrows, OK, Back, Page `5`/`6`, wheel `104`/`105` a notification `59999`; neúplná poslední řada s 19 soubory; bounded 400-input journey. Kontroly viditelného stabilního fokusu, shody grid target/selected/hero, unikátních bounded slotů, exact Back cest, absence duplicitních query/play/mutací a exact playback presentation snapshotu. | `test_seeded_full_navigation_and_terminal_action_matrix`: PASS |
| Loading/error/empty/partial | Řízené pending reads pro files, Queue a History; SELECT během loading a sentinel drain bez duplicitní operace; error retry stejného Queue/History zdroje; prázdné Queue/History inertní a prázdné files s jedním **Nové hledání** bez dotazu; partial rails; bounded provider wait/join 2 s. | `test_loading_error_empty_and_partial_activation_matrix`: PASS |
| SELECT absence/early/late | 21 případů: sedm top-level destinací × chybějící SELECT, early `0.249`, late `0.250`; skutečný `onClick` a injektované `RemoteRouter` hodiny. Absence/early nemění novou destinaci, late vykoná právě jednu zamýšlenou akci včetně query nebo resolved file playbacku. | `test_fake_clock_native_absence_early_and_late_select_matrix`: PASS |
| Show More a duplicitní identita | Preferovaná `top_rated_movies` versus duplicitní `movie:42` v `popular_movies`; obě opačná pořadí dokončení, následně plain Click i Click → SELECT. Ve všech čtyřech kombinacích následuje veřejný `onAction(9999)` se stabilním More fokusem; neznámá NOP akce nesmí změnit `_user_focus_revision`, fokus, preferovanou řadu ani původní kartu. Kontrola preferované řady, delivered replacement objektu/indexu, hero, slot labelu a viditelného grid/More fokusu po obou dokončeních. | Po opravách `test_show_more_duplicate_identity_survives_both_reverse_completion_orders`: PASS; čtyři kombinace plain/echo × completion order, každá s veřejným unmapped-action NOP vstupem |
| Novější off-grid fokus | Single read přes veřejný `onFocus()` a grouped Watchlist read přes `onClick(2004)`; novější top-nav `2002`, CTA `1005`, Watchlist nav `2004` a CTA `1008`; uvolnění workera a skutečný double `setFocusId(59999)`. | `test_single_read_preserves_newer_off_grid_focus_after_notification` a `test_grouped_read_preserves_newer_off_grid_focus_after_notification`: PASS; čtyři destinace |

### Další smluvní pokrytí ve focused/full sadě

| Kontrakt | Ověřované chování |
| --- | --- |
| Atomicita vstupu | Jedno otevření Queue/History bez autoplay, nezávislý input ruší SELECT echo, první action-only Enter na file-row spustí jedno resolved přehrání a neexistuje deferred-file-activation výjimka. |
| Směrová navigace | Obousměrná top-navigace `2001–2008`, CTA, karty/file rows, More, statusy, PageUp/PageDown, wheel a Back sdílejí mapu aktuální prezentace. |
| Focus ownership | Sentinel nestabilní fokus, zachování novějšího top-nav/CTA, identity-based grid restore, sjednocení model/offset/slot/native focus a potlačené echo bez `_user_focus_revision`. |
| Retry a prázdné stavy | Loading bez dialogu/query/workeru, retry jen nezdařeného zdroje s původními parametry, samostatná Search error a utility sekce, rozdíl actionable empty files a inert empty kolekcí. |
| Settings | Restart právě potřebných pending/invalidated readů aktuální obrazovky pro Queue/History, Home, Movies, Series, My List, Search, files, seasons a episodes; zachování nezávisle úspěšných rails a zahození pozdních starých epoch. |
| Queue a Search kontext | Popisek **Odebrat z fronty** a dequeue vycházejí ze stejného rozhodnutí i po Settings/playback restore; Search utility nemění svou aktivitu kvůli error sekci a Back obnoví původní Search prezentaci. |
| Playback a chyby | Jediný resolved-playback handoff, in-memory presentation restore bez autoplay, `link_failure` se bezpečnou zpětnou vazbou a stabilním file/CTA fokusem, Back po jednotlivých vrstvách. |

## Nezávislý review a historie oprav

Task 8A commit `5c4df47` záměrně zachoval dva Show More RED výsledky místo oslabení testů. Následný celoprodukční review našel tři propojené oblasti:

1. restore preferované Show More řady/karty v obou async pořadích;
2. stale single/grouped grid restore přebírající novější top-nav nebo CTA fokus;
3. residuální potlačené Click → SELECT echo měnící vlastnictví fokusu a invalidující pending Show More restore.

První koordinovaná oprava je v `8812b33`; residuální SELECT ownership oprava je v `8c90725`. Podle `production-review-decision.md` byly opravy **nezávisle znovu reviewovány**, všechny nálezy vyhodnoceny **ADDRESSED**, bez nového Critical/Important breakage a produkční HEAD `8c90725dc8347734e6988069f9f7a5fd89a490bc` byl schválen pro Task 8B. Tato zpráva nepřidává žádný další native verification claim.

Finální whole-branch review doplnil čtvrtý, oddělený ownership nález: `RemoteRouter.route_action()` vrací NOP pro neobsloužené non-SELECT akce, ale veřejný `onAction()` navyšoval `_user_focus_revision`. NOP se stabilním More fokusem tak mohl označit neexistující novější off-grid navigaci a zrušit pending Show More restore. Oprava `5ed56542850e5cf1e439d500283ca03a5c2c265f` nově přičítá ownership jen pro skutečnou aktivaci, scroll, Back, efektivní směrové routování a pointer scroll; skutečný `onFocus()` zůstává nezávislý. SELECT potlačení a `route_action()` korelační rušení se nemění; router test nově obsahuje i neznámou akci `9999` a potvrzuje, že nezávislý SELECT po ní již není potlačen.

## Úplný souhrn příkazů a výstupů z předaných reportů

Časy jsou hodnoty vypsané původními běhy, nikoli nově změřené v Task 8B. „Diff clean“ znamená exit `0` bez výstupu.

### Task 8A — zachovaný RED důkaz

| Příkaz | Původní výsledkový souhrn |
| --- | --- |
| `python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q` před přidáním matice | `Ran 402 tests in 10.790s` — `OK` |
| `python -B -m unittest tests.test_netflix_webshare.DeterministicRemoteMatrixTests -v` | `Ran 4 tests in 1.249s` — `FAILED (failures=2)`; ostatní tři metody PASS |
| `python -B -m unittest tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_seeded_full_navigation_and_terminal_action_matrix tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_loading_error_empty_and_partial_activation_matrix tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_fake_clock_native_absence_early_and_late_select_matrix -q` | `Ran 3 tests in 1.530s` — `OK` |
| `python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q` po přidání matice | `Ran 406 tests in 13.079s` — `FAILED (failures=2)` |
| `python -B -m unittest discover -s tests -q` | `Ran 1242 tests in 99.151s` — `FAILED (failures=2, skipped=3)` |
| `git diff --check` | diff clean |

Show More RED rozlišil non-preferred-first (`popular_movies` místo `top_rated_movies`) a preferred-first (`movie:100` místo původního `movie:42`). Žádný z těchto RED výsledků není prezentován jako finální stav.

### Produkční opravy — RED → GREEN

| Příkaz | Původní výsledkový souhrn |
| --- | --- |
| `python -B -m unittest tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_show_more_duplicate_identity_survives_both_reverse_completion_orders -v` na fix base | `Ran 1 test in 0.028s` — `FAILED (failures=2)`; obě completion orders |
| `python -B -m unittest tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_single_read_preserves_newer_off_grid_focus_after_notification tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_grouped_read_preserves_newer_off_grid_focus_after_notification -v` před opravou | `Ran 2 tests in 0.087s` — `FAILED (failures=4)`; fokus `5600` místo `2002/1005/2004/1008` |
| `python -B -m unittest tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_show_more_duplicate_identity_survives_both_reverse_completion_orders tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_single_read_preserves_newer_off_grid_focus_after_notification tests.test_netflix_webshare.DeterministicRemoteMatrixTests.test_grouped_read_preserves_newer_off_grid_focus_after_notification -v` po první opravě | `Ran 3 tests in 0.090s` — `OK` |
| `python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q` | `Ran 408 tests in 12.304s` — `OK` |
| `python -B -m unittest discover -s tests -q` | `Ran 1244 tests in 99.129s` — `OK (skipped=3)` |
| rozšířený Show More test se SELECT echem proti `8812b33` | `Ran 1 test in 0.062s` — `FAILED (failures=2)`; plain-Click subcases PASS |
| stejné tři focused metody jako výše po residuální opravě | `Ran 3 tests in 0.155s` — `OK`; všechny čtyři plain/echo Show More orders a čtyři off-grid destinace |
| `python -B -m unittest tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q` po residuální opravě | `Ran 408 tests in 13.502s` — `OK` |
| `python -B -m unittest discover -s tests -q` po residuální opravě | `Ran 1244 tests in 106.461s` — `OK (skipped=3)` |
| `git diff --check` po první i residuální opravě | diff clean |

Výstupy kompletních sad obsahovaly existující úmyslné failure-path diagnostiky a tracebacky před závěrečným `OK`; podle dodaných reportů nešlo o test failures/errors a skip count zůstal očekávané `3`.

## Task 8B — dokumentace a release příkazy

Tato část rozlišuje nové běhy dokumentační vlny od historické produkční evidence výše.

| Příkaz | Výsledek Task 8B |
| --- | --- |
| `python -B -m unittest tests.test_documentation tests.test_metadata tests.test_release_verification -q` | `Ran 45 tests in 12.006s` — `OK` |
| `python -B -m unittest discover -s tests -q` | `Ran 1245 tests in 124.584s` — `OK (skipped=3)` |
| `git diff --check` | diff clean |

Počet `1245` je o jeden vyšší než finálních `1244` produkční evidence, protože Task 8B přidal jeden dokumentační kontrakt `test_remote_router_release_and_verification_keep_native_limits_explicit`. Nebyl přeskočen ani oslaben žádný produkční test; očekávané tři skipy zůstaly. Kompletní běh opět vypsal existující úmyslné failure-path diagnostiky před závěrečným `OK`.

Lokální `plugin.video.yawspreloaded-2.3.3.zip` se vytvoří až po commitu reviewed runtime/docs zdrojů přes `scripts.verify_release.verify_release`. Samostatná kontrola CRC, unikátních members, verze, HEAD bajtů, vyloučeného obsahu, runtime git-clean stavu, velikosti a SHA-256 se zapisuje do Task 8B reportu. ZIP se necommituje a nevzniká tag, push ani GitHub release.

## Finální NOP oprava a náhradní archiv

Finální produkční/test commit je `5ed56542850e5cf1e439d500283ca03a5c2c265f` (`fix(nocturne): ignore unhandled action focus ownership`). Dokumentace je commitnuta odděleně; přesný finální source HEAD a oba commity jsou v `.superpowers/sdd/nocturne-remote-router/final-nop-fix-report.md`.

| Příkaz nebo kontrola | Finální výsledek |
| --- | --- |
| Show More metoda s veřejným `onAction(9999)` proti původní produkční implementaci z `11788aa` | RED: `Ran 1 test`, `FAILED (failures=4)`; všechny čtyři plain/echo × completion-order kombinace zvýšily revision z `1` na `2` |
| stejná Show More metoda po opravě | GREEN: všechny čtyři kombinace zachovaly revision, More fokus, preferovanou řadu a původní identitu v obou dokončeních |
| Show More + obě off-grid focused metody | `Ran 3 tests` — `OK` |
| `tests.test_nocturne_remote_router tests.test_netflix_webshare tests.test_netflix_window -q` | `Ran 408 tests` — `OK` |
| `python -B -m unittest tests.test_documentation tests.test_metadata tests.test_release_verification -q` po dokumentační změně | `Ran 45 tests` — `OK` |
| `python -B -m unittest discover -s tests -q` po dokumentační změně | `Ran 1245 tests` — `OK (skipped=3)`; existující úmyslné failure-path diagnostiky nejsou failures/errors |
| `git diff --check` | diff clean |

Náhradní `plugin.video.yawspreloaded-2.3.3.zip` vznikl přes `scripts.verify_release.verify_release` z commitnutého finálního runtime zdroje. Verze je nadále `2.3.3`, archiv má `60` unikátních runtime members a velikost `300212` bajtů. CRC kontrola prošla a nezávislé porovnání potvrdilo každý bajt všech `60` souborů proti finálnímu HEAD, verzi v archived `addon.xml`, jediný addons root a žádné extra, testovací, dokumentační ani privátní soubory.

- **Nový SHA-256:** `a555923c1f00027a03c0400003bd7745159e0c5e156964c811d37c1fcc1e6b64`
- **Předchozí build `11788aa`:** SHA-256 `2bd851269d3e305b3de1cb0fd2c5a363937989eb642e03713bd3cb77b5213110`, velikost `300198` bajtů; je nahrazen a nesmí být prezentován jako finální archiv.
- Archiv zůstává lokálním necommitovaným artefaktem; nevznikl tag, push ani publikace. Nativní TV checklist zůstává otevřený.

## Živá kontrola 2026-12-07 — Kodi 21.2, reálný profil

Původně instalovaná verze `2.3.0` byla zálohována a normálním Kodi ZIP postupem nahrazena kandidátem `2.3.3`. První živý průchod odhalil dvě chyby, které dosavadní mock nepokrýval:

1. Po asynchronním obnovení se první karta nacházela při offsetu `363` a skrytém CTA. Router při Up vracel přímo `2001`. Regrese `test_first_card_up_reveals_hidden_hero_before_navigation` a `test_second_card_up_reveals_hidden_hero_before_navigation` prokázaly RED. Opravený průchod v Kodi zaznamenal `Right`: `(0,0) → (0,1)`, první `Up`: offset `363 → 0` a fokus `1005`, druhý `Up`: fokus `2001`.
2. XML nativní `<onleft>/<onright>` provedlo změnu fokusu před `onAction()`, takže router přidal druhý krok. Měřená sekvence `2001 → 2002 → 2003 → 2004 → 2001 → 2002 → 2003 → 2004` po čtyřech Right skončila na `2004` místo `2005`. Kontrakt `test_navigation_and_cta_have_single_direction_owner_in_window_xml` prokázal RED. Po předání všech směrových vazeb navigace `2001–2008` a CTA `1005–1011` routeru živá sekvence čtyř Right prošla přesně `2001 → 2002 → 2003 → 2004 → 2005`. Rozšířená stejná XML regrese odstranila konkurenční směrové vazby i u More `5301–5306`; nezávislý čistý obrazovkový pokus bez trace však není zahrnut mezi jednoznačně doložené More → CTA výsledky.

Další skutečně provedené kontroly bez destruktivních mutací:

| Živá cesta | Naměřený výsledek |
| --- | --- |
| Hledat | jeden Enter otevřel Search; zrušení dialogu klávesou Escape neodeslalo nový dotaz |
| Show More | `5605 → 5301`; jeden Enter otevřel rozšířený seznam bez autoplay a po dokončení obnovil konkrétní vybranou identitu a offset |
| Uložené hledání | jedno otevření vrátíství Webshare; Click → SELECT echo po přechodu na `files` nespustilo druhé hledání |
| File Enter | jeden `onClick(5800)` a jedno korelované SELECT; skutečný `CVideoPlayer` start; `OnPlayBackStopped` obnovilo původní Search/files se stejným prvním file-row |
| CTA směry | `1005 → 1006 → 1007`, potom vlevo `1006 → 1005`, Down zpět na `5800`; žádný dvojitý krok |
| Stránkování | PageDown přešel na index `4`, offset `630`; PageUp přešel na viditelný index `3`, offset `0` |

Úplná sada proti runtime změnám měla v průběhu jeden nestabilní koordinační výsledek `0 != 1`; izolovaný test i následný opakovaný úplný běh prošly. To se nepoužívá jako důkaz příčiny flakiness a test nebyl odstraněn ani oslaben. Úplný běh s doplněným file-boundary scénářem: `Ran 1249 tests`, `OK (skipped=3)`. Následné rozšíření XML kontraktu o More bylo ověřeno focused sadou `Ran 412 tests`, `OK`; jeho úplný běh před vydáním je zapsán v závěrečném výstupu práce.

Diagnostika `NOCTURNE_TRACE` byla pouze dočasná v nainstalovaném profilu, obsahovala ID, indexy a offsety, nikoli účty, tokeny nebo dotazy. Před finalizací byla nahrazena neinstrumentovaným runtime souborem shodným se zdrojem a původní `advancedsettings.xml` bylo bajtově obnoveno ze zálohy. Neproběhly mutace Watchlistu, odebrání z fronty/historie ani mazání uživatelských dat. Běžné přehrání však může podle Kodi/provider logiky zapsat standardní playback historii.

Zbývá neověřené: fyzický dálkový ovladač/TV, natural-end playback, obě druhé XML varianty v běhu, obousměrné wraparound hraniční cesty, Click/SELECT časování fyzického zařízení, destruktivní operace a většina retry/Settings detailů. Původní archiv se SHA-256 `a555923c…e6b64` už po těchto opravách neodpovídá finálnímu zdroji a je nahrazen nově vydaným archivem uvedeným v uzávěrce práce.

## Předchozí softwarová GUI uzávěrka 2026-12-07 — historické Tasks 1–5 před comprehensive plánem

Tato závěrka nahrazovala dřívější otevřený stav softwarové GUI akceptace před novým comprehensive plánem; historické checklisty a výsledky výše zůstávají zachované jako průběh oprav. Nové reviewed Tasks 1–7 mají jiné a od sebe oddělené scénáře, proto aktuální výsledky určuje tabulka na začátku a comprehensive index, nikoli tento starší souhrn. Produkční zdroj nativních běhů je `4d57d4adc2ae95b9ee58d7f2caadb680315f4b78` a nebyl během Task 5 změněn. Vstupy šly pouze viditelnou softwarovou myší/klávesnicí do reálného Kodi 21.2 Microsoft Store. Nešlo o fyzický dálkový ovladač, univerzální měření Kodi ani test chráněného skin/font nastavení.

| Oblast | Aktuální výsledek a přesná mez |
| --- | --- |
| Navigace, Search, utility, Page/wheel, Show More, layout | **PASS v evidenci Tasks 1–3.** Prošly všechny horní destinace, CTA/More fokus, Search a utility bez zbytečného dotazu, retry se dvěma stejnými čteními, dlouhé názvy, velikost vpravo, šest sloupců a partial row. Scrollbar prokázal návrat fokusu, nikoli plný poziční scroll. Stabilní prázdná Home řada nebyla dostupná; pouze skutečná cold/loading inertní řada. |
| Detail → sezóna → epizoda → soubory a Back | **PASS.** Zachovaly se přesné původní objekty, control/index/offset/history a následný vstup. Jeden Down po Stop bez nativní události zůstal INCONCLUSIVE, nebyl opakován ani označen jako produkční defect. |
| Persistent original-owner playback | **PASS pro akceptované LOCAL_MEDIA_FIXTURE případy.** Ordinální řádky 5800/5801 a current-slot 5802 po skutečném video startu/Stop obnovily stejný původní modal, řádek i vstup. Natural Ended byl přijat z AVStarted/fullscreen/progress/Ended a následného vstupu; jeho vlastní fullscreen PNG zůstává NOT VERIFIABLE. Resolver/starter/read fault a inert no-start byly odděleně označené SIMULATED/INERT případy, nikoli selhání ani spolehlivost poskytovatele. |
| Settings a async focus | **PASS pro povinnou matici.** 10 pending + 10 settled případů; Queue `12→13`, History `14→15`, žádné zbytečné settled čtení. Devět pre-PRESENT top-nav cílů bylo dosaženo, osm má úplný retention důkaz; Home přišel po PRESENT a Movies je neúplný. Požadavek top-nav-nebo-CTA je splněn; samostatné CTA pokusy zůstávají INCONCLUSIVE a nejsou rozšiřovány na PASS. |
| Poskytovatel a fyzické prostředí | **NEPROKÁZÁNO / VYLOUČENO.** Běžný vzdálený provider stream playback a uptime nejsou prokázány lokálním fixture. Fyzický dálkový ovladač/TV a destruktivní akce byly vyloučeny. Žádný účet, Watchlist, watched stav, Queue/History položka, download ani nastavení nebyly záměrně mutovány; běžné přehrání může zapsat standardní historii. |

### Nativní Click/SELECT měření — Task 5

Běh použil fresh Kodi PID `10856`, owner instance `1`, layout `NetflixHome.xml`. `NOCTURNE_T5` obsahoval pouze monotonické časové hodnoty, action/control/focus/screen/epoch, router NOP/ACTIVATE a počty aktivací. `TOKEN` je čas až po dokončení click-handlingu, ne fyzický mouse-down. Uvedené časy UTC jsou čtena z oddělených evidence souborů; počet aktivací je globální čítač téhož ownera a každá operace má vlastní log offset. Nebyly sloučeny opakované pokusy.

| Operace | Naměřený výsledek | Verdikt |
| --- | --- | --- |
| `T01` 17:26:42Z, skutečná myš na 2002 | Click aktivace `0→1`, token screen/epoch `movies/2`; následovala action `100` s NOP a age `0 ms`, která token zrušila. Žádná action `7`. | **PASS click-only.** Nešlo o ztracený SELECT ani produkční FAIL. |
| `T02` 17:27:16Z, nativní Enter na 2002 | `onClick` aktivace `1→2`, token `movies/3`; skutečná následná action `7` měla age `0 ms` v rozlišení nativních hodin a router **NOP**, aktivace zůstala `2`. | **PASS Click → SELECT.** Druhotné echo neprovedlo druhou aktivaci. |
| `T04` 17:28:25Z, keypad Enter na 2003 | Pokus o action-only variantu opět vytvořil `onClick` aktivaci `2→3`, token `shows/4` a skutečný action-7 echo NOP v `16 ms`; aktivace zůstala `3`. | **PASS jako druhé samostatné měření Click → SELECT; INCONCLUSIVE pro action-only.** Neoznačeno jako defect. |
| `T05` 17:28:55Z a pasivní pozorování | Samostatná myš provedla aktivaci `3→4`, token `shows/5`, action `100` NOP zrušila token v `0 ms`, žádná action `7`. | **PASS click-only / missing SELECT bez živého tokenu.** Neprokazuje expiraci živého tokenu. |
| `T06` 17:29:14Z, nový Enter po delší prodlevě | Na vstupu `token=0`, `onClick` zvýšil aktivace `4→5` právě jednou; vlastní následný echo v `0 ms` skončil NOP. | **PASS nový Enter bez použitelného tokenu.** Byl to Click-origin Enter, nikoli action-only SELECT. |

**Nevygenerované varianty:** ve všech naturally dostupných raw-mouse click-only sekvencích action `100` zrušila token okamžitě. Nepodařilo se tedy viditelnou akcí vytvořit chybějící echo s **stále použitelným tokenem až za hranici `0.250`**, ani následný fresh action-only SELECT. Hlavní i keypad Enter na použitelných button controls začaly `onClick`. Tyto dvě varianty jsou **INCONCLUSIVE**, nikoli PASS ani bug. Nebyl přímo volán privátní `onAction`, vložen umělý delay ani smyšlené echo. Brzký nový Enter během platného tokenu je záměrně ambiguitní a potlačení se nehodnotí jako trvale ztracený vstup. Pozorované nativní hodiny měly v záznamech milisekundové kvantizace; `0.250` sekundy zůstává implementační parametr `elapsed < window`, nikoli měřená univerzální prodleva Kodi nebo chování fyzické dálky.

### Alternativní XML — normální blocker a oddělený FORCED_STRUCTURAL_XML

Normální produkční výběr `NetflixFontsetHome.xml` je na této Microsoft Store instalaci **BLOCKED**: `WindowsApps`/protected Estuary brání požadované spravované Font.xml aktivaci. Nebyl změněn protected skin, Kodi font setting ani profile backup.

Jediná vykonaná alternativa byla oddělená fresh-activation **FORCED_STRUCTURAL_XML** no-op scope přes existující `run(fontset_scope=...)` seam. Běžný four-argument constructor, router a playback-starter kontrakt zůstaly nedotčené; nepoužil se retained classic owner ani mid-activation přepnutí. Fresh Kodi PID `23108`, instance `1` zaznamenala `FORCED_SCOPE`, `NATIVE_CONSTRUCT layout=NetflixFontsetHome.xml`, `BIND_LAYOUT family=nocturne`, přirozené `onInit`, běžnou read-only navigaci Home → Movies a dva Back až `run_exit`.

Výsledek je **PASS pouze pro strukturální XML runtime kompatibilitu**. Bez registrovaných Nocturne aliasů to není důkaz produkční typografie, běžného selektoru ani alternativního font nastavení.

### Závěrečná sada a nezávislý review

Původní průběžné textové hodnoty `Ran 45 tests in 10.947s`, `Ran 1266 tests in 112.876s` a `Ran 1266 tests in 98.406s` byly operator-reported mezivýsledky bez dochovaného úplného stdout/stderr/exit-code transcriptu; nejsou používány jako primární důkaz finální dokumentační provenance. Pro ten historický docs HEAD byly povinné svěží příkazy a jejich nezkrácené kombinované stdout/stderr dochovány v externím `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-live\task5-fix1-primary-evidence\`: `focused-tests.txt`, `full-tests.txt`, `git-diff-check.txt`, `tasklist.txt` a `metadata.json`. Metadata obsahují přesné příkazy, HEAD, start/end časy, exit codes, kontroly návratového kódu runneru a SHA-256 artefaktů. **Historický scoped review Task 5 byl následně dokončen a nový comprehensive Task 5 má vlastní completed review; whole-branch review aktuálního phase-1 kandidáta teprve následuje a není zde prohlašován za provedený.**

## Historický otevřený softwarový checklist před Tasks 1–5

Následující body byly **OPEN před dodatečnou akceptací**. Jejich aktuální výsledek je uveden v závěrce výše; zaškrtávací pole zůstávají jako historický bod od větvení, nikoli aktuální přehled nehotových softwarových úkolů. Pro fyzický TV/remote checklist nadále platí, že jej může ověřit pouze uživatel s cílovým zařízením.

- [ ] **Queue/History single-open:** jedno OK otevře právě požadovanou obrazovku bez SELECT echo aktivace prvního souboru a bez autoplay.
- [ ] **První file Enter:** po Movie → files a také Queue/History → files první nový Enter na zvoleném file-row spustí právě jedno resolved přehrání, bez opakovaného hledání.
- [ ] **Click/SELECT varianty:** rychlé i pomalé Click-only, Click → SELECT, chybějící echo a nový Enter před/po uplynutí korelačního okna nespolknou trvale OK ani neprovedou dvě akce; skutečný timing zaznamenat, nepředpokládat 250 ms jako měřenou hodnotu.
- [ ] **Sentinel/error recovery:** po dokončení/drainu, sentinelu a `link_failure` zůstane viditelný původní file/CTA nebo novější uživatelský cíl; chybová zpráva je bezpečná a další pokus funguje.
- [ ] **Search retry:** loading nespustí dialog ani další query, error retry načte stejný Search zdroj jednou a utility karty Fronta/Historie/Nastavení zůstanou nezávisle aktivní.
- [ ] **Settings — Queue/History:** otevření Nastavení během načítání a po návratu obnoví všechna potřebná čtení bez trvalého loadingu, duplicitní operace nebo opačného queue CTA.
- [ ] **Settings — všechny ostatní obrazovky:** Home, Movies, Series, My List, Search, files, seasons a episodes obnoví právě pending/invalidated reads; nezávisle úspěšné řady se zbytečně nenačítají a staré odpovědi novou prezentaci nepřepíší.
- [ ] **Queue label/action:** v Queue, po Settings i po playback restore odpovídá **Odebrat z fronty** skutečné dequeue operaci; pouhý fokus nic nemutuje.
- [ ] **Reverse completion:** Films/Series/My List/Search s opačným dokončením rails ponechají novější top-nav/CTA fokus, viditelný selection a shodný hero; žádný stale completion fokus neukradne.
- [ ] **Show More identity:** **zobrazit vše ›** vybere původní popular/top-rated/watchlist řadu a původní kartu v obou možných async pořadích, včetně plain Click i Click → SELECT; neznámá NOP akce bez pohybu fokusu nesmí zrušit pending restore a nezávislé SELECT-correlation rušení musí fungovat i na reálném Kodi.
- [ ] **Page/scroll-select:** PageUp/PageDown a wheel ukončí starou SELECT korelaci; následný Enter otevře aktuální sezónu/kartu jednou a viditelný posuvník nevrátí neplatný fokus.
- [ ] **playback restore:** Stop i natural Ended po skutečném startu obnoví původní obrazovku, detail/kartu/file-row, slot, grid offset i CTA bez autoplay; chyba/silent start neprovedou nežádoucí restore.
- [ ] **Back:** detail → sezóna → epizoda → files, Search → utility i další top-level cesty obnoví správné vrstvy a původní výběr bez cyklu Search ↔ utility nebo nového zbytečného query.
- [ ] **Celá navigace:** ověřit obousměrně top-nav, první prázdnou řadu, hero, všechna viditelná CTA, More a statusy; po každé veřejné operaci zůstane fokus viditelný a akce dosažitelná.
- [ ] **File prezentace a rendering:** šest sloupců, file-row velikost vpravo, nativní scroll extrémně dlouhého názvu, partial final row, full expose a bounded slots odpovídají zobrazené identitě na reálném skinu/TV.

## Release rozhodnutí

Softwarová GUI akceptace má výsledky uvedené v závěrce, ale tato zpráva stále nepovoluje tvrdit „nativně ověřeno na TV“, běžný vzdálený provider playback ani úspěch všech timing variant. Fyzická TV/remote akceptace a destruktivní operace nejsou součástí provedeného rozsahu. Tagování, push, publikace a main-profile nasazení jsou oddělená pozdější rozhodnutí; scoped reviews Tasks 1–7 jsou dokončené s výsledky v aktuální tabulce, whole-branch review phase-1 kandidáta teprve následuje.

## Historická obnova runtime, předchozí finální ZIP a instalace před comprehensive plánem

Následující ověřené archivy a instalace patří předchozím commitům. Nedokazují bajtovou shodu reviewed pointer kandidáta Tasks 3/8 a v phase 1 se neopakují.

Po obou native bězích byl Kodi běžně uzavřen a celý nainstalovaný addon byl obnoven z `task1-installed-runtime-before-instrumentation.zip`, nikoli pouze z posledního diffu. Původní archiv: 101 members / 98 files, SHA-256 `46da661230387b0f669e886d15623d65f008dfb5ce125ace28b7fc1d413b76f1`. Všech 98 souborů se po obnově bajtově shodovalo se snapshotem a všech 42 Python souborů prošlo `compile()`. Manifest: `task5-pristine-restore-manifest.json`, SHA-256 `6528f38e5014da56750367bd1407b5513cd2d1d6fcf0a60bf4782b8945b88dd1`. Původní `advancedsettings.xml` má stále SHA-256 `1ee0fb225d625a37da28dc903817f16310ac43ca5bfc1961b28c6b013574bd45`. Z `kodi.log` a `kodi.old.log` bylo odstraněno pouze 232 + 378 řádků se schématy `NOCTURNE_`; ostatní logy, uživatelská data i evidence zůstaly zachované.

Z dokumentačního closeout commitu `383183510475f9f762d49ae79297dc5f9ce366b0` vznikl přes `scripts.verify_release.verify_release` fresh archiv `plugin.video.yawspreloaded-2.3.3.zip`. Následný closeout commit doplňuje pouze tyto výsledky/plan a nemění 60 runtime bajtů. Finální vlastnosti archivu:

- verze `2.3.3`, `plugin.video.yawspreloaded/` jako jediný addon root, **60 runtime members**;
- **300852 bajtů**, SHA-256 **`836a8fc03faad94541e19efc5878056de9b47e1c5d4343549472aa8924982121`**;
- CRC, unikátní safe regular-file members, vyloučení testů/docs/.superpowers/pyc/credentials a všech 60 bajtových shod proti HEAD: **PASS**;
- první CRLF kandidát byl při nezávislé kontrole zamítnut a přesunut do externí zálohy. Runtime text byl pro build normalizován na přesné HEAD blob bajty bez produkčního diffu; finální archiv použitý níže již prošel úplnou kontrolou;
- předchozí neznámý lokální ZIP (301311 bajtů, SHA-256 `6faa29a89c62f7197104fffa2db80f60c8d76a8a30c664e15237cf31a9233472`) nebyl smazán, ale přesunut do schválené externí zálohy.

**Mezivýsledek před finálním HEAD:** ověřený ZIP z `3831835` byl zkopírován s identickým SHA-256 do `C:\Users\jkrat\plugin.video.yawspreloaded-2.3.3.zip` a nainstalován běžným viditelným **Doplňky → Instalovat ze souboru zip** postupem; Kodi ve fresh PID `20148` oznámil aktualizaci doplňku. Nezávislé porovnání po této pre-final instalaci našlo **60/60 přesně shodných runtime souborů** proti tehdejšímu ZIP i HEAD, `normalized_text_line_endings_only=[]`, žádný diagnostic/fault/fixture marker a jen vyloučené generované `__pycache__` soubory navíc. Manifesty této mezifáze jsou `task5-archive-3831835.json` (`f3bbaf5b659555b03e9191cbc0ecc69a38024ea39ba81e339ee9dc7ac8a32e4b`) a `task5-installed-3831835.json` (`c161694c705b4d535f820d15ce66d07f9899dde86e270fed23a552de84fbaba6`). Tento pre-final install není zaměňován za následnou finální instalaci.

**Skutečná finální instalace:** po dokumentačním commitu `552e864c251f19ddbec11d5183e53e9ccdf13df9` vznikl ze stejných runtime bajtů znovu ověřený finální archiv a jeho identická kopie byla instalována stejným běžným ZIP postupem ve fresh Kodi PID `15020`. Nezávislé porovnání po instalaci opět potvrdilo **60/60 přesně shodných runtime souborů**, žádnou potřebnou normalizaci a žádný diagnostický obsah. Finální archive/installed evidence je `task5-archive-552e864.json` (`1b04bbdb91c8d3e15427b00611bfa16d697b720287bc3d9bb8c0bd78ad7842d1`) a především `task5-installed-552e864.json` (`38d4dbd3e36d30190bcc1c1e0fbf24bd262334906632778a83095aab057fc6f5`). Kodi byl po instalaci/quiescence běžně uzavřen. Nebyl spuštěn merge, push, tag, PR ani publikace.
