# Nocturne — dokončení podstránek a stavů

Datum: 2026-11-27. Uživatel rozhodl „jinak dodělej všechno“ po read-only inventuře podstránek a současně požádal odstranění „Pokračovat ve sledování“, protože průběh přehrávání nelze automaticky určit pro každou stránku. Toto schválení se vztahuje na konkrétní požadavky ze sestavené matice P1–P3, nikoli na neomezené nové funkce nebo vydání doplňku.

## Cíl a rozsah akceptace

Dokončit konzistentní podstránky ve stávajícím Nocturne WindowXML: Home, Movies/Shows a ostatní TMDB řady, oba watchlisty, detail souboru, TV detail, sezóny a epizody, hledání a Webshare, frontu/historii, nastavení a prázdné/chybové/načítací stavy. Zachovat Home jako již vizuálně schválený výchozí režim, včetně průsvitného obrysu karet a odstupu od první řady.

Nehledáme nový framework, službu, server, vlákno ani proces. Refaktoring pouze v existujícím WindowXML / controlleru / provider callbackch.

## Sjednocená pravidla

- **Kicker je úplně skrytý.** ID 1012 zůstane jako potenciálně sdílená kontrola kompatibility, ale `visible=false` a prázdný label. Nebude se zobrazovat `POKRAČOVAT VE SLEDOVÁNÍ`, ani určování průběhu přehrávání, ani nový odhad názvu kategorie/kontextu.
- `plugin.video.yawspreloaded`, veřejný název `YAWsP Reloaded`, původní ikonka, Nocturne výchozí režim a explicitní Classic/routy zůstanou zachované.
- Neformátovat titulky po jednotlivých letterních glyphech. Zůstává přirozený nativní label a aktuální fontset scope.
- Tvar hero bloku s posledním posunem **7 grid px** se nemá regresovat: `194×120`, vertikální obrys 2, horizontální 190, spoje pouze se styčnými hranami bez sdílené plochy. Průhlednost je `B8F6F6F7` (přibližně 72 %).
- Žádné reálné účty, produkční Kodi profil, reálné vzdálené služby nebo jejich mutace. Použijí se pouze stávající izolované kopie Kodi 21.2, Windows/Estuary a syntetická loopback prostředí.
- Žádné automatické commity, merge, push, tag, GitHub release, installer nebo produkční release. Verze ID/název doplňku není v této fázi nahlašována jako nová release.

## Návrhy řešení a zvolený přístup

### Varianta A — Cílené úpravy existujících kontrol (zvoleno)

Zachovat aktuální strukturu kontrol a původní routy. Upravit pouze deklarovaná pravidla: viditelnost More tlačítek, mapování názvu akce, počítané X, fokus callbacky prázdných a chybových stavů. Výhodou jsou minimální změny, dobrá testovatelnost a zachování funkcionality starších window factories.

### Varianta B — Samostatné layouty pro každou stránku

Zamítnuto kvůli duplicitám a riziku rozběhání jednotlivých verzí vzhledu, aktualizací fontů a testů.

### Varianta C — Nová nativní background thread/struktura dataset loader

Zamítnuto pro aktuální scope. Stav má být deterministický a synchronní; loading má být aktualizace vidízného placeholderu před synchronním voláním, nikoli nový vlastník dat či generický async worker.

## Úkoly P1 — Akce, pořadí a hierarchie

1. **Skrýt nefunkční „zobrazit vše“** na `search`, `files`, `queue`, `history`, `seasons`, `episodes` a dalších stránkách, které nemají platný cíl. Zobrazit link pouze tehdy, když existuje cesta `530x` -> watchlist nebo source katalog. Neměnit podporované cesty watchlist a public discovery.
2. **Synchronizovat fyzické a klávesové pořadí akcí.** Stejná skupina `1005..1011`, stejné `_visible_actions`. Spočítat X postupně: `x=32`; viditelná kontrola dostane aktuální x a dále `x += declared_width + 6`. Tím se zachová původní první souřadnice tlačítek a rozestupy mezi všemi kombinacemi bez překrytí.
3. **TV CTA:** label `Zobrazit sezóny`, nikoli `Najít na Webshare`, při `card.media == "tvshow"` a aktivním aukčnímu handleru pro sezóny. Ostatní akce se nemají změnit.
4. **Back hierarchy:** při přechodu TV detail -> seasons přidat `controller.push_screen("detail", ())`; episodes -> seasons již vlastní `push_screen` zachová. Zachovat kartu vybraného TV detailu odděleně od prázdných railů vráceného screenu, aby Back `episodes -> seasons -> TV detail -> původní kategorie` zobrazil správný detail bez opakovaného načtení sezón. Teprve návrat na původní kategorii vyčistí `detail_card`.
5. **Pořadí/živý fokus:** pokud operace skryje předchozí aktivní tlačítko `1005..1011`, přesunout fokus na první viditelnou akci v deklarovaném pořadí, jinak na seznam karet, a teprve pokud neexistuje typ karty, na navigaci. Pokud se akce neskryje, neměnit uživatelský fokus.

