# Nocturne — vizuální a funkční remediace auditu

Datum: 2026-11-28

## Záměr a důvod

Druhý vizuální audit ověřil, že podstránky mají hlavní funkce i společný vizuální základ s Home, ale nejsou všechny použitelné nebo jednotné. Uživatel požádal oprovedení all audit findings. Cílem není jiný design, nový framework ani rozšíření podpory produkčních služeb. Cílem je, aby byly existující akce **zjevné, použitelné, srozumitelné a v souladu s Home**.

## Rozsah UX-01 až UX-10

### UX-01: Retry je viditelná dostupná akce

- Error rail má hlavu **Chyba při načítání** a vybraný nativní řádek **Zkusit znovu**, nikoli pasivní text bez fokusu.
- Vybraný error-stop má stejný vnitřní fokus geometrie jako obsahová karta; nevzniká vnější rámeček ani nová bitmapa.
- Zachovávají se existující `_retry_or_focus`, query, category, sort, raw offset i history. Žádná nová síťová operace kromě zamýšlené operace uživatele.
- Callback UI čte `rail.status == "error"`, ne jen přítomnost dat, a nezobrazuje „More“ mimo platné cíle.

### UX-02: Back vrací původní fyzický i sémantický fokus

- `_presentation_history` rozšiřuje uložený kontext o poslední cíl fokusu.
- Při návratu se obnoví původní rail+karta a odpovídající viditelný slot; pro původně aktivní CTA platí dostupný ekvivalent v `_visible_actions`.
- Pokud cíl zanikl, volí se vhodný fallback; nesmí se jen ponechat první libovolně viditelný prvek.
- Původní index, card index, visible window, detail a query/offset/cursor zůstávají v jednom atomickém snapshotu.
- Speciální přechod seasons → TV detail zachovává primární CTA; nevrací slepě původní seznam, pokud zamýšleným kontextem je detail.

### UX-03: Queue membership, feedback a nativní hlášky

- Ve Window se drží membership pouze pro aktuální relaci: neznámý stav na začátku, **ověřený stav** po skutečném načtení `webshare_collection("queue")` nebo po úspěšné vlastní mutaci.
- Při otevření reálné kolekce se membership znovu nahraje z existujících FileEntry ID. Otevření file detailu **nepřidává další HTTP dotaz**.
- Po úspěšném queue/dequeue updatuje UI akci z platné add na patřičný toggle. Neúspěšná mutace membership nemění. Na počátku, když membership není známo, je povoleno obvyklé **Přidat**, ale UI netvrdí, že položka ve frontě není.
- `queue` zůstává cílová kolekce; `history` není toggle fronty a používá vlastní remove history.
- Krátké lokalizované notifikace **Přidáno do fronty / Odebráno z fronty** nahrazují dlouhé věty useknuté v nativním toastu. Poskytovatel notifikací zůstává existující, styl toastů nativní.

### UX-04: Empty výsledky jsou kontext a akce, ne inertní karty

- Prázdný Webshare result místo duplicitního textu a inertní karty nabídne **Nové hledání** přes stejnou `ask` klávesnici.
- Zrušení klávesnice nezmění dotaz ani stránku. Nový dotaz resetuje category/sort i offset stejně jako dosud.
- Prázdné queue/history používají stávající lokální text **Fronta je prázdná / Historie je prázdná**, ale nezobrazí falešnou interaktivní kartu ani nepodporovaný CTA.
- `raw_count` a následné stránky zůstávají zachované; prázdný filtrovaný view není důkazem prázdné celé odpovědi.

### UX-05: TMDB error states a retry

- TMDB provider chyby mají vlastní lokalizovaný text, nikoli obecnou zprávu o Webshare API.
- Chybná sezóna/epizoda poneche relevantní aktuální kontext a opakovatelnou akci **Zkusit znovu**.
- `open_seasons` i `open_episodes` se provedou před odpovídající screen/push/reset transakcí, takže selhání provideru nezanechá prázdný pokročilý stav.
- Úspěšné retry vymaže error feedback a obnoví běžné CTA/metadata.

