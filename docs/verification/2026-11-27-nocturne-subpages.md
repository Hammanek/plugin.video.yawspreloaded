# Nocturne — podstránky, stavy a ověření

Datum kontroly: **2026-11-27**. Tento dokument popisuje pracovní, necommitnutý strom odchozí z `c483b88df1ecce39cf3df191b288de48a1302858`. Neoznačuje připravené změny za vydaný doplněk.

## Rozsah a bezpečnost ověření

Vlastní okno zůstává v jednom `WindowXML` kontroleru a používá existující synchronní providery. Nebyla přidána nová služba, vlákno ani provider API. Nocturne zůstává výchozí; explicitní Classic, bookmark-routy, ID `plugin.video.yawspreloaded`, název **YAWsP Reloaded** a původní ikona zůstávají beze změny. Záhlaví okna je **YAWSP**.

Nativní matice používá izolované **Kodi 21.2 / Estuary / Windows x64 / 1920×1080**, testovací instrumentaci pouze v kopii a syntetický loopback pro TMDB, Webshare a artwork. Nepoužívá hlavní Kodi profil, reálný účet, produkční službu ani reálnou cloudovou mutaci. Syntetické názvy a operace v artefaktech tedy nejsou důkaz reálného účtu, provedeného přehrání nebo produkčního stažení.

## Uživatelem viditelné změny

- Kicker `1012` je prázdný a skrytý. Neodvozuje se neprokázaný průběh sledování.
- „Zobrazit vše“ existuje jen pro platný public katalog nebo watchlist; na utility, souborových a TV podstránkách jej update skryje.
- Cesty **Hledat → Fronta/Historie/Nastavení** otevírají vlastní kolekce nebo systémový dialog. Utility karta nemá neplatné primární CTA.
- Fyzické i klávesové pořadí `1005..1011` se odvozuje od `_visible_actions`. Šířky i pozice jsou pro Kodi celá čísla; TV primární tlačítko má 186 px, trailer 64 px a kontextové odebrání historie 150 px. Skryté tlačítko se nesmí stát cílem fokusu; po watched se vybere první viditelné CTA nebo dosažitelná karta.
- Primární TV akce je **Zobrazit sezóny**, akce sezóny **Zobrazit epizody**. Detail → sezóny → epizody → Back → Back → Back obnoví příslušnou úroveň bez opakovaného načtení sezón a obnoví klikací mapu původních řad. Epizody uvádí skutečné `SxxEyy` a kladný runtime v minutách; sezóna uvádí počet epizod, nikoli `E` z tohoto počtu.
- Loading je stav `loading → content/error` při synchronním provider callbacku. Files retry zachovává query, filtry, sort a offset; nová query resetuje offset. Back mezi results obrazovkami obnoví matching souborové řady i search offset a oba cursory. Queue a history mají vlastní retry a kontextový prázdný text. Chyba ukazuje lokalizované **Chyba při načítání**, nikoli text výjimky. Empty-watchlist error retry provede jedno načtení a po vyprázdnění skryté Home řady obnoví fokus na viditelné veřejné řadě.
- Jeden `_select_in_progress` blok chrání celý `onClick` v `finally`. Příznak `_native_select_control` rozlišuje skutečně provedenou aktivaci od Action-only Selectu; následné `Action(Select)` nad stejným ID operaci nezdvojí, bez TTL blokace. Poslední aktivní rail uchovává i kontext, když Kodi před `onAction(Up)` přesune fokus na CTA.

## Offline důkazy

Nejnovější dokončená plná sada: **828 testů, OK (3 přeskočené), 128,955 s, exit 0** (`python -m unittest discover`). Cílená sada kontroleru, Webshare a lokalizačních zdrojů po rozšíření native regresí: **150/150 OK**. Oddělená kontrola lokalizací, XML, nativního labelu a scoped layoutu: **25 testů OK**. Dřívější baseline bylo 757 testů; starší počty se nepovažují za aktuální výsledek.

Nové regresní testy kryjí rovněž tyto konkrétní dříve nalezené problémy:

| Nález | Ověřená oprava |
|---|---|
| Stale „zobrazit vše“ po zúžení obrazovky | Všechny odkazy `5301..5306` se skryjí při vykreslení, ne pouze první. |
| Prázdná akce utility `new_query`, `browse_recent`, `browse_largest` | Primární karta použije stávající operaci a okno zůstane otevřené. |
| Detail navíc po chybě sezón | TV detail se zapíše do historie až po úspěšném `open_seasons`. |
| Zděděný offset nové query | Nová query začíná na offsetu 0; retry a běžné stránkování jej zachovávají. |
| Reentrantní navigace/provider operace | Guard pokrývá celý public `onClick`, včetně výjimek a trailer handoffu. |
| Native `TypeError: integer argument expected, got float` | Akce používají integer šířky a integer X/Y; regrese kontroluje domovské, files i history akce. |
| Kodi přesune fokus na kartu během watched | Po skrytí aktivovaného tlačítka se dopňuje první dostupná akce; test simuluje změnu fokusu uvnitř provideru. |
| Duplicitní nebo neklikací rail mapy | Deterministické `_synchronize_rail_slots`; lazy load druhé řady zachovává její fyzický fokus. |
| Back ztrácí původní řady nebo offsety | `_presentation_history` obnoví rail/cursor, detail i query/offset/paging. |
| Rozdíl mezi hero a aktuální kartou po watched | Původní `_rail_positions` a controller/list selection se sjednotí podle skutečně nejbližšího přeživšího indexu. |
| Dvojí aktivace při `onClick → Action(Select)` | Per-control deduplikace zachovává Action-only klávesnici a zároveň odfiltruje druhou aktivaci téhož cíle. |
| Vícenásobný watchlist refresh po error → empty | Dokončení error retry zůstane jediným načtením; explicitní běžné empty kliknutí má svůj původní refresh. |

