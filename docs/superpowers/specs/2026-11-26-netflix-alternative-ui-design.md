# Alternativní Netflix-like režim celého doplňku — návrh

**Datum:** 2026-11-26  
**Stav:** schváleno včetně pozdější uživatelské revize životního cyklu; původní Gate 0 **FAIL** zůstává zdokumentován, revidovaný stavový model prošel a povoluje plánovanou implementaci

**Závazná revize:** `2026-11-26-netflix-lifecycle-revision-design.md` nahrazuje pouze původní root/reentry životní cyklus; ostatní cíle zůstávají v platnosti
**Rozhodnutí uživatele:** výběr konkrétního provedení byl svěřen implementátorovi („vyber sam“).

## 1. Záměr a proč

Doplněk má dostat skutečně odlišný, filmový režim ovladatelný dálkovým ovladačem. Nepůjde jen o změnu názvu stávajícího InfoWall. Nový režim bude mít výrazný hero náhled, vodorovné řady posterů, jednotnou navigaci a domovskou obrazovku složenou z Objevit a TMDB watchlistu. Vyhledávání, Webshare soubory, fronta, historie, stahování, trailery, watched akce a seriálové epizody zůstanou dostupné z nového rozhraní.

Stávající nativní režim zůstane zachovaný jako výchozí a bezpečný fallback. Uživatel bude moci mezi režimy přepínat v nastavení bez reinstalace a bez ztráty dat.

## 2. Cíle

1. V nastavení přibude volba **Klasický / Netflix-like**, výchozí je **Klasický**.
2. Při aktivním Netflix-like režimu otevře spuštění doplňku jednu vlastní domovskou obrazovku bez dodatečného launcher řádku.
3. Domů kombinuje watchlist a stávající čtyři veřejné kategorie Objevit.
4. Hero panel reaguje na fokus: backdrop, lokalizovaný název, rok, žánry, hodnocení a popis pocházejí ze stejného normalizovaného záznamu jako posterová karta.
5. Vlastní prezentace pokrývá Domů, Objevit, watchlist včetně sezón a epizod, Webshare hledání a výsledky, Webshare frontu a historii. Nativní zůstávají pouze systémová nastavení, klávesnice, informační textové dialogy, QR, oznámení, YouTube/Kodi přehrávač a samotný Kodi skin mimo doplněk.
6. Všechny současné uživatelské akce mají v novém režimu ekvivalent: hledání původního názvu, trailer, watched, obnovení watchlistu, Webshare info, přehrát, stáhnout, zařadit/odebrat z Webshare fronty, odebrat z historie, stránkování a historie hledání.
7. Navigace funguje bez myši; po změně obsahu se obnoví smysluplný fokus. Prázdné stavy a chyby jedné řady nepřeruší ostatní použitelné řady.
8. Zachovat stávající autentizaci, snapshot/generation pravidla, jediného TMDB service writera, omezení úloh, sanitizaci chyb, dávkové limity a exactly-once dokončení plugin akcí.
9. Přepnutí zpět na Klasický zachová všechna dnešní chování a existující bookmarky nativních akcí.

## 3. Necíle a anti-goals

- Nejde o kopii značky, loga nebo proprietárních assetů Netflixu; jde o podobný typ rozložení a ovládání.
- Žádný autoplay filmů nebo trailerů a žádné automatické watched/download mutace.
- Žádná vymyšlená řada „Pokračovat ve sledování“, dokud doplněk nemá skutečná resume data.
- Žádné nekonečné stránkování Objevit ani načítání všech kategorií a celého watchlistu při prvním vykreslení.
- Žádný nový daemon, druhá služba, nový metadata writer, obcházení front nebo vlastní paralelní TMDB HTTP cesta.
- Žádná změna Kodi skinu, vynucení dark mode globálně ani claim, že posterové rozložení funguje stejně ve všech skinových rozlišeních. Vlastní okno má vlastní tmavé pozadí a definované 720p rozložení.
- Žádná produkční implementace vlastního okna, pokud nový Gate 0 neprokáže použitelný životní cyklus v reálném Kodi.
- Žádná instalace do hlavního profilu, release, tag, merge ani push jako automatický důsledek dokončení.

## 4. Zvážené přístupy

### A. Nativní InfoWall s přejmenovanými sekcemi

Rychlé a technicky ověřené, ale Kodi plugin container neposkytne jednu obrazovku s hero panelem a několika nezávislými vodorovnými řadami. Přeskupení složek by nesplnilo zvolený vizuální cíl. Proto tento přístup zůstává jen fallback, nikoli oznámeným výsledkem.

