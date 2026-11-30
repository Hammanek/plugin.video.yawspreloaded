# Nocturne: přímá Webshare cesta, kompaktní CTA a seznam souborů

**Stav:** schváleno uživatelem po nezávislé builder kontrole bez otevřených otázek, 2026-11-29
**Východí bod:** lokální `main`, funkční záplata nativní viditelnosti `a32db39`
**Schválená architektura:** varianta A — specializovaný seznam souborů uvnitř společného Nocturne viewportu

## Záměr a proč

Nocturne má zkrátit cestu od karty k výsledkům Webshare, nezatěžovat stránky Filmy/Seriály osobním watchlistem a ukázat u výsledků souborů čitelné názvy a velikosti. Uživatelův screenshot také ukazuje zbytečně široké primární CTA **Přehrát** vedle **Informace o souboru**.

Fokus karty nadále pouze vybere identitu a zobrazí její hero/metadata. Nepůsobí přehrání, otevření detailu ani Webshare hledání.

## Cíle

1. Klik/Enter na kartu filmu spustí přímo stávající kanonickou Webshare trasu z `Card.action`; mezikrok `screen="detail"` se pro tento případ nepoužije.
2. Klik/Enter na uložený `media="query"` dotaz spustí hledání přímo bez query-detail mezikroku. Nezmění se text dotazu a nevytvoří se autoplay.
3. Stránky Filmy a Seriály obsahují pouze existující katalogové řady Populární a Nejlépe hodnocené. Watchlist zůstává na Domů a v samostatném Můj seznam.
4. Výsledky Webshare na `screen="files"` používají plnoširoké jednořádkové položky. Hlavní text je úplný původní název souboru bez zkrácení modelem; vedlejší text vpravo obsahuje formátovanou velikost.
5. Dlouhý hlavní název se posouvá pouze nativním mechanismem fokusovaného `ControlButton`; velikost zůstává viditelná a žádný nový Timer, ticker nebo periodický Python poll nevzniká.
6. Primární CTA zmenšit o nadbytečnou pravou rezervu, zejména u **Přehrát**, bez oříznutí známych lokalizovaných textů v Default i Nocturne fontsetu.
7. Nová prezentace sdílí viewport, kolečko, PageUp/PageDown, scrollbar, identitu slotů, generační čtení, Back, detail souboru a paměťový návrat po přehrání se zbytkem Nocturne.

## Necíle a anti-cíle

- Nemění se cesta seriálu: karta seriálu nadále otevře sezóny; epizoda nadále vede ke své Webshare akci.
- Nepřepíná se do nativní Kodi složky a nepřidává se nativní vertikální `list` control s druhým fokus/scroll modelem.
- Nevznikají nové TMDB endpointy ani nové kategorie katalogu. Filmy/Seriály použijí dvě existující netypované discovery podmnožiny pro příslušný media typ.
- Watchlist se nemaže, nefiltruje a jeho Home/Můj seznam chování se nemění.
- Fronta a Historie zůstávají v kartách; nový seznam platí jen pro výsledky hledání `files`.
- Nevzniká dvouřádkové ani zalamované zobrazení souborů. Uživatel výslovně vybral jeden řádek s posouváním při fokusu.
- Výběr souboru stále otevře jeho detail; primární Play je jediná cesta k vyřešení vlastněného Webshare streamu. Nocturne po zavření detailu znovu nespouští `plugin://…action=play` přes `PlayMedia`.
- Neodstraňuje se omezení plotu Default `45–68`, Nocturne `41–62`, autoscroll `3000/6000/10000`, šest sloupců mimo files ani omezené GUI pooly.

## Posouzené přístupy

### A — specializovaný file-row renderer uvnitř společného viewportu (schváleno)

`GridDocument` dostane pro files jednořádkové bloky s jednou kartou na blok. Samostatný omezený pool plnoširokých nativních tlačítek použije `setLabel(full filename)` a párový pool neinteraktivních pravých `ControlLabel` prvků pro formátovanou velikost. Zachová identity `(section, card)`, offset, Back i snapshot. Cenou je rozšíření čistého geometrického modelu a XML o další omezené pooly. Kodi 21.2 totiž neexponuje Python `ControlButton.setLabel2()`; nativní akceptace toto dosavadní mock-tištěné tvrzení vyvrátila.

