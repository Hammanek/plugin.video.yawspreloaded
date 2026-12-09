# Resolve Remaining Nocturne — aktuální verifikační zpráva

Datum: 2026-12-09. Tato zpráva je autoritativním souhrnem Tasks 1–8, dokončené fáze A a **COMPLETE_BUILD_ONLY** fáze B. Nezávislá artifact/disposition review `ses_da47fe78dffeIzpNL6HtxdBnIW` potvrdila správný archiv, hashes/runtime kontroly, declared-HEAD testy a bounded stop: **`BLOCKED_PYWINAUTO_MODULE_NOT_FOUND`, 0 GUI attempts**. Jeden nový archiv je skutečně sestaven a nezávisle ověřen, ale žádný instalátor se neprovedl. Nejde o nový produktový FAIL ani native acceptance. Starší reporty zůstávají historickými primárními záznamy; jejich FAIL, BLOCKED a INCONCLUSIVE výsledky se nepřepisují ani nepřevádějí na nové důkazy.

## Identita a rozsah

- Plánovací BASE: **`9501221c576bb519ec50f319f88dda8e47b00f63`**.
- Produkční source HEAD použitý všemi čerstvými nativními/offline scénáři: **`6ceddf59573a30f8de6a32eacdf7b4f73b34c9d2`**.
- Reviewed runtime má **60 souborů**. Před dokumentační úpravou byly všechny bajtově shodné s tímto HEAD; `yawsp_app/netflix_window.py` má **147111 bajtů** a SHA-256 **`20ca9545c19d1921cd5615669d930eaccc8aa4327915cd0b19707e216aa85950`**.
- Task 1 změnil pouze `yawsp_app/netflix_window.py` a `tests/test_netflix_window.py`. Fáze A nemění produkční Python ani testovací zdroj; přidává schválený plán/design, README, verifikační dokumentaci a stručnou uživatelskou poznámku v `addon.xml`. Verze zůstává **2.3.3**.
- Poslední zachovaný veřejný Store backup manifest obsahuje **60/60** souborů. Poslední ověřená metadata `advancedsettings.xml` jsou **41 bajtů**, SHA-256 **`1ee0fb225d625a37da28dc903817f16310ac43ca5bfc1961b28c6b013574bd45`**. Fáze A znovu nečte soukromý Store, nastavení ani raw Kodi logy; používá existující veřejné preflight/restoration hodnoty a nemění jejich stav.
- Původní archiv **301013 B / 60 members**, SHA-256 **`e517e844f195d6a7a2e6f46209ea33950910a5e866014ccd7c05f6108b9020b9`**, package/source HEAD `f11ff78d80fcb6c61c5b8dda292b0a75610fa42c`, je pouze předchozí checkpoint. Neobsahuje aktuální `20ca…` source a není novým kandidátským balíčkem. Je zachován beze změny spolu s jeho historical archive/install evidence.

## Souhrnná matice aktuálních výsledků