## Úkoly P2 — Stavy a metadata

1. **Loading placeholder** před lazy load a před retry, bez nového threadu. První volání čtecího callbacku provede náhradu vybrané rail položky stavem `loading` se standardizovaným textem `Načítám…` a vykreslením stavu kontrol před voláním. Po návratu použít původní server response. **Kodiho GUI nemusí během blokovaného synchronního callbacku překreslit okno; unit/harness důkaz pořadí není důkazem mid-request rasterizace.** Přes toto omezení nehlásit umělý screenshot; rendering ověřit znovu po návratu event loopu a případný limit zapsat.
2. **Retry pro files, queue a history** má znovu zavolat pouze příslušný existující `webshare_search` offset nebo `webshare_collection`. Zachovat offset, query, category, sort, data i history/back marker. Původní public error retry má zachovat nové dedup generation.
3. **Prázdné stavy** použijí konkrétní lokalizované texty „Fronta je prázdná“ a „Historie je prázdná“, zatímco chyba si zachová lokalizovaný obecný text (ne `str(exception)`, který může odhalit interní údaje) a nabídne retry. Loading se nesmí tvářit jako prázdno/offline úspěch.
4. **Metadata epizod:** pouze `card.media == "episode"` a `card.season > 0 and card.episode > 0` dostane `SxxEyy`. Pro `card.media == "season"` použít `card.season` jako číslo sezóny a `card.episode` jako **počet epizod**: například `1. sezóna • 5 epizod`. Nikdy z počtu epizod nevyrábět číslo epizody.
5. **Délka:** zobrazit `card.duration` jen pokud je kladná; `card.duration > 0`, zaokrouhlení na celé minuty `round(duration / 60.0)` a zobrazit právě tyto minuty. Pádne/neznámá/nulová délka se nezobrazí. Počty epizod u sezón mají též vlastní pluralizovaný lokalizovaný text; nenahrazovat neznámá data nulou.
6. Druhá data a rail/source labels nezměnit kreativně přepsáním — ponechat původní názvy kategorií, sérií a Webshare dotazů.

## Lokalizace a přístupy k textům

Přidáni potřebných lokalizačních ID do češtiny, angličtiny a slovenštiny místo hardcoded anglických textů. `Zobrazit sezóny`, episode `S{0:02d}E{1:02d}`, formát minut, formát počtu epizod, loading a contextuální empty texty. Existující ID `30460` může zůstat pro jiné původní routy, i když Nocturne titul bude skrytý.

## P3 — Aktuální vizuální akceptace

Rozšířit existující izolovaný `run_task4` harness s reálnými Instances Kodi 21.2 / Estuary, PrintWindow 1920×1080 a podmíněnými kontrolymi podstatem (poslední stopa/event může být stará). Povinná práva evidence:

- Movies, shows, lazy kategorie a první karty.
- Watchlist Movies/Shows, verified positions/order ke všem akcím a ústupu fokusu po watched.
- File detail: Webshare search/results/files/delka, empty a paging.
- TV detail: seasons, episodes metadata, Back ze sezón, original/watched/trailer actions.
- Queue/history/settings: viditelná utility cesta přes Search, prázdný stav, dosažitelný focus, back.
- Loading/retry z veřejného katalogu i kolekce, empty/error, obtížné chybové stavy a restore původního fontu.

Nevydávat izolované snímky za důkaz podpory Kodi 19, jiných skinů, jiných rozlišení, ARM, Linuxu, asistivních nástrojů, reálného přehrávání souboru nebo reálných accountů. Native otázka RTL/komplexní shaping se v rámci scope netvrdí dokončená bez zvlášť screenshotu.

## Ověřovací brány

- Všechny nové věci nejdřív regresní unit test, který skutečně projde RED → GREEN.
- Po každém etapu celá sad `python -m unittest discover -v`, pouze aktuální počet doloženého testu.
- Každá etapa P3 má vlastní citlivé PNG a machine-readable podmíněné kontroly.
- Release/diff kontrola bez ohlášení nového release či automatic tvorby archivu.
- Před úplným uzavřením read-only review změn a native screenshotů, ne pouze vlastní zhodnocení autora.
