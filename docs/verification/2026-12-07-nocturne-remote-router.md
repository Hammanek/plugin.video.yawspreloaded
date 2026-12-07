# Nocturne Remote Router 2.3.3 — ověření a nativní akceptace

- **Datum:** 2026-12-07
- **Připravovaná verze:** `2.3.3`
- **Schválený produkční základ:** `5ed56542850e5cf1e439d500283ca03a5c2c265f`; finální celkový source HEAD zahrnuje i oddělený dokumentační commit
- **Rozsah:** centrální remote router, WindowXML prezentace, retry/Settings, playback/mutace a deterministická navigační matice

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

## Otevřený nativní TV checklist

Každý bod zůstává **OPEN**, dokud jej uživatel neověří v cílovém Kodi s reálným dálkovým ovládáním a daty. Žádná položka není předvyplněná unit testem.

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

Tato zpráva nepovoluje tvrdit „nativně ověřeno“ ani „perfektní na TV“. Dokončení release závisí na uživatelském projítí checklistu výše a záznamu skutečných Kodi/TV výsledků. Tagování, push, publikace a main-profile nasazení jsou oddělená pozdější rozhodnutí.