| Task | Přesný aktuální verdikt | Rozsah a důkaz | Co z toho neplyne |
| --- | --- | --- | --- |
| 1 — trough ownership | **SOURCE / UNIT PASS** | Reviewed commit `6ceddf…`; source `20ca…`; required window/Webshare **479/479 OK**, full discovery **1329 tests OK, skipped=3**. RED→GREEN pokryl click-before-action, inverse dedupe, dvě interakce, změnu identity a close. | Úspěch unitů sám není nativní akceptace; tu dodává pouze omezený Task 2. |
| 2 — první trough po dragu | **BOUNDED NATIVE PASS + CLEANUP/LIFECYCLE PASS** | Kodi **21.2**, Windows, native logical 1280×720 / screen **1920×1080**, `SYNTHETIC_FIXTURE`, skutečné pořadí click-before-action. Jeden vlastní scroll **384→747**, consume **1**, replay **0**, normal close a restore **60/60**. | Neprokazuje opačné native pořadí, jiné DPI/rozlišení, fyzickou TV/remote ani jiný host. Fixture není provider/play důkaz. |
| 3 — supporting CTA / empty-inert | **INCONCLUSIVE_SETUP / INCONCLUSIVE_AUTOMATION_SETUP** | CTA: aktuální fokus sentinel **59999**, setup odmítl vstup. Final EMPTY: validní geometrie, ale gate vyžadoval off-screen 5612/5613; **0 Down/0 Up**. | Žádný produktový no-trap FAIL ani PASS. Starý Down v 14-card mřížce byl správný non-target krok, ne nový defect. |
| 4 — loopback Input API | **BLOCKED; NATIVE INPUT ACCEPTANCE NOT RUN** | Bezpečně process-owned `127.0.0.1` listener nebyl prokázán pro danou konfiguraci. Kodi starts/RPC calls/UI activations/native methods = **0**. Offline suites **40/40**, po opravách **44/44**. | Neprokazuje globální nepřítomnost funkce ani nový cancellation PASS. Historický RIGHT je pouze projekce bez živého tokenu. |
| 5 — nový fontscope běh | **INCONCLUSIVE_NATIVE_OPERATOR_GUI_FAILURE_RESTORATION_COMPLETE** | Jeden owned Popen/handoff; operator error class/result/exit = **UNRECORDED**, F12/navigation/callbacks/captures = **0**. Fyzická restore kontrola je COMPLETE, normální WM_CLOSE bez forced kill. | Všech 6 obrazovek a typografie jsou **UNVERIFIED_NO_NATIVE_CAPTURES**. Neprokazuje produktovou/font chybu ani addon resource quiescence. |
| 6 — alternativní Kodi/skin | **BLOCKED_ENVIRONMENT_INPUT_UNAVAILABLE před stage 0** | Offline launcher/gates **161/161 OK**, 59 Python zdrojů compile. Kodi **21.3 / Estuary 4.0.0** i Kodi **21.2 / Confluence 5.0.9** neměly dostupné požadované oficiální vstupy na kontrolovaných cestách. | Není to univerzální verdikt Windows/Nocturne/skin incompatibility. Neproběhl WindowXML, ServiceCallback ani vstupní smoke. |
| 7 — syntetické mutation workflows | **OFFLINE PASS; 12× NATIVE BLOCKED_ENVIRONMENT_INPUT_UNAVAILABLE / NOT_RUN** | **12** generated workflows, **93** finálních kontrol, **48** strict negatives fail-closed; strict owner/generation/retry/fault/oracle pravidla. | Žádná reálná účetní mutace ani native/provider akceptace. Fixture byte/state změny jsou jen public temporary files. |
| 8 — nový reálný provider discriminator | **BLOCKED_NO_NEW_PLAYABLE_ROW; 0 play attempts** | Jediná veřejně identifikovaná row je již probed section 0 / index 1 / control 5801 / offset 0. Bez nového dotazu nebo čtení soukromého poolu není jiná dostupná neprobed row. | Started/AVStarted/video/positive time/frames/Stop/Ended = **NOT_RUN**. Původní demux blocker není novým úspěšným playbackem. |

## Podrobnosti a hranice důkazů

### Task 1 — scoped receipt místo stale cache

`onClick(5703)` v reálném click-first scénáři vytvoří receipt s aktuální identitou dokumentu/read/fokusu a neprovede starý cached scroll. Následný action 100 jednou přečte aktuální pointer a spotřebuje právě jeden receipt. Inverse action-before-click je offline testováno tak, aby linked click pouze potvrdil již provedenou akci. Dvě nezávislé interakce se nereplayují; nové čtení/dokument/fokus, nesouvisející vstup, invalid pointer, keyboard cesta a `close()`/`close_resources()` receipt a inverse linky ruší. Nebyl přidán timer, wall-clock window, deferred worker, OS-coordinate injection ani nový provider/API kontrakt.

### Task 2 — skutečně naměřený bounded PASS

Po fyzickém dragu s pěti efektivními offsety **169→221→249→276→331→384** přišel `CLICK(5703)` před raw action 100. Mezi click a action nebyl žádný scroll. Akce dodala **raw Y 990**, logical Y **660** při window/screen heights 720/1080; aktuální max offset byl **747**. Jediný owned latest receipt byl consumed, replay 0, a výsledek byl **384→747**. Konečný focus/public slot byl validní a souladný s aktuální kartou; nebyla aktivace média, play, query, provider ani account operace. Close a observer ověřily dokončené public worker lifecycles, cleared receipts/links, normální ukončení Kodi a obnovu 60/60.

Starší native FAIL používající stale cache zůstává v původní comprehensive zprávě jako platná historie. První fresh Task 2 FAIL kvůli kontaminovanému harnessu/workerům je rovněž historie, nikoli současný výchozí verdikt. Doplňková validace posledního běhu ponechala vlastní doprovodný FAIL label: její final ACK projekce vynechala input serial a pointer revision, přestože existují v RAW eventu, a požadovala starý ACK current i po řádné focus reconciliation/PRESENT. **To je omezení externího oracle, nikoli prokázaná produkční chyba; nemění source-pointer a cleanup PASS vymezený briefem.**