### UX-06: Konzistence fokusu CTA

- Zachovat geometrii stávajících primárních/secondary tlačítek i jejich celočíselné pozice a šířky.
- Primární Nocturne akční vzhled má použít stávající Nocturne textury a čitelné barvy, ne cizí červený rámeček, který byl viditelný po watched.
- Karty a vnitřní focus 190×2 / 2×120 na kartě 194×120 zůstávají beze změny. Nepřidávat nové dekorace ani vlastní outline PNG.

### UX-07: Hero artwork fallback

- Hero používá jen dostupná data ve stejném pořadí jako karta: `fanart → thumb → poster`.
- Bez obrazu vzniká nestabilní/externí URL; nevyrábět fanart z jiného dílu, náhodně zvolený titul ani nový bitmapový stand-in.
- Native textové labely, fontset a hero geometrie zůstávají beze změny.

### UX-08: Aktuální hlavní sekce

- Aktivní položka navigace se synchronizuje se screenem; detail používá `detail_origin`, seasons/episodes původní show originu.
- Zvýraznění pouze barvou/stávající geometrií, bez přepočtu nativních fontů a bez nové navigace.

### UX-09: Názvy, labely a ikony akcí

- Jeden společný mapovací kanon pro `popular_movies/popular_shows/top_rated_movies/top_rated_shows`, sdílený providerem i Window kontrolerem pro cold/loading/error/content.
- Czech uses natural consistent forms `Populární filmy`, `Populární seriály`, `Nejlépe hodnocené filmy`, `Nejlépe hodnocené seriály`; English/Slovak localized equivalents. Nepřidávat nové varianty pro stejný source na různých stavech.
- `new_query` má primární CTA **Nové hledání** podle skutečného volání klávesnice. Play ikona se zobrazí pouze pro play/search kontexty, ne pro navigaci do sezón nebo nové hledání.
- Icon má nový oddělený control ID, aniž by se recyklovala skrytá `1012` kompatibilní kontrola.

### UX-10: Ověření nestability

- Fresh Home card1 → card2 → druhá řada → Matrix → Interstellar se ověří opakovaně; controller index, native selection, hero i frame musí odpovídat stejné kartě.
- Focus/lazy slot má zůstat totožný po načtení druhé řady. Back musí mít klikací cíl i původní fyzický focus.
- Nesmí se potlačit skutečný sporadický FAIL, jen upravit čekání na nový správný nativní stav.

## Zvolené přístupy a alternativy

### Zvoleno: stejný WindowXML, synchronní poskytovatelé a evidence membership pouze z ověřených kolekcí/operací

Výhoda: žádná nová služba, nový thread, nový provider transport ani nečekaný HTTP při otevírání detailů. Všechny změny zůstávají v kontroleru, sdílených label mapách, stávajících XML a lokalizacích. Membership není předstírán při neznámém stavu.

### Alternativa: dočítat frontu při každém file detailu

Byla odmítnuta uživatelem. Zvyšuje synchronní latenci a provoz provideru kvůli zobrazení jednoho tlačítka. Zachovává se pouze možnost aktualizovat membership při skutečném otevření fronty, ne při každém detailu.

### Alternativa: nový datový/vizuální framework a nový async owner

Mimo rozsah i stávající architekturu. Nepoužít novou komponentovou službu, nový background worker, nový runtime transport nebo globální skin.

## Omezení a kompatibilita

- ID `plugin.video.yawspreloaded`, název **YAWsP Reloaded**, původní ikona, Nocturne default, explicitní Classic a bookmark-routy beze změny.
- Header je **YAWSP**. Scoped `Nocturne` fontset se obnovuje na předchozí hodnotu (`Default`, `Arial` apod.) po zavření i při výjimce.
- Hero zůstává jeden nativní label, bez bitmapového nápisu, glyph slotů, deformace nebo GDI/SFNT metrik. Kicker `1012` zůstává prázdný a skrytý. Pokračování sledování se neodhaduje.
- Bez produkčního profilu, reálného účtu, produkční služby, vzdáleného provideru nebo reálné cloudové mutace.
- Native ověření pouze v izolovaném Kodi 21.2 / Windows / Estuary / 1920×1080 se syntetickým loopbackem.
- Žádný commit, merge, push, tag, release, public installer ani trvalý release ZIP.
- Bez odebrání funkcionalitetrailer/download/play: v kódu zůstávají stávající handoffy, ale jejich skutečné dokončení se nadále netvrdí ověřené.