### B — předání výsledků do běžné Kodi plugin složky (zamítnuto)

Snižuje vlastní UI kód a poskytuje nativní ListItem přehled. Současně opouští Nocturne prezentaci a znesnadňuje zachování stejné Back historie, detailu a paměťového návratu po přehrání.

### C — nativní vertikální `list` control uvnitř okna (zamítnuto)

Umožní běžný seznam, ale vytváří druhý systém fokusu, selection-to-card mapování, scrollování a restore. To obchází schválený jediný virtuální viewport a zvyšuje riziko starých identity/focus chyb.

## Aktivace karet a uložených dotazů

- Ve společné kartové aktivaci se `movie` předá přímo existujícímu `_search_handoff(card.action)` místo `_open_detail(card)`.
- Focus řeší pouze `_apply_grid_target`/`_update_hero`; nesmí volat Webshare hledání ani hybat historií obrazovek.
- `query` předá původní text přímo `_show_webshare_results(card.original_title)`. Před tím se, jako rozhodnutí implementátora, vynulují `search_category` a `search_sort`, aby zbytkové filtry předchozího filmu nezměnily opakované hledání. Uložený dotaz se opakovaným spuštěním znovu nepřidává do historie; nové dotazy z klávesnice použijí stávající `remember_query`.
- Ostatní typy karet — zejména `tvshow`, `season`, `episode` a `file` — zachovají současný detail anebo specializovaný flow.
- Interní Webshare cesta zůstává bez autoplay, watched změn a nových account/watchlist požadavků. Back ve files obnoví původní prezentaci; u přímého filmu už mezi ní a původní kartou není vložený detail.
- Smazání uloženého dotazu zůstává dostupné jako existující sekundární akce `1006` na fokusované query kartě, nikoli jako povinný detail mezikrok.

## Filmy a Seriály

`_show_media(category)` sestaví pouze discovery rails odpovídající `popular_<category>` a `top_rated_<category>`.

- Popular je hned `loading`, top-rated zůstává `cold` a načte se existujícím viewport+preload mechanismem.
- Nechtějí se vkládat `watchlist_movies` ani `watchlist_shows`; volána nebude ani počáteční watchlist read skupina pro tuto obrazovku.
- Home pokračuje se dvěma watchlist previews a katalogovými rails. Můj seznam zobrazuje kompletní dvě watchlist kolekce.
- Po odstranění první řady musí initial focus patřit první použitelné discovery kartě/statusu a scroll musí začínat clampovaně na nule v nové obrazovce.

## Kompaktní CTA

`measure_action()` zachová levou rezervu primárního tlačítka `30` kvůli textovému originu a případné Play ikoně. Pravá rezerva primárního tlačítka se změní z `30` na společných `14` jednotek; vedlejší CTA se nemění.

- Default: zachovat kalibrovaný boundary slack `2`; Nocturne `1`.
- Pro Nocturne **Přehrát** je očekávaná šířka `40 + 30 + 14 + 1 = 85` místo `101`.
- Pro Default **Přehrát** je očekávaná šířka `45 + 30 + 14 + 2 = 91` místo `107`.
- Ostatní popisky použijí stejné konečné kalibrované ink extents, nikoli odhad podle počtu znaků. Neznámý label nadále použije celou legacy šířku.
- Vrstva pozic pokračuje bez kolizí v pořadí viditelných CTA. Obrázek uživatele slouží jako nativní akceptační případ; mock šířky samy o sobě nejsou důkaz finálního vzhledu.

## Model názvu a velikosti souboru

Neměnný `Card` dostane na konec volitelnou hodnotu `size_label: str = ""`, aby existující position-based konstruktory zůstaly kompatibilní.

`webshare_card()` jednou zformátuje `size/sizelized` pomocí existujícího `_sizelize()`:

- `title` zůstane kompletní `"filename (size)"` pro hero a dosavadní čtenáře karty;
- `original_title` zůstane přesný úplný XML název souboru;
- `size_label` obsahuje jen zformátovanou velikost pro pravý text seznamu.