### B. Vlastní okno uvnitř běžné plugin directory

Předchozí živé důkazy ukázaly `Busy 10138`, nedostupné `onInit` nebo opakované otevření po Back. Starý `RunScript(plugin.video.yawspreloaded,...)` v launcher položce skončil ve `VideoPlayer::OpenInputStream`. Tyto přístupy se neopakují.

### C. Nový samostatný GUI script spouštěný až po dokončení directory — zvoleno

Prázdná root directory se přes současný `ActionRunner` dokončí právě jednou. Až v `post_complete` se spustí lokální, pevně určený `netflix_home.py` přes `RunScript` s absolutní cestou získanou z důvěryhodného addon path, nikoli přes dříve nefunkční addon-ID launcher položku. Script teprve potom vytvoří `WindowXML` se čtyřmi povinnými argumenty a vlastní jednu modální session.

Toto je nová kombinace životního cyklu, nikoli tvrdění, že staré selhání je už vyřešené. Její proveditelnost musí být nejprve prokázána v izolovaném Kodi. Pokud přímé spuštění lokální cesty, jedno Back nebo handoff opět selžou, produkční Netflix-like režim se neimplementuje a zůstane pouze klasický režim. Nebude se přecházet k dalším skrytým launcher trikům, WindowXMLDialog variantám či novým službám.

## 5. Nastavení a kompatibilita vstupů

Nový select `ui_mode` má hodnoty `classic` a `netflix`, default `classic`, s lokalizovanými popisky v češtině, slovenštině a angličtině. Hodnota se čte při novém vstupu do doplňku; změna se projeví při příštím otevření, nikoli překreslením právě otevřeného okna.

- Prázdná root invocation v režimu `netflix` spustí nový režim.
- Existující explicitní nativní akce (`search`, `queue`, `history`, `tmdb_discovery`, `tmdb_watchlist`, playback/download/info/watched atd.) zůstávají nativní pro kompatibilitu bookmarků a script-to-plugin handoffů.
- Neznámé akce zachovají dnešní bezpečné menu chování; samotná neznámá akce neobchází validaci a nespouští novou síťovou práci.
- Staré plugin bookmarky se nepřepisují a žádné nastavení TMDB/Webshare se nemigruje.
- `tmdb_view_defaulted` a jednorázový InfoWall výchozí pohled se používají pouze v klasickém režimu.

## 6. Uživatelský návrh

Základní rozložení je navrženo pro dálkové ovládání a 16:9; přesné rozměry a dostupné control typy ověří Gate 0 a vizuální akceptace.

```text
 YAWsP          Domů  Filmy  Seriály  Můj seznam  Hledat  Fronta  Historie  Nastavení
 ┌──────────────────────────────────────────────────────────────────────────────┐
 │                        BACKDROP FOKUSOVANÉHO TITULU                          │
 │  Název (rok)       ★ hodnocení       Žánr / Žánr                             │
 │  Krátký popis…                                                               │
 │  [ Najít na Webshare ]  [ Trailer / Sezóny ]  [ Další akce ]                 │
 ├──────────────────────────────────────────────────────────────────────────────┤
 │ Můj watchlist                                                        Zobrazit vše │
 │ [poster] [poster] [poster] [poster] [poster] [poster]  →                    │
 ├──────────────────────────────────────────────────────────────────────────────┤
 │ Populární filmy                                                       Zobrazit vše │
 │ [poster] [poster] [poster] [poster] [poster] [poster]  →                    │
 └──────────────────────────────────────────────────────────────────────────────┘
```

Skutečné texty budou lokalizované; diagram není kopií finální grafiky ani důkazem podporovaných Kodi controlů.

### 6.1 Společné chování

