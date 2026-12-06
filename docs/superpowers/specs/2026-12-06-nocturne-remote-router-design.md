# Nocturne Remote Router — návrh opravy ovládání

**Datum:** 2026-12-06
**Výchozí commit:** `8ba4cef`
**Stav:** návrh po read-only auditu; implementace ještě nebyla schválena

## 1. Záměr a důvod

Uživatel ovládá Nocturne na televizi dálkovým ovladačem. Stávající sada prochází (`1188` testů, `3` skipy), ale audit veřejných `onAction`/`onClick` a asynchronních mezistavů odhalil 14 vad: neviditelný fokus, jedno OK aplikované na dvě obrazovky, nefunkční retry, ztrátu uživatelské navigace po dokončení čtení a nesouhlas mezi popiskem a vykonanou operací.

Cílem je spolehlivé a předvídatelné ovládání celé obrazovky Nocturne, nikoli jen zelené jednotkové testy. Jedno fyzické OK má vyvolat právě jednu uživatelsky zamýšlenou akci. Dokončení čtení nesmí ukrást fokus, změnit význam právě probíhajícího vstupu ani nechat obrazovku bez dosažitelné akce.

## 2. Rozsah

Pokrýváme Native WindowXML režim Nocturne v `yawsp_app/netflix_window.py`, jeho čistý navigační model, oba skin layouty a testovací nativní adaptéry.

Povinné obrazovky a stavy:

- Domů, Filmy, Seriály, Můj seznam a Hledat;
- Fronta, Historie a návrat z nativního Nastavení;
- katalogové detail y, sezóny, epizody a Webshare výsledky;
- hero a všechny viditelné CTA, horní navigaci `2001–2008`, karty, file-row, `zobrazit vše`, statusy a stránkování;
- prázdné, loading, error, částečně a opačně načtené řady;
- playback restore, PageUp/PageDown, kolečko a zpětné klávesy `9`, `10`, `92`;
- smíšené nativní události Click → SELECT i akce dodané pouze přes `onAction()`.

Zachovají se:

- první nový Enter na file-row spustí resolved playback přímo;
- původní seznam, karta, fokusový slot a stránkování se obnoví po přehrání;
- stávající `NativeGridRenderer`, virtuální dokument, bounded sloty a privátní async playback handoff;
- oba XML layouty a stávající vzhled, chybová oznámení a lokalizace;
- stávající závislosti a kompatibilita kódu s podporovanými verzemi Kodi.

## 3. Mimo rozsah a anti-go als

- Nepřepisujeme Webshare/TMDB protokoly, databázi, downloader ani klasický plugin UI.
- Neměníme vizuální identitu, počet sloupců, viewport, pool karet ani geometrii mimo nezbytnou korekci fokusu.
- Neřešíme obecnou optimalizaci rychlosti sítě ani nové katalogové funkce.
- Nezakrýváme chyby pouhým přesunutím fokusu bez opravy akce, která byla pro uživatele zamýšlená.
- Nevydáváme release/tag/push. Nový testovací ZIP vznikne až po kompletním ověření a dokumentační aktualizaci.
- Nepovažujeme unit/mock průchod za důkaz nativního TV chování.

## 4. Zvolený přístup a alternativy

### Vybráno: centrální Remote Router

Uživatel výslovně zvolil nový navigační router. Vznikne čistá, deterministic ká vrstva oddělená od Kodi a providerů. `NativeNetflixWindow` bude pouze adaptér mezi nativními událostmi, routerem a prezentačními příkazy.

Router dostane normalizovanou událost a neměnný popis aktuální prezentace. Vrátí příkaz nebo sekvenci příkazů: zaměřit konkrétní prvek, aktivovat kartu/CTA, přejít na obrazovku, vrátit se, posunout dokument, odmítnout duplicitní echo, případně neudělat nic v inertním loading stavu.

### Zváženo a zamítnuto: lokální záplaty

Jediné podmínky v jednotlivých větvích by měly menší diff, ale stávající regrese právě vznikly nekoordinovanými výjimkami pro SELECT, file aktivaci a fallback fokusu. Neřeší společný kontrakt a proto nejsou dostatečné pro zvolený cíl.

### Zváženo a zamítnuto: další opravy stávajících handlerů bez routeru

Byl to původně doporučený nižší regresní přístup, ale uživatel zvolil router. Zachováme proto stávající prověřené renderer/playback komponenty, abychom rozsah změny omezili na navigační a prezentační rozhodování.

## 5. Architektura