Název se v modelu neusekává, nedělí podle závorek a nereparsuje se ze složeného labelu. Snapshot obsahuje tutéž immutable Card hodnotu jako dosud, bez nového persistence, loggeru, tokenů ani dalších runtime objektů.

## Geometrie a nativní pool seznamu

### Čistý model

- `build_grid_document()` dostane explicitní volbu file-list prezentace pro `screen="files"`.
- Každá karta vytvoří samostatný `GridBlock(kind="file_row", section, (card_index,), top, FILE_ROW_HEIGHT)`.
- Výchozí `FILE_ROW_HEIGHT = 56`, stávající `BLOCK_GAP = 12`. Jedna stránka a posouvání stále vycházejí z virtuální výšky, nikoli z nativního read-backu.
- `section_rows`, `scroll_to_target()`, `move_grid_target()`, `visible_blocks()` a clamp/max offset použijí bloky jednotně pro karty i file rows.
- Nahoru/dolů se vybere předchozí/následující jednořádkový blok; doleva/doprava zůstane aktuální jediný sloupec. Krátká prázdná/error kolekce použije stávající status/retry blok.

### Nativní vykreslení

- Pro Default i Nocturne XML vznikne pool **12 tlačítek `5800–5811`**. Dvanáct slotů bezpečně překrývá maximální počet plných/částečných `56 + 12` bloků v existujícím `60–700/702` viewportu; pool se nikdy nenafukuje podle celkového počtu výsledků.
- Každý button je `x=32`, `width=1216`, runtime height `56`, zarovnání vlevo a svisle na střed, existující lokalizované fonty/vzhled fokusu. Nepoužívá poster/shade pool.
- Button dostane `setLabel(card.original_title)` a `textwidth=1024`, aby posouvaný název nepřekrýval velikost. Párový `ControlLabel 5850–5861` dostane `setLabel(card.size_label)` a zarovnání vpravo. Kodi 21.2 `CGUIButtonControl.ProcessText()` samo provádí `SetScrolling(HasFocus())`; žádný Python text-scroll se neimplementuje.
- Každý slot vytvoří stejnou identity vazbu `(section, card)` jako karta. Focus frame použije skutečnou šířku/výšku bloku; dosavadní `120`-pixel card předpoklad se zobecní na renderer slot height.
- Neaktivní card, file, status, heading i focus pooly jsou při každém renderu explicitně skryté. Nové dynamické XML controls **nemají literál `<visible>false</visible>`**, protože Kodi 21.2 by jinak Python nemohl znovu zobrazit (`a32db39`). Nepoužité sloty skryje renderer při `onInit` a každém dalším bindu.
- File sloty se zahrnou do společných click/focus/snapshot podmínek; žádná větev nesmí spoléhat pouze na rozsah `5600–5635`.

## Back, playback a async hranice