- Levá nebo horní navigační lišta obsahuje Domů, Filmy, Seriály, Můj seznam, Hledat, Frontu, Historii a Nastavení. Finální orientaci vybere implementátor podle reálné čitelnosti a focus navigace.
- Fokus posteru aktualizuje hero bez síťového dotazu; všechna potřebná zobrazovaná metadata jsou již součástí normalizované karty.
- Enter otevře primární akci titulu. Detail nabídne původní název, trailer, watched a další existující akce tam, kde dávají smysl.
- Film jde do Webshare hledání s `sort=largest`; seriál otevře sezóny a epizody a teprve epizoda vytvoří existující dotaz `Název SxxEyy`.
- Back vrací z detailu do výsledků, z výsledků do řady/sekce a z Domů zavře vlastní režim. Při zavření se nesmí znovu spustit root invocation ani vytvořit druhá modální session.
- Fokus se pamatuje po sekci a indexu karty během jedné window session. Po watched/obnovení se vybere nejbližší dostupná karta; po smazání poslední karty zůstane použitelná řada nebo navigace.
- O řadě lze otevřit její úplný jednostránkový katalog přes „Zobrazit vše“. Objevit nadále načte nejvýše jednu existující stránku.
- Bez animovaného autoplay, nekonečného karuselu a povinného zvuku. Případné přechody budou krátké a nebudou blokovat navigaci.

### 6.2 Domů a sekce médií

Domovské řady jsou v tomto pořadí, pokud mají obsah nebo užitečný prázdný stav:

1. Můj watchlist — filmy.
2. Můj watchlist — seriály.
3. Populární filmy.
4. Populární seriály.
5. Nejlépe hodnocené filmy.
6. Nejlépe hodnocené seriály.

Stránky Filmy/Seriály použijí příslušný watchlist a dvě veřejné kategorie stejného typu. Můj seznam zobrazí filmový a seriálový watchlist s akcí Obnovit.

- Při startu se okamžitě použijí pouze lokálně dostupné platné watchlist snapshoty a první explicitně načtená veřejná řada.
- Další veřejné řady se načítají nejvýše jednou za window session při jejich prvním zobrazení/fokusu. Fokus posteru nikdy sám nespouští HTTP.
- Chybějící TMDB session vede k jednoduchému připojení/CTA, nikoli k náhradě veřejných dat osobním účtem.
- Cold kompletní watchlist se načte přes existující service až při vstupu do Můj seznam nebo podle jednotného existujícího due/refresh pravidla; Domů nečeká sériově na oba kompletní watchlisty.
- Chybná řada zobrazí lokalizovanou chybu a explicitní Retry; nezabrání navigaci do ostatních řad.
- Watchlist zachovává nastavené řazení a skrytí nevydaných filmů. Snapshot označení **Místní mezipaměť**, ruční refresh a kompletní fallback mají stejný význam jako dnes.
- Trailer/next-episode cache a omezené background submissions použijí stávající koordinaci; vlastní okno neprovádí dávkové nové dotazy pro všechny viditelné posterové karty.

### 6.3 Webshare hledání a soubory

Hledat obsahuje existující historii dotazů, nový dotaz, rychlé nejnovější/největší procházení a odstranění historie. Nový dotaz použije nativní Kodi klávesnici. Výsledky mají kompaktní posterově-neutrální kartu nebo řádek se jménem, velikostí a dostupnou miniaturou; Webshare náhodné video náhledy se nepřevádí na falešná TMDB metadata.

Zachová se stávající normalizace dotazu, porovnání názvů, výchozí kategorie/řazení z nastavení, limit 500, stránkování podle nefiltrovaného `raw_count` a výslovné **Žádné výsledky** pouze pro prázdnou viditelnou stránku. Primární handoff z TMDB používá `sort=largest`.

Karta souboru nabízí:

- **Přehrát** přes stávající `action=play&ident=...&name=...` a jeho bezpečný `setResolvedUrl`;
- **Informace** přes stávající validované file-info načtení a textviewer;
- **Stáhnout** přes stávající `action=download` a jediného `DownloadJobManager` vlastníka;
- **Přidat do fronty** přes existující Webshare queue operaci.

Přehrávání může okno dočasně opustit; stahování/fronta/info je nesmí zavírat. Gate 0 a pozdější živé testy musí prokázat, že se handoff neprovede dvakrát a že po skončení přehrávání nevznikne prázdná nebo duplicitní GUI session.

### 6.4 Fronta, historie a systémové obrazovky

Fronta a Historie využijí stejné zdroje a akce jako klasické obrazovky. Historie zachovává celý obsahový deduplikační klíč, první výskyt a odstranění pomocí skutečných `download_id`, nikoli pouhého `ident`. Zobrazení obnoví data až po potvrzené mutaci a ohlásí skutečný výsledek.

Nastavení otevře oficiální addon settings. Přepínač vzhledu je dostupný i bez TMDB připojení. Nastavení samotné není překreslováno do vlastního XML a nekopíruje credentials do view modelů.

## 7. Datové a modulární hranice