### 5.1 Jedna normalizace nativních událostí

Vstupy budou mít explicitní typ:

- směr `LEFT`, `RIGHT`, `UP`, `DOWN`;
- `SELECT`, `BACK`, `PAGE_UP`, `PAGE_DOWN`, `WHEEL_UP`, `WHEEL_DOWN`;
- nativní `CLICK(control_id)`;
- `FOCUS(control_id)` a speciální notifikační `FOCUS(59999)`;
- pointer/drag události zůstanou pouze adaptérem pro existující scroll ovládání.

Kodi action ID se přeloží na jednom místě. Page, wheel, Back a jiné samostatné uživatelské vstupy vždy ukončí jakýkoli čekající SELECT původního kliknutí.

### 5.2 Atomická SELECT korelace

Každý `CLICK` získá identitaci navázanou na původní ovládací prvek, prezentační epochu a obrazovku. Druhotné `SELECT` echo stejné nativní aktivace se spotřebuje jednou a už se nesmí aplikovat na nový fokus ani novou obrazovku.

Repozitář neprokazuje, zda na podporovaných verzích Kodi dorazí SELECT echo po každém relevantním Clicku. Korelace proto nesmí čekat donekonečna. Použije krátké výchozí okno `250 ms` s injektovanými monotonickými hodinami; nevznikne žádný nový timer ani worker. Nejde o hodnotu doloženou nativním měřením, ale o laditelnou počáteční hodnotu, která se musí podrobit TV akceptaci. Nezávislý směrový vstup, Page, wheel, Back i nový Click korelaci okamžitě ukončí. `SELECT` po uplynutí okna je vždy nová uživatelská akce. Tím se zamezí trvale spolknutému OK, pokud echo nedorazí, a současně se potlačí okamžité echo.

Neexistuje výjimka „deferred file activation“ ani výjimka podle původní obrazovky. Tím stejný vstup nemůže otevřít Frontu/Historii a zároveň spustit první soubor.

Samostatný `SELECT` bez čekajícího echa aktivuje aktuální fokusovaný prvek. Tím zůstává zachováno první přímé přehrání file-row. Nový uživatelský vstup po Click → SELECT nebo po uplynutí korelačního okna nikdy není potlačen. Testy musí oddělovat action-only uživatelské OK, explicitní nativní pár Click → SELECT i Click bez echo následovaný novým OK před/po expiraci; nesmí jeden styl používat jako důkaz druhého.

### 5.3 Fokusová kotva a vlastnictví výběru

Router uchovává poslední stabilní uživatelský fokus odděleně od dočasného notifikačního fokusu. `59999` slouží jen k probuzení drainu; nikdy se nestává stabilním cílem. Po drainu se obnoví aktuální platný cíl podle identity prezentace.

Pravidla dokončení čtení:

- fokus na horní navigaci zůstává na horní navigaci, dokud uživatel nestiskne Down;
- fokus na CTA zůstává na CTA, pokud je nadále platné;
- fokus na kartě/file-row se obnoví podle identity média, nikoli pouze recyklovaného ID slotu;
- pokud identita zmizí, router vybere nejbližší plně viditelný platný cíl v téže řadě, potom sousední platný cíl;
- po opačném dokončení se nesmí stát, že nativní slot má jiný target než controller/hero;
- pokud vybraný cíl není viditelný, nejprve se sjednotí model, offset a sloty, teprve potom se nastaví nativní fokus;
- neplatný nebo neviditelný fokus po jakékoli veřejné operaci je chyba kontraktu, ne očekávaný mezistav.

### 5.4 Prezentační mapa místo rozptýlených ID podmínek

Adaptér routeru poskytne viditelné cíle a jejich role:

- `NAVIGATION`: aktivní položka podle skutečné obrazovky/originu;
- `ACTION`: CTA v pořadí viditelných tlačítek;
- `GRID`: target `(section, card)` a identita karty;
- `MORE`: identita původní řady;
- `STATUS`: inertní loading, aktivovatelný retry a neakční prázdný status jako různé role;
- `SCROLL`/`POINTER`: existující scroll podpora, nikoli skrytý uživatelský výběr.

Všechny směrové cesty vycházejí z téže mapy. Horní navigace projde osmi viditelnými položkami v obou směrech. Up z prvního obsahu vždy nabídne CTA nebo aktivní horní položku; neakční prázdný status nemůže vytvořit slepou cestu.

### 5.5 Identita cílových řad