## Testovací brány a důkazy

1. Pro každou chybu/nové chování nejdřív konkrétní RED unit regrese, potom minimální GREEN implementace a relevantní širší modulární kontroly.
2. Testy musí prokázat skutečný output, ne atribut kontrolu `.visible`, který reálné Kodi nemá. Fake event-pair musí respektovat native `onClick -> onAction(Select)` i Action-only mock.
3. Native matrix ověří public/lazy, watchlist oba typy, movie/TV/seasons/episodes, search a nové hledání, Webshare files a stránky, queue/history a Settings.
4. Zvlášť jsou povinné PNG: explicitní retry+fokus, empty/new query, Back fokus, movie/TV hero-art, queue toggle po add, native toast bez ořezu, active section, error TMDB a úspěšný retry.
5. U native failure/retry se ověří stabilní trvání chyby až po explicitní opakování a teprve potom skutečný úspěch. Loading/error není jen text v observeru.
6. Finální `python -m unittest discover`, `git diff --check`, resource/localization kontroly a `verify_release.py` pouze pro dočasnou validaci, ne pro packaging nového release.
7. Aktualizovat README funkcionalitu a ověřovací dokumentaci podle průchozích výsledků, nikoli jako nové release. Uživateli předat reálné vizuální důkazy a neprokázané hranice.

## Rozhodnutí po builder kontrole

1. **Kategorie se při chybě nepřepisují obecnou hláškou.** `title_control` si drží kanonický source název pro cold/loading/error/content. Lokalizovaná chyba je samostatný obsah stavu; retry je interaktivní výběr s viditelným fokusem. Error tedy nesmí zrušit rozlišení jednotlivých kategorií.
2. **TMDB failure používá existující primární CTA.** Na TV detailu/sezóně se po TMDB selhání zobrazí `1005 = Zkusit znovu` a obsahový lokální TMDB text v hero. Obrazovka a history stack se před úspěšným voláním nemění; po úspěchu se error text a dočasná CTA vrátí k obvyklým akcím. Nevzniká nová chybová řada.
3. **Neakční prázdné stavy jsou display-only.** Queue/history nese na prázdnou zprávu fokus jako na položku. Při bezpředmětném prázdném views e focus přesune k dostupné horní navigaci (`2001`). Error retry a „Nové hledání“ jsou první třídou akcí, nikoli nový falešný provider typ ani inertní placeholder karta.
4. **Membership je explicitně časově a identitně ohraničený.** Po chybě reálného queue reloadu může zůstat poslední potvrzený lokální membership, protože bez úspěšné odpovědi nemáme nová autoritativní data. Po otevření systémového Settings se membership vynuluje do stavu unknown; po změně účtu neúmyslně nezdedíme toggle z předchozí identity. Nové čtení fronty nebo úspěšná mutace jej znovu potvrdí. Stav umírá s Window a nikdy nezapisuje tokeny do logu, UI nebo dokumentace.

Podle těchto rozhodnutí se mají psát konkrétní testy. Všechny změní chování jen uvnitř vybraného WindowXML a existujících provider callbacků; nejsou to nové globální preference uživatele.

## Co zůstává otevřené pouze pro další ověření, ne pro nachlášení

- Skutečné přehrání filmu/traileru a dokončené stahování.
- Reálné produkční účty, aktualizace membership provedené jiným procesem během otevřeného stejného Window a všechna nastavení Kodi.
- Jiné skiny, Kodi 19, mobil, tablet, Linux/ARM, jiná rozlišení asistivních zařízení a RTL shapings.