### Task 3 — nevyřízené setup podmínky

Supporting CTA nepřekonal precondition s current native sentinel **59999** a neposlal case vstupy. Final EMPTY sestavila validní fixture 6 karet → inert → 8 karet a správný focus, ale aktuální renderer zaznamenal pouze viditelné sloty. Gate omylem vyžadoval i off-screen 5612/5613, takže acceptance sonda skončila před prvním Down. Renderer úmyslně zapisuje jen viditelné sloty; nejde o důkaz jeho chyby.

Starší 14-card layout po jednom Down přešel **2/0→2/6**, což je korektní pohyb uvnitř stejné řady a nesplňoval cíl přeskočit inert. Nebyl reinterpretován jako no-trap FAIL. Offline pure-router/layout proof zůstává pouze offline; native CTA a obousměrné empty-inert přechody nejsou akceptovány.

### Task 4 — transport gate zůstal zavřený

Pro přesnou kontrolovanou konfiguraci nebyl prokázán výhradně loopback-owned Kodi HTTP listener. Z bezpečnostních důvodů následovalo **0** deploy/launch/RPC/activation; `Input.Select`, `Input.ExecuteAction`, echo, expiry a fresh Enter jsou native BLOCKED/NOT_RUN. Dočasné credentials byly **0**. Historický RIGHT záznam má `route=NOP`, `token_present=0`, `remaining_token=0`, takže je retained cancellation INCONCLUSIVE projekcí, ne novým cancellation důkazem. Analýza názvů nastavení ani lokální absence vstupu nedokládá globální absenci oficiální funkce.

### Task 5 — rozdíl mezi novým během a historickým vizuálním PASS

Jedna Popen handoff vstoupila do GUI operatora, ale operator nezapsal result/exit a primární class je **UNRECORDED**. Literal `error` není konkrétní root cause. `pywintypes.error:SetForegroundWindow` patří až pozdější Alt+F4 close recovery; nesmí být převeden na původní activation causation. Historická 47-file evidence zůstala bajtově zachována a nový adjudication record pouze opravil její nepřesnou interpretaci.

Nový běh neposkytl F12, navigaci, SCREEN/FOCUS/PRESENT ani screenshot. Prázdný `selected_layout_never_classic=1` je vacuum prázdného seznamu, nikoli důkaz Nocturne layoutu. Home, media grid, media fallback, detail, Search a files jsou INCONCLUSIVE/NOT_OBSERVED a typografie **UNVERIFIED_NO_NATIVE_CAPTURES** — žádný kritický produktový font FAIL není prokázán.

Fyzická obnova vlastního aligned baseline je **1542 files / `045728910a99864419125f8fcf4ae780c8c1af82d17ceb9ef309ce8e0c54a168`**, original portable reference **1482 files / `62a0b5b3bdf28e1a08fbc612d12560b6c447260314c08baa89c875d5109e1998`** a Store60/60 zůstaly zachované. Skutečných **11 font aliases**, managed backup a původní absence bookmarků se obnova dotkla podle plánu. WM_CLOSE měl forced termination 0 a Kodi process count 0, ale `RESOURCES_CLOSED` z callbacku chybí; worker/resource quiescence je neznámá. **Historický Home/media-grid bounded visual PASS z 7. prosince je samostatný starší důkaz, ne PASS tohoto nového běhu.**

### Task 6 — chybějící prostředí, ne nekompatibilita

Poslední kontrolované entrypointy neměly požadovaný Kodi 21.3 runtime/installer, Kodi 21.2 runtime/installer/prepared baseline, Confluence 5.0.9 archive a environment helper. Nebylo provedeno stage/inspect/Popen/F12/input/capture. Příčina odstranění dočasných externích artefaktů je **NOT_VERIFIABLE**; Task 5 formal restore byl dokončen dřív, takže ho nelze bez důkazu označit za příčinu pozdější absence externích artefaktů. Chybějící vstupy na povolených cestách nejsou tvrzením o globální absenci instalace Windows nebo Store.

### Task 7 — pouze public synthetic mutace

Generated matrix pokrývá focus/navigation, browse, enqueue/dequeue, history removal, watched success/fault/retry/empty, Settings, explicit synthetic playback return a held stale-epoch mutation. Owner sequence/generation, ACK, actual fixture deltas, visible membership a pending=0 jsou kontrolovány fail-closed. Dobrovolný druhý fault po vyčerpání jednoho oprávněného retry je správně odmítnut, nikoli označen jako PASS.