`python scripts/verify_release.py` v poslední kontrole vypsal `version=2.1.0`, `runtime_files=49`, `sha256=a36c1348afb7245dc82db73fd770989efed96d8a29bc572563bf6dd5276babad` a skončil bez chyby. Verifier používá runtime inventář git HEAD, takže není důkazem balení nových necommitnutých souborů. Kontrolní archiv je pouze dočasný; nevytvořil se nový instalační ZIP ani release.

## Nativní důkazy — poslední akceptované běhy

Společný kořen dočasných artefaktů:
`C:/Users/jkrat/AppData/Local/Temp/opencode/kodi-netflix-task4/runs/`.

| Scénář | Běh | Kontroly | Rozsah a důkaz |
|---|---|---:|---|
| TMDB, TV a watchlist | `nocturne-subpage-main-34` | **58/58 PASS** | Home, Movies/Shows, terminální lazy načtení, movie i TV detail, sezónové CTA a epizody, kompletní Back do klikacích řad, watchlist a shoda hero/list po watched. Výstup Kodi 0, žádná zachycená Python výjimka a obnovení fontu na Default. |
| Webshare a utility | `nocturne-subpage-webshare-12` | **64/64 PASS** | Search utilities, files, file detail/info, paging `0 → 500 → 0` včetně Back mezi stránkami, prázdný výsledek, fronta a historie populated/empty po odebrání, systémové Settings. Výstup Kodi 0 a žádná zachycená Python výjimka. |
| Home | `nocturne-subpages-home-focus-trace` | **26/26 PASS** | Původní cyklus 26 kontrol, aktualizace Home po horizontálním pohybu na Matrix/Interstellar, druhá řada s hero i vybraným Temno, obnovení původního `Font.xml` a Default fontu. |
| Loading/error/retry | `nocturne-subpage-states-06` | **55/55 PASS** | Veřejné lazy načtení a retry s viditelným `Načítám…`, localized error, queue/history a Webshare s dvěma zamýšlenými po sobě jdoucími chybami a úspěšnou aktivací až následného retry. Ověřené počty API pokusů a vytvoření správného detailu. |

Všechny čtyři aktuální nativní scénáře v tabulce výše prošly svými machine-readable kontrolami; reprezentativní PNG byly také přímo otevřeny a posouzeny.

V `main-34` předchází aktivaci watched skutečné `native_focus_requested(1007)` a následné `focus_after(1005)` dokládá přechod na první viditelnou akci. Kontrola čte poslední nativní focus událost, ne starší hero snapshot. `after-watched.png` ukazuje film s dostupným CTA a seriál v samostatné řadě.

Ve `webshare-12` byly přímo otevřeny reprezentativní PNG: file detail a nativní Info dialog, prázdné vyhledání, populated queue a její detail, historie a detail akce, empty po odebrání a systémová nastavení. `history-detail.png` zobrazuje úplný text **Smazat z historie**, bez zkrácení. Empty čeká na terminální `content + Žádné výsledky`; nehodnotí transientní `loading` jako finální prázdný stav.

Scoped font byl v `main-34` i `webshare-12` po zavření nastaven zpět z `Nocturne` na výchozí `Default`. Fontscope obnovuje též předchozí `Arial` v offline životním cyklu. Nativní `Nocturne` layout používá jeden textový label hero s Segoe UI Bold 55, ne bitmapové/glyph sloty. Karta a čtyři proužky fokusu uvnitř ní nebyly úmyslně měněny touto etapou.

## Údaje o starších a diagnostických bězích

`webshare-06` (63/63), `states-03` (46/46) a `nocturne-subpages-home-verified` (26/26) jsou historicky užitečné, ale nahrazují se aktuálními odpovídajícími kontrolami. FAIL běhy `main-19` až `main-21`, `webshare-07`, `home-final`, `home-final-standalone` a `states-final` se nemažou a nepoužívají jako akceptace.

`states-final` skončil před spuštěním Kodi na sdíleném non-fresh portable profilu; jeho sekundární `_stdout` cleanup AttributeError není výjimkou produkčního kontroleru. Dva `home-final` běhy měly chybu volání scénáře (čistá Estuary se neobnovila pro nový alias) a kontrola druhé karty četla poslední `focus_frame_update` bez podmínky na požadovaný nový stav. `run_task4.py` proto čeká na skutečné `selected=1`, `xy=[238,416]`; očekávaná hodnota ani vstup Right se neoslabují.

## Hranice a neprokázané schopnosti

Nejde o důkaz Kodi 19, jiných skinů, jiného rozlišení, ARMu, Linuxu, SMB/NFS, mobilu, RTL/komplexního shapingu ani asistivních technologií. Nebylo provedeno reálné přehrání filmu, skutečné stahování, použití reálných účtů nebo produkční nasazení.

Nebyl proveden commit, merge, push, tag, GitHub release ani trvalý release archiv. Tuto dokumentaci nelze použít jako náhradu samostatně schváleného release procesu včetně README kontroly.