`zobrazit vše` předá cílové obrazovce původní `rail.key`. Katalog Filmy/Seriály po otevření vybere odpovídající `popular_*` nebo `top_rated_*`, nikoli shodný titul v jiné řadě nebo fallback podle původního číselného indexu.

Aktivní navigace je jednoznačná: Queue → `2006`, History → `2007`. Vyhledávací výsledky zůstávají pod `2005`; série/sezóny/epizody pod `2003` pouze podle existujících pravidel původu.

### 5.6 Loading, error a retry

Loading status je inertní. Enter na něj neotevře dialog, nespustí hledání ani retry.

Error status má právě jednu sémantiku: opakovat čtení právě chybné řady se stejným dotazem, offsetem, kategorií, řazením, zdrojem nebo kolekcí. Retry nenačítá znovu úspěšné řady sdíleného původního intentu a nesmí přepsat jejich prezentaci. Pro dílčí retry se použije samostatný intent se stejnými parametry původního čtení dotčené řady; router mu zajistí nezávislou korelaci. Retry zahájí jeden nový intent; SELECT echo z jeho aktivace se nesmí promítnout do prvního načteného souboru.

Chyba search menu se roz dělí na samostatnou error/retry sekci a samostatnou obsahovou sekci utility karet. Retry opět načte search menu. Utility karty zůstanou aktivní protože jejich sekce nemá error status; nebudou se aktivovat ani potlačovat podle stavu jiné sekce.

Prázdný content status není zaměňován s loading/error. Prázdné Webshare výsledky nadále nabídnou nové hledání; neakční prázdné kolekce se při směrové navigaci přeskočí a nepředstavují se jako retry.

### 5.7 Nastavení a životní cyklus

Otevření Settings zneplatní staré čtecí epochy, ale po návratu obnoví **všechna nedokončená nebo zneplatněná čtení právě zobrazené obrazovky** novými intenty v aktuální epoše. Platí to pro Queue/History i Home, Movies, Series, My List, Search, Webshare výsledky, sezóny a epizody. Žádná tato obrazovka nesmí zůstat trvale `loading`. Úspěšně dokončené řady se znovu nenačítají; výjimkou je sdílený povinný celek, který bez nového čtení nemůže poskytnout platnou obrazovku, a ten musí mít samostatný akceptační test. Obnova použije identitu předchozího výběru a poslední platný fokus, nikoli notifikační kontrolu.

Pozdní výsledky starých epoch zůstanou zahozené. Každý potřebný nový intent vznikne jen jednou po návratu ze Settings. Router pro tento účel uchová restartovatelný popis pouze neukončených čtení aktuální obrazovky; nerestartuje již dokončenou prezentaci.

### 5.8 Feedback a shoda CTA s operací

`link_failure` zobrazí stávající lokalizovanou bezpečnou obecnou Webshare chybu, ponechá seznam a stabilní fokus a umožní nový pokus.

Popisek i dispatch fronty se odvodí ze stejného rozhodnutí. V originu Queue při neznámé membership je skutečná operace dequeue, proto CTA musí říkat „Odebrat z fronty“. Playback restore a návrat ze Settings nesmí vytvořit opačný popisek. Žádná mutace neproběhne pouhým fokusem.

### 5.9 Back kontext

Top-level otevření utility z horní navigace si ponechá existující pravidla. Utility otevřená z karty v Hledat však uloží původní search prezentaci a Back se do ní vrátí včetně vybrané utility/dotazu. Další Back pak pokračuje podle normální historie; nevznikne cyklus search ↔ utility.

## 6. Povinné regresní akceptační scénáře

Každý regresní scénář odpovídající jednomu ze 14 auditních nálezů nejprve selže proti stávajícímu kódu z relevantního důvodu; teprve potom se implementuje router/oprava. Scénáře označené jako zachování existujícího správného chování musí před změnou projít a slouží jako guard proti nové regresi — pro ně se umělé fail-first neočekává.