Změny existují jen v dočasných public fixture JSON úložištích. Nevznikl reálný účet/Watchlist/history/queue/watched/download/search-history/playback write a fixture neprokazuje real file provider. Native prostředí nebylo dostupné, takže **všech 12 native scénářů je NOT_RUN**.

### Task 8 — žádný nový playback pokus

Task 8 použil pouze veřejnou historical ordinal section 0 / index 1 / control 5801 / offset 0, který už byl dříve vyčerpán. Bez nového query a bez čtení soukromého saved-result poolu nelze legitimně zvolit jiný aktuálně dostupný neprobed row. Běžné přehrání bylo povoleno, ale tento task ho **neprovedl**. Native Search, account/Watchlist/queue/history watched mutation, deletion a download mají direct 0. Offline logika nemůže tvrdit, že obvyklý Kodi player housekeeping by při reálném běhu nenastal.

Původní reálný provider playback skončil blocked/unsupported demuxem bez prokázaného videa; aktuální práce jej neopakovala a neprokazuje playback úspěch. Případný budoucí nový row by vyžadoval novou nezávislou reviewed akci, ne retroaktivní PASS.

## Ověřený lokální archiv a pre-GUI příprava — oddělené identity

Fresh focused a complete unit test stdout/stderr, interpreter, přesné příkazy, return codes, elapsed time, skips a SHA-256 artefaktů se pro lokální kandidátský commit ukládají do `release-evidence/resolve-remaining/` a shrnují v interním Task 9 reportu. Tyto testy jsou offline regression kontroly a nemění žádný native verdikt výše.

**DOC_PREP / PACKAGE_SOURCE_HEAD:** `d7c2d42f3ce7d8e079a6c28752bfcdcd0973f969`. Před buildem na něm kompletní discovery vrátil **1329 tests, OK (skipped=3), exit 0**. Plný prepackage log má SHA-256 `484fe4d3f2800eeeb945bec075142c1b7a842f237a55d56e38f1ee980643a90a`; metadata, wall time a návaznosti HEADů jsou v `release-evidence/resolve-remaining/`.