Předpokládané nové ploché moduly (finální názvy pomocných funkcí jsou na implementátorovi):

- `netflix_home.py` — minimální on-demand vstup scriptu; žádná služba ani autostart.
- `yawsp_app/netflix_window.py` — Kodi `WindowXML`, kontrola fokusu, ovládání a jeden close.
- `yawsp_app/netflix_controller.py` — stav obrazovek, řady, explicitní load/retry a navigace bez navrácení do pluginBusy.
- `yawsp_app/netflix_data.py` — read-only mapování existujících normalizovaných dat do karet/hero/detailů a kontraktů pro file/list akce.
- `resources/skins/default/720p/NetflixHome.xml` a pouze nezbytné lokální grafické prostředky.

Implementace nejprve oddělí znovupoužitelné čtení a akce od klasických handlerů, místo kopírování transport logiky:

- Objevit použije `CATALOG_SOURCES`, existující `DiscoveryClient`/service operace, normalizaci a žánry; čtyři cesty zůstávají immutable.
- Watchlist, sezóny a epizody použijí existující `TMDBServiceClient`, `SnapshotScope`, cache readers a stejné identity/Language/generation kontroly.
- Webshare použije `WebshareClient`, `parse_query`, `matches_filename`, `page_offsets`, existující XML mapování a history deduplikaci. Historie hledání se extrahuje jako sdílený bezpečný helper se stejnou složkou a limitem.
- Playback, download a trailer zůstanou v existing plugin actions, aby se nerozdvojili playback headers, download job owner a YouTube validace.
- Nové úzké action routy jsou přípustné pouze tam, kde stávající directory route nedokáže bez dalšího list požadavku provést queue/history mutaci z vlastního okna. Každá musí mít explicitní `CompletionKind.ACTION`, jediný completion a testy; nesmí obsahovat obecné callbacky, tokeny ani absolutní cesty v query.
- Žádný secrets-bearing session, API key, access token, requests session, Kodi objekt ani callable se nepřenáší přes URL, window property, JSON IPC nebo logy.
- Vlastní script má vlastní invocation-local HTTP zdroje a vždy je zavře. TMDB HTTP stále patří pouze native service; parent/script používá read-only cache a typed service client.
- Klasické handlery a nový controller mohou sdílet doménové hodnoty, ale ne Kodi `ListItem`/control objekty.

## 8. Výkon, chyby a životní cyklus

- Žádné nové Python worker vlákno pro TMDB. Pokud vlastní UI potřebuje odloženou práci, použije existující typed service nebo explicitní blokovanou uživatelskou akci; žádné GUI callbacks z cizího vlákna.
- Veřejná kategorie stojí nejvýše jeden list request a nejvýše jeden sdílený genre request podle dnešních pravidel. Watchlist zůstává stránkovaný pouze uvnitř stávající kompletní service operace.
- První vykreslení nečeká na všechny řady. Maximální počet položek v carousel preview je implementační konstanta (návrh 20); „Zobrazit vše“ ukáže kompletní dostupnou jednostránkovou/watchlist sadu.
- Snapshot commit/fallback/identity pravidla nejsou oslabena tím, že jiná obrazovka čte stejná data. UI nikdy samo neukládá TMDB snapshot/metadata.
- Zavření během operace respektuje monitor/abort a existing service teardown. Nedokončená chyba nevytváří falešná data ani negativní cache.
- Root plugin directory má i v Netflix režimu právě jedno `endOfDirectory`. GUI script nemá plugin handle a nesmí volat `endOfDirectory`/`setResolvedUrl` sám.
- Každá explicitní activation otevře nejvýše jedno okno. Rychlé opakované aktivace se v Gate 0 buď prokazatelně serializují, nebo se změna zamítne; nevzniká nový globální singleton/service k obcházení selhání.
- System dialogs/notifications jsou očekávané výjimky z vlastní grafiky; chyby se logují s dnešní sanitizací a bez tokenů/citlivých cest.

## 9. Lokalizace, balíček a dokumentace

Všechny nové texty mají ID v `resource.language.en_gb`, `cs_cz` a `sk_sk`. Názvy TMDB zůstávají v Kodi jazyce přes existující mapper. Překlady nesmí obsahovat pevně vložené credentials nebo HTML-only formátování nepodporované Kodi.

`ROOT_RUNTIME_FILES` se rozšíří pouze o skutečný root `netflix_home.py`; další ploché `yawsp_app/*.py` a `resources/*` již dynamický verifier pokrývá. Testy musí prokázat zařazení GUI scriptu, XML a assetů do ZIP a žádné dočasné screenshot/profil/credentials artefakty.