1. Prázdná/error Queue a History po skutečném `setFocusId(59999)` a drainu obnoví stabilní cíl; všechny šipky reagují.
2. Failed direct playback po `59999` obnoví původní file-row/CTA a umožní retry.
3. Click → SELECT při otevření Queue/History, retry i utility karty nespustí playback. Nový samostatný Enter na file-row přehrání spustí jednou.
4. Loading Webshare status po Left/Right a Enter neotevře dialog a nevytvoří další worker/dotaz.
5. Search menu error nabídne funkční retry a utility karty zůstanou aktivní nezávisle na error sekci.
6. Movies s alespoň 8 unikátními kartami v každé řadě a opačném dokončení zachovají shodu fokus/target/controller/hero a viditelnost; stejně po Show more.
7. Dokončení Movies, Series, Search a My List ponechá top-nav fokus, dokud uživatel nestiskne Down.
8. Prázdná první řada a karta bez CTA mají funkční cestu Up do aktivní navigace.
9. Každý scroll vstup ukončí starý SELECT marker; první nový Enter otevře aktuální sezónu.
10. Queue/History CTA Up vrátí `2006`/`2007`; aktivní barva odpovídá stejné položce.
11. Show more z populárních filmů/seriálů vybere stejnou původní řadu.
12. Všechny obrazovky s nedokončeným nebo Settings zneplatněným čtením se po návratu znovu načtou jen v potřebném rozsahu; Queue/History i Home, katalogy, My List, Search, Webshare, sezóny a epizody nezůstanou trvale loading a již úspěšné nezávislé řady se zbytečně nepřepíší.
13. Queue po playback restore i Settings ukazuje „Odebrat z fronty“ a vykonaná operace je dequeue.
14. `link_failure` oznámí chybu a zachová soubor/fokus pro retry.
15. Back z utility otevřené utility kartou v Search obnoví Search a původní výběr.
16. Akceptace zachování: Movie → files → první nový Enter spustí jedno přehrání; TV → sezóna → epizoda → files; Back obnoví jednotlivé vrstvy bez opakovaného načtení.
17. Všechny CTA informace, stažení, fronta, historie, trailer a stránkování se aktivují veřejnými cestami, ne privátním `_open_detail()` zkratkovitým fixture krokem.
18. Dlouhé deterministické sekvence přes všechny obrazovky nemají neviditelný fokus, slot/controller mismatch, neočekávané duplicitní query/play/mutace ani zacyklený Back.

## 7. Změna testovacího modelu

Nativní double musí modelovat skutečný fokusový přechod na `59999`, nikoli pouze zavolat `onFocus(59999)`. Bude umožňovat manuální a opačné dokončení intentů bez automatického drainu mezi public operátory. Katalogové fixture dostanou více unikátních karet a případy prázdných prvních řad.

Testy budou rozlišovat action-only událost, explicitní nativní pár Click → SELECT a chybějící echo před/po uplynutí korelačního okna. Nebudou tvrdit, že jejich pořadí nebo nastavených `250 ms` prokazuje konkrétní TV timing. Nativní limity se zapíší do akceptačního checklistu.

Původní uživatelské dokumenty, staré ZIPy a nesouvisející untracked plány zůstanou netknuté.

## 8. Implementační dávky a ověření

1. **Router a nativní události:** normalizace, SELECT korelace, scroll, fokusová kotva, sentinel.
2. **Prezentační synchronizace:** mapa cílů, aktivní navigace, Show more identita, opačné čtení, top-nav/CTA stabilita, prázdné řady.
3. **Operační stavy:** loading, error/retry, Settings, Search utility a Back kontext.
4. **Playback/mutace:** file direct play zachovat, failed-link feedback, shoda fronta CTA, restore.

Po každé dávce projdou dotčené testy. Před dokončením se spustí celá sada, deterministické sekvenční scénáře, kontrola obou XML a `git diff --check`.

Potom se aktualizují README/TECHNICAL a veškeré připravované release metadata podle skutečné verze `addon.xml`; nový ZIP se ověří přes `scripts.verify_release` a nezávislou kontrolou obsahu/hashu.

## 9. Nativní TV akceptace

Mocky neprokazují skutečné Kodi přesuny fokusu. Uživatel na TV ověří minimálně:

- kompletní horní navigaci v obou směrech;
- Movies/Series/My List bez samovolného opuštění menu po načtení;
- první prázdnou řadu, hero, CTA, Show more a návrat;
- Search loading/error/retry bez duplicitního dialogu a nefunkčních karet;
- Queue/History jedním OK bez automatického playbacku;
- file-row prvním novým OK s jedním playbackem;
- rychlé i pomalé Click-only/Click → SELECT varianty, včetně chybějícího echa a následného nového OK po korelačním oknu;
- selhání linku se zpětnou vazbou a funkčními šipkami;
- Settings během načítání a po návratu;
- popisek fronty odpovídající reálné operaci;
- Stop/Ended restore, PageUp/PageDown a Back v jednotlivých úrovních.

Dokud tato akceptace neproběhne, budou všechny závěry označené jako unit/mock verified s neověřeným nativním finišem.