Původní checkpoint `e517…` / 301013 B / 60 members byl před změnou kořenového souboru bajtově zachován v `C:\Users\jkrat\AppData\Local\Temp\opencode\resolve-remaining\release\previous-v2.3.3-checkpoint\`, včetně manifestu zdroje/cíle a shodného hash. Potom právě jedno volání `scripts.verify_release.verify_release(source_root=current_ROOT, archive_directory=fresh_external_build_directory)` vytvořilo nový kořenový archiv z commitnutého zdroje, nikoli ze starého ZIP. Dvě kontroly `validate_archive`, nezávislé read/decompress porovnání proti `git show PACKAGE_SOURCE_HEAD:<path>`, CRC `None`, bezpečné unikátní members a druhá re-read kontrola potvrdily **60/60 bajtovou shodu**.

**Nový lokální archiv:** `plugin.video.yawspreloaded-2.3.3.zip`, verze **2.3.3**, **301608 B**, **60 members**, SHA-256 **`6ab0127289e2816d15cad6512fe4456a7c35a2e4a23292ed75f127a264b39e90`**. Kořenový soubor i veřejná staging kopie `C:\Users\jkrat\AppData\Local\Temp\opencode\resolve-remaining\release\public-staging\plugin.video.yawspreloaded-2.3.3.zip` mají stejný hash. Neobsahují testy, docs, credentials, fixture, diagnostic, cache, traversal, duplicity, symlinky ani private payload. Jde o lokální build, nikoli publikovaný release/tag. Podrobné machine evidence jsou `final-archive.json`, `final-source-manifest.json`, `final-archive-build.txt` a manifest externí zálohy.

Pre-GUI příprava provedla pouze read-only inspekci a soukromou zálohu runtime bajtů: Store má **60** zazálohovaných runtime souborů a žádné extra cesty, **58/60** se shoduje s novým balíčkem. Očekávaně se liší jen starší `addon.xml` news a `yawsp_app/netflix_window.py`; instalace se neprováděla. Externí záloha v `pre-gui-store-backup` obsahuje jen public runtime 60 a oddělený privátní `advancedsettings.xml`. Ten má nadále **41 B**, původní mtime a SHA-256 `1ee0fb225d625a37da28dc903817f16310ac43ca5bfc1961b28c6b013574bd45`. Bookmarks/watchlist/history se nečetly ani nekopírovaly; raw log obsah není v public evidence.

Oficiální Store `Kodi.exe` je na disku, **21.2 / AMD64**, package 21.2.500.0, očekávaný exe hash. Aktuální počet Kodi procesů je **0**. `pywin32` import prošel, avšak bývalý `kodi-live` interpreter není dostupný a aktuální Python 3.12 vrací `ModuleNotFoundError: No module named 'pywinauto'`. **Bez nového downloadu/prostředí zůstává future GUI prerequisite BLOCKED_PYWINAUTO_MODULE_NOT_FOUND.**

**Konečný verdikt po skutečně dokončené review:** `gui_install_verdict=BLOCKED_PYWINAUTO_MODULE_NOT_FOUND`, `gui_attempts=0`, `gui_handoffs=0`, Kodi Popen/focus/input/dialog = **0**, `installed_runtime_comparison=NOT_RUN`. Schválený GUI backend chybí, takže nebyl spuštěn instalátor ani alternativní instalátor. Python `pywin32` import **není schváleným ekvivalentním Store backendem** a historická ctypes práce není native accepted GUI režim. Nejde o produktovou chybu ani důkaz nepodporovaného Kodi GUI API; blok je v neexistující backend dependence, přestože oficiální binárka 21.2 existuje. `final-install-verification.json` zůstává nezměněným historickým PRE_GUI záznamem; nový konečný stav je v `final-release-disposition.json`. Installed 60/60 comparison ani instalovaný native PASS nevznikl. Physical review je COMPLETE s nulou instalací a žádným pending GUI oprávněním. Další native kandidát by vyžadoval nový vstup a novou review, nikoli automatickou pywin32 náhradu.

Finální dokumentační commit není package/source HEAD; je to **FINAL_DOC_HEAD** pouze pro text a jeho fingerprint eviduje machine `final-release-disposition.json` vytvořený po commitu. Runtime60 mezi DOC_PREP a tímto dokumentačním commitem zůstává beze změny. Původní `final-closeout-full-suite.*` je zachovaný důkaz na dřívějším `3ceb439…`. Nový skutečný full discovery na aktuálním FINAL_DOC_HEAD se ukládá jako `controller-final-full-suite.txt` s vlastním JSON, příkazem, HEAD před/po, exit kódem, časemi, počty a hash; veřejný dokument jej nepředjímá jako již proběhlý.

## Pozorovací soukromí a důvěryhodnost

V aktuálních veřejných reportech nejsou soukromé názvy, dotazy, URL, tokeny, credentials, request/response payloady ani raw native frames. Zachovány jsou pouze operation names/statusy, public fixture IDs, request/control/sequence/revision čísla, numerická geometrie, veřejné checksumy a výsledky operací. Skutečně nezachycená primární chyba je **UNRECORDED**; obecný `error` nebo pozdější close recovery se nikdy nepoužívá jako odvozená původní příčina.

## Podrobné primární záznamy

Následujících osm odkazů vede do **lokální, ignorované evidence; nejde o trvalé veřejné odkazy**. Cíle `.superpowers/sdd` nejsou součástí public commit source ani instalačního ZIP a bez lokálního pracovního prostoru nejsou webově dostupné. Nemigrujeme je ani externí userdata, raw logy či private frames do veřejných dokumentů jen proto, abychom odkazy zveřejnili; veřejné metadata zde stačí a odkazy slouží pouze lokální kontrole. Zachovávají přesné RED/GREEN, native eventy, původní nezdařené pokusy, offline oracle strategie a review kontext:

1. [Task 1 — source receipt review a commit](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-1-report.md)
2. [Task 2 — original FAIL history i corrected bounded native run](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-2-report.md)
3. [Task 3 — CTA a všechny empty setup pokusy](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-3-report.md)
4. [Task 4 — transport gate a offline oracle](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-4-report.md)
5. [Task 5 — stage, GUI a finální adjudikace](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-5-report.md)
6. [Task 6 — offline launcher rounds a chybějící vstupy](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-6-report.md)
7. [Task 7 — generated matrix a 48 negatives](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-7-report.md)
8. [Task 8 — selection blocker a offline production-route proof](../../.superpowers/sdd/2026-12-08-resolve-remaining-nocturne/task-8-report.md)

Starší scénáře a původní checkpoint jsou odděleně v [comprehensive evidence z 7. prosince](2026-12-07-comprehensive-nocturne-evidence.md) a [router verification z 7. prosince](2026-12-07-nocturne-remote-router.md). Fyzická TV/remote akceptace zůstává celá neprovedená a [manuální checklist](2026-12-07-nocturne-manual-tv-checklist.md) **nezaškrtnutý**.