README se při release přípravě aktualizuje podle projektového checklistu: skutečný režim přepnutí, stav vizuální podpory, funkce, instalace a verze badge/linků musí odpovídat `addon.xml`. Dokud není živě ověřeno, README nebude tvrdit, že vlastní režim funguje.

## 10. Povinné etapy ověření

### Gate 0 — izolovaný důkaz nového spouštění, bez produkční GUI implementace

V dočasném klonu a čerstvém izolovaném Kodi 21.2 profilu se ověří přesná zvolená cesta:

1. Root empty directory dokončí jednou a až potom `post_complete` spustí `RunScript` s bezpečně kódovanou absolutní cestou k lokálnímu testovacímu scriptu.
2. Čtyřargumentový `WindowXML("NetflixHome.xml", addon_path, "default", "720p")` dosáhne `onInit`, zobrazí hero a dvě horizontální posterové řady bez Busy refusal.
3. Left/Right/Up/Down mění fokus i hero; Back jednou zavře jedno okno a neznovuotevře root/okno.
4. Jedna explicitní activation znamená jednu modální session. Dvě oddělené explicitní aktivace se chovají bezpečně včetně rychlého opakování.
5. Testovací filmový výběr přejde do existující plugin search/playback cesty správným způsobem a nezpůsobí druhý handoff.
6. Celé se to ověří na reálných PNG screenshots včetně backdropů, posterů, fokusu a české diakritiky, ne jen v logu.

Jakékoli kritické selhání ukončí tento vlastní přístup. Pak se produkční větev nemění jako by Netflix-like režim existoval a uživateli se oznámí skutečný výsledek.

### Gate 1 — TDD a datová kompatibilita

- Nejprve failing testy pro default/safe settings, staré bookmarky, shared providers, všechny akce, exact completion a focus/state kontrolery.
- Existující klasické testy zůstanou zelené bez úprav očekávání, které by skryly regresi.
- Nové response doubles používají synthetická data; kontrolují bounded request counts, identitu, cache/fallback, žádné secrets a žádné nové vlákno/service writer.
- Python 3.8 gramatika, XML/PO kontroly, plný unittest discover a dynamic archive verifier.

### Gate 2 — izolovaná funkční a vizuální akceptace

Na přesném výsledném commitu se se synthetickým loopback TMDB/Webshare a reálným Kodi ověří:

- Domů se všemi šesti řadami, lazy request counts a independent error/retry;
- chybějící API/session, warm/cold/manual/fallback watchlist, watched refresh, žánry a locale;
- film → Webshare largest search → výsledky → info/download/queue/play;
- seriál → sezóna → epizoda → správný dotaz;
- hledání/historie dotazů/stránkování/prázdná strana;
- fronta přidat/odebrat a historie deduplikace/remove/toqueue;
- Back/focus restoration/repeated activation/playback return/shutdown;
- klasický režim po přepnutí zpět a všechny existující nativní bookmarky.

PNG kontrola zahrnuje prázdné i chybové stavy, dlouhé názvy, chybějící artwork, českou/slovenskou diakritiku, fokus, clipping a čitelný kontrast. Žádné reálné účty ani hlavní profil.

### Gate 3 — kontrola před dokončením

Celá regresní sada, release verifier, `git diff --check`, kontrola inventory a nezávislá kontrola bezpečnosti, životního cyklu, UX a vizuálního výstupu. Green unit testy nenahrazují Gate 2. Bez skutečných důkazů se režim neoznačí za dokončený.

## 11. Rozhodnutí ponechaná implementátorovi

- Finální umístění navigace, přesné rozměry/grid počty a vhodné nativní Kodi control typy po Gate 0.
- Konstanta preview limitu (výchozí návrh 20) podle skutečné plynulosti.
- Drobné rozdělení pure helperů a pojmenování stavů, pokud zůstanou výše uvedené hranice.
- Zda se trailer otevře z hero primárním tlačítkem nebo v detailu, pokud bude stále snadno dostupný.
- Řešení vizuálních empty/error karet, pokud jsou srozumitelné, fokusovatelné a nevytvářejí falešná média.

Naopak spouštěcí model, default classic, rozsah obrazovek, zachování akcí/doménových pravidel, povinné Gates a stop podmínky jsou součást schvalovaného návrhu.