- Původní generace/lifetime/source/presentation epoch zůstávají jedinou obranou proti starým read výsledkům. File rows nespouštějí nový typ requestu při každém renderu.
- Snapshot zaznamená stejné rails, selected identity, file focus ID, grid offset a histories. Obnova vytvoří nový provider/coordinator a target nejdřív plně odhalí; deleted item použije nearest fallback bez aktivace jiného souboru.
- File detail a CTA **Přehrát/Informace/Stáhnout/Fronta** zachovávají dosavadní operace. Primární Play použije existující Webshare `file_link`; výsledný `PlaybackResult` a `ListItem` zůstávají jen v paměti on-demand skriptu a obsahují stejné hlavičky včetně `wst` a mimetype jako klasická cesta. Token se nezapisuje do snapshotu, Window Properties ani logů.
- `netflix_home` předá vyřešený `ListItem` přímo stejnému `xbmc.Player`, který zároveň přijímá `onPlayBackStarted/Stopped/Ended/Error`. Nevolá pro něj `PlayMedia` ani druhý plugin request; nativní Kodi 21.2 v takovém vnořeném handoffu spolehlivě zasahovala chyba dvou souběžných busy dialogů. Neallowlistuje se žádná nová cizí URL.
- Kodi 21.2 doručuje čekající Python callbacky pouze z nativního callback pumpu. Čekání proto používá omezené `Monitor.waitForAbort(0.1)` mimo vlastní condition lock, nikoli `threading.Condition.wait()` pro reálný Kodi adapter. Nepolluje `isPlaying`, síť ani čas média; nevzniká worker, Timer, service nebo nový UI control. Po skutečném EOF navíc jeden nativní pump `0.5` s odemčenou condition nechá dokončit zánik fullscreen player modálního GUI dříve, než se obnovené okno otevře přes `doModal()`. Stop nemá dodatečnou pauzu. Návrat obnoví file list, vybraný řádek, fokus a offset jednou, bez replay; samotný ended restore vyžaduje samostatnou nativní akceptaci.
- Nativní `onClick(file)` může být doručen před `onAction(SELECT)` a požadavek `setFocusId(1005)` v této době ještě nemění čtený fokus. Detail po sobě zařadí `SetFocus(1005)` přes existující runtime builtin; nativní sekvence tak skončí na CTA a druhý Enter spustí Play. Při nulovém offsetu se CTA focusu nepřidává redundantní redraw gridu. Důkazem je nativní `1005 → 5600 → 1005` a následné reálné přehrání, nikoli samotný rámeček na obrázku.
- Retry, prázdný výsledek a paging mají omezený viditelný focus. Nativní explicitní směry nesmí ukazovat na skrytý `5600`; ve files použijí stávající Python reconciliaci a skutečný `5800–5811`/status target.

## TDD a ověření

1. RED: film/Enter i click volají kanonický Webshare handoff bez detailu/autoplay; focus nic nespouští. tvshow flow zůstane.
2. RED: uložený query okamžitě hledá stejný text, resetuje zbytkové filtry a nevkládá detail.
3. RED: Filmy/Seriály nemají watchlist rails ani watchlist read; Home/Můj seznam zůstanou beze změny.
4. RED: Default a Nocturne CTA šířky dokazují menší primární pravou rezervu; všechny non-primary widths a complete-text hranice zůstávají.
5. RED: `webshare_card()` oddělí úplný `original_title` a `size_label`; zvlášť dlouhý název se nikde programově nezkrátí.
6. RED: files dokument má jednu `56`-vysokou row na kartu, column navigation je stabilní, scroll/clamp/nearest fallback odhalí celý řádek.
7. RED: oba XML layouty mají 12 dynamických button slotů a 12 párových labelů bez permanent skin-hidden; renderer plní hlavní/pravý label, identity, ohraničený pool a focus. Native scrolling se zdrojově opírá o Kodi button behavior, ne o domový mock posuvník.
8. RED: detail Back, search paging, retry, async late result, playback stop i ended obnoví file list/card/focus/offset bez replay a bez starého outcome.
9. Celá `unittest` sada, Python 3.8 AST, kontrola XML ID/poolů, release verifier a nezávislé read-only review musí projít před přestavěním lokálního ZIPu.
10. Nové nativní regrese nesmí být prohlášeny za vizuálně ověřené jen z fake `setVisible`, pozic ani `.label` hodnot.

## Uživatelská nativní akceptace

V reálném Kodi na druhém PC se ověří:

- fokus filmu beze změny obrazovky a click/Enter rovnou na Webshare;
- přímé opakování uložené query a možnost Back;
- Filmy/Seriály bez osobních rails a s funkčním lazy načtením návrhů;
- kompaktní a kompletní **Přehrát**/**Informace o souboru** na původním screenshot případu;
- plnoširoké file rows, pravá velikost a nativní horizontální scroll extrémně dlouhého názvu jen při fokusu;
- wheel, PageUp/Down, scrollbar a šipky u první/poslední částečně viditelné řady;
- file detail Back a stop i natural end videa s obnovením stejné row/focus/offset;
- žádné nové `Control 58xx asked to focus but can't` ani permanentně prázdný obsah pod CTA v Kodi logu.

Před touto akceptací se lokální verze nenazve nativně hotovou; push, tag a publikace zůstávají nadále pouze na výslovný pokyn uživatele. Protected `2026-11-26` dokumenty se tímto návrhem nemění.
