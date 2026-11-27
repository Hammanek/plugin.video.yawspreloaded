# YAWsP Reloaded (Yet Another Webshare Plugin)

[![Version](https://img.shields.io/badge/verze-2.1.0-blue.svg)](https://github.com/Hammanek/plugin.video.yawspreloaded)
[![License](https://img.shields.io/badge/licence-AGPL--3.0-green.svg)](LICENSE)

Moderní a vylepšený doplněk pro Kodi umožňující sledování obsahu ze služby Webshare. Tento projekt vychází z původního doplňku od "cache" a přináší řadu vylepšení pro lepší uživatelský zážitek.

## ✨ Klíčové funkce

- 🧩 **Modulární architektura 2.1.0** – Webshare, TMDB, download a Kodi UI jsou oddělené komponenty, s jednotným routerem a zachovanými akcemi pro média, frontu, historii i watchlist. Jediná nativní služba drží TMDB HTTP a zápisy s omezeným počtem **32 background + 1 interaktivní rezervace**; běžné ukončení Kodi nečeká na původní miniserializované prefetch vlákna.
- 🧭 **Objevit** – Statický výběr čtyř veřejných TMDB kategorií a běžné nativní řádky InfoWall; výběr pokračuje do hledání Webshare.
- 🎞️ **Volitelný Nocturne / Netflix-like režim** – V nastavení **Vzhled → Režim rozhraní** lze zvolit tmavý vlastní režim s backdrop hero, horizontálními řadami, watchlistem, sezónami, epizodami a vlastním Webshare hledáním, frontou a historií. Výchozí režim zůstává **Classic**; přepnutí se projeví při dalším vstupu do doplňku.
- 🏷️ **Nativní metadata Kodi** – Adaptér `yawsp_app/metadata.py` používá `InfoTagVideo` z `getVideoInfoTag()` a dedikované settery včetně `setFirstAired`. Řádek může obsahovat rok/datování zvlášť od samotného titulku, takže v nativním detailu nedochází k jejich duplicitě. Kodi 19 nemá všechny dedikované settery z Kodi 20, proto adaptér v takovém případě jednou předá celý vstup přes `setInfo("video", info)`. Nešlo o živé ověření běhu na Kodi 19.
- 🔄 **Ruční obnovení watchlistu** – Viditelný řádek **Obnovit** používá explicitní `refresh=1`; kategorie s hodnotou **Místní mezipaměť** označuje data vykreslená z lokálního snapshotu. Po chybě ručního načtení se použije poslední platný snapshot, pokud existuje a stále odpovídá aktuální identitě. Kompletní fallback zůstane použitelně zobrazený místo přechodu na obecné Files a chyba obnovení se ohlásí bez falešného úspěchu vzdáleného načtení; po ručním pokusu nevzniká duplicitní okamžitý background watchlist požadavek.
- 🔎 **Srozumitelné prázdné hledání** – Pokud po kontrole platnosti a porovnání názvů nezůstane žádný zobrazitelný soubor, Webshare ukáže řádek **Žádné výsledky**. Ovládání stránkování se stále odvozuje od nefiltrovaného `raw_count` serveru, takže tato zpráva nepotvrzuje prázdnou celkovou odpověď ani nemaže další stránky.
- 🗑️ **Odstraněná Backup DB** – Zastaralá JSON/textová Backup DB už nemá položku menu, instalaci ani akce `db` a `searchdb`. Staré záložky s těmito akcemi otevřou obyčejné hlavní menu bez autentizace, sítě či čtení databázových souborů. Existující uživatelské soubory `database*.json`, `database*.txt`, adresář `db` a trvalé zálohy se nemažou ani nemigrují. Skutečné stahování médií a jeho historie zůstávají zachované; `DownloadJobKey` přijímá pouze rodinu `media`.
- 📺 **Integrace TMDB** – Watchlist filmů a seriálů z TheMovieDB (náhrada za zpoplatněný Trakt), české názvy, popisy a žánry přímo z TMDB.
- 🔍 **Pokročilé vyhledávání** – Rychlé a přesné vyhledávání přímo v databázi Webshare.
- 🎬 **Trailer systém** – Možnost přehrát trailery před samotným spuštěním filmu.
- ✅ **Správa watchlistu** – Označení jako zhlédnuté přímo z Kodi, položka se zároveň odstraní z TMDB watchlistu.
- 📅 **Další díl u seriálů** – U běžících seriálů se zobrazí číslo a datum příští epizody.
- 🗂️ **Řazení a filtry** – Watchlist lze řadit (abecedně, nově přidané, hodnocení, rok) a skrýt zatím nevydané filmy.
- 🖼️ **InfoWall výchozí pohled** – Watchlist se otevře v přehledném pohledu InfoWall (vlastní volba pohledu se respektuje).
- ⚡ **Chytré vyhledávání z watchlistu** – Klik na film hledá na Webshare seřazené od největších souborů, v menu i vyhledání dle původního (anglického) názvu.
- 🛠️ **Ošetřený TMDB životní cyklus** – Rodičovská invocation nepoužívá vlastní TMDB executor ani HTTP fallback. Jedna nativní služba vlastní metadata a snapshoty, abort vrací typovaný výsledek a nedokončená čekání odchycená `SystemExit` nemění kompletní data. Kontext vyhledávání nabízí původní název, trailer a označení watched; samotný film ani trailer nehrají automaticky.

## 📋 Požadavky

- Kodi **19 (Matrix) a novější** podle runtime rozhraní. Živě ověřená finální implementace je **Kodi 21.2 (Omega), Windows Store x64** s Estuary. Běh na Kodi 19, ARM, Linux/POSIX, SMB/NFS nebo vzdáleném VFS zde není prezentován jako ověřený; více viz [Ověření pro vývojáře](#-ověření-pro-vývojáře).
- Účet na [Webshare](https://webshare.cz)
- Účet na [TMDB](https://www.themoviedb.org) (zdarma) – potřebný pro watchlist

## 🚀 Instalace

1. Stáhněte **[plugin.video.yawspreloaded-2.1.0.zip](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/download/v2.1.0/plugin.video.yawspreloaded-2.1.0.zip)** z [release v2.1.0](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/tag/v2.1.0) (případně použijte [nejnovější release](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/latest)). ZIP nesedávat do `userdata`; stačí jej uložit mimo profil Kodi.
2. V Kodi zvolte **Doplňky** -> **Instalovat ze souboru zip**.
3. Vyhledejte stažený soubor a potvrďte instalaci.
4. V nastavení doplňku vyplňte přihlašovací údaje k Webshare.

### Trvalé zálohy profilu

Dva schválené archivy `yawsp-main-profile-pre35b4e4a.zip` a `yawsp-main-profile-pre2.0.0-manifest.zip` jsou zachované ve Windows Store profilu v trvalém úložišti `Kodi/userdata/backup/plugin.video.yawspreloaded`. Přesné názvy a hodnoty **SHA-256** cílů odpovídají originálům; originály v **Temp** zůstávají odděleně a beze změny. Nevypisuje se obsah archivů, přihlašovací údaje ani jiné tajné hodnoty.

## ⚙️ Nastavení TMDB

1. Na [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api) si zdarma **vyžádejte API klíč** (okamžité schválení).
2. Zkopírujte **API Key** (32 znaků) do nastavení doplňku, sekce **TMDB**.
3. Klikněte **Připojit k TMDB...** a naskenujte telefonem zobrazený **QR kód** – po schválení je vše nastavené (jednorázově).

## 🧭 Objevit a pohledy

Hlavní menu má v této větvi přesné pořadí **Objevit → Vyhledávání → Chci si stáhnout → Historie stahování → Nastavení → TMDB Watchlist**. Objevit otevře obyčejný nativní seznam čtyř složek: populární filmy (`popular_movies` → `/movie/popular`), populární seriály (`popular_shows` → `/tv/popular`), nejlépe hodnocené filmy (`top_rated_movies` → `/movie/top_rated`) a nejlépe hodnocené seriály (`top_rated_shows` → `/tv/top_rated`). Hlavní menu i výběr kategorií jsou statické, tedy bez HTTP požadavků, kontrol nastavení či práce na pozadí; výběr kategorií nespouští žádná zpětná volání pohledu. Čtyři složky se zobrazí pouze při chybějícím klíči `source`; explicitně prázdný, neřetězcový nebo neznámý zdroj skončí místní chybou bez otevření nastavení či sítě. Teprve platná kategorie načte nejvýše jednu stránku a při neprázdném seznamu nejvýše jeden sdílený požadavek na žánry; nepokračuje automaticky dalšími stránkami.

**Veřejný klient** používá skutečnou základní adresu `https://api.themoviedb.org/3`; požadavky zachovávají `api_key` a lokalizaci, ale nikdy neposílají `session_id`. TMDB API klíč zůstává povinný, zatímco osobní účet, session ani watchlist snapshot nejsou potřeba. Veřejná odpověď 401 zachová osobní TMDB identitu. Řádky s artwork, lokalizovaným názvem, rokem, žánry, hodnocením a popisem procházejí stávajícím pomocníkem `apply_video_metadata` a nativním `InfoTag`; prázdná veřejná odpověď přeskočí žánry a použije lokalizaci `30440`. Výsledek otevře běžné hledání Webshare kanonickou URL `plugin://plugin.video.yawspreloaded/?action=search&what=<kódovaný lokalizovaný název>&sort=largest`, bez autoplay, watched změn, account/watchlist požadavků, dávkového dotažování metadat či background prefetch. Volitelná nativní kontextová akce původního názvu používá `Container.Update` na stejnou Webshare trasu, nikoli skript.

Po výběru skutečné kategorie se její výsledek vykreslí jako běžné nativní řádky v pohledu **InfoWall**. Po úspěšném dokončení vybrané kategorie v **Estuary** stávající zpětné volání nastaví výchozí pohled pouze pokud `tmdb_view_defaulted` ještě není `true`; potom provede `Container.SetViewMode(54)` a uloží `true`. Statický výběr kategorií nespouští nastavení pohledu a opakované otevření po nastavení příznaku už nevynucuje pohled 54; pohled ani styl watchlistu se nemění. V případném schváleném nasazení nativní prezentace nevyžaduje reinstalaci kvůli přepnutí způsobu zobrazení.

Historická experimentální prezentace pouze Objevit byla po izolovaných důkazech nepodporovaného chování trvale vyřazena; spolu s ní bylo odstraněno nastavení `discovery_native_wall` a lokalizace `30444`. Historické uložené hodnoty tohoto příznaku jsou neaktivní a nemění nativní chování. Klasický Objevit používá stávající běžný pomocník veřejných metadat a v balíčku nemá `yawsp_app/discovery_window.py`, `yawsp_app/discovery_script.py` ani `DiscoveryWindow.xml`; klasické Objevit neobsahuje žádný samostatný skript. Toto se týká původního zamítnutého Objevit-only návrhu, nikoli níže popsaného samostatně ohraničeného Nocturne režimu.

**Sekvenční veřejné žánry** používají soubor `tmdb_genres.json` v profilu doplňku pouze jako úzké úložiště veřejného mapování ID → lokalizovaný název, nikoli jako mezipaměť seznamů kategorií. Dokument má přesně kořen `{"schema":1,"genres":{...}}` a povolených šest skupin `movie/en-US`, `movie/cs-CZ`, `movie/sk-SK`, `tv/en-US`, `tv/cs-CZ`, `tv/sk-SK`; JSON klíče ID jsou textové kladné celočíselné hodnoty a hodnoty jsou pouze aktuální veřejné názvy žánrů. Neukládá URL, session, účet, token, snapshot ani záznamy médií. Skutečné sekvenční commit semantics jsou `response.close` → validace → save/fsync/close → `os.replace` → nezávislý strict `reload`, a teprve potom pozdější invoker čte mapu; pozdější otevření média/jazyka bez uložené skupiny provede první příslušný genre GET. Platná přítomná prázdná mapa je platný cache hit a formát nemá žádné TTL ani časovou expiraci. Platí, že neznámý, poškozený ani nepodporovaný vstup není přepsán a není považován za důvěryhodný; jiné jazyky zůstávají v původním procesním režimu. Při nedostupném zápisu aktuální invocation použije původní paměťový fallback a pozdější nový owner znovu načte veřejná data. Běžná otevření kategorií dál provádějí běžné síťové volání kategorizovaného seznamu, protože tento sidecar není list cache. Toto úložiště není cross-process transakce ani důkaz OS zámku; neřeší aktivní background shutdown HANG.

## 🎞️ Nocturne / Netflix-like režim

**Stav dodání:** tento režim je nová funkcionalita zdrojové větve. Starší veřejný instalační ZIP `v2.1.0` odkazovaný výše ji **neobsahuje**. Neoznačujte stávající release za Nocturne instalaci; verze, README a instalační archiv se připraví společně až při samostatně schváleném vydání.

Nový alternativní celek rozhraní zapnete v **Nastavení doplňku → Vzhled → Režim rozhraní → Netflix-like** a poté znovu vstoupíte do doplňku. **Classic zůstává výchozí volbou** a všechny stávající nativní routy a záložky zůstávají samostatně dostupné; změna režimu není globální úprava skinu.

Nocturne používá snímky z Objevit a watchlistu ve dvou viditelných širokých řadách. Další kategorie se načtou až při prvním fokusu, nikoli při každém pohybu. Tmavý hero podle fokusované karty zobrazí backdrop, název, rok, žánry, hodnocení, popis, hledání a trailer. Filmy nabídnou hledání se `sort=largest`; seriály pokračují sezónami a epizodami s dotazem `Název SxxEyy`. Detail umožní původní název i watched, který aktualizuje pouze TMDB watchlist a nespustí automatické přehrávání.

**Hledat, Fronta a Historie** vlastní kulaté řady nahrazují jednoduchými kartami souborů bez vymyšlených TMDB metadat. Nativní klávesnice, informace o souboru, nastavení, trailer, download a notifikace zůstávají v jejich existujících systémových rutinách. Přehrání používá stávající `play` completion; stahování je vlastněno stávajícím `DownloadJobManager`. Přidání/odebrání fronty a historie používá stejné Webshare operace jako Classic, včetně `raw_count` stránkování, rekurzivní deduplikace a odstranění podle skutečných `download_id`. Tokeny nejsou přenášeny v URL ani window properties.

Vlastní okno je on-demand `WindowXML` skript po dokončení jediného root directory. Stav `pending → running → exited` potlačí duplicitní reaktivace Kodi a obnovení stále běžícího okna. Nativní služba TMDB zůstává jediným HTTP/cache/snapshot zapisovatelem; Nocturne nepřidává další službu ani GUI worker. Režim je živě ověřovaný v izolovaných profilech **Kodi 21.2 / Estuary** se syntetickými loopback službami. Přesný rozsah aktuálně dokončené akceptace a otevřené limity jsou v [ověřovací zprávě Nocturne](docs/verification/2026-11-26-netflix-native-verification.md); nejde o důkaz podpory Kodi 19, jiných skinů, ARM, Linuxu či reálných vzdálených účtů.

## 🧩 Architektura

| Modul | Odpovědnost |
| --- | --- |
| `main.py` | Vstupní bod doplňku; předává parametry Kodi jednotnému routeru. |
| `service.py` | Oficiální nativní `xbmc.service` vstup; sestavuje úložiště a spouští jediného sériového TMDB konzumenta přímo ve službě, bez aplikačního vlákna. |
| `yawsp.py` | Tenká kompatibilní fasáda bez původní monolitické logiky. |
| `netflix_home.py` | On-demand vstup Nocturne okna, ohraničený životní cyklus a uklizení invocation-local zdrojů. |
| `yawsp_app/netflix_launcher.py` | Opt-in přepínač režimu, pending/running/exited stav a obnovení existujícího okna bez duplicit. |
| `yawsp_app/netflix_bootstrap.py` | Invocation-local kompozice reálného runtime, TMDB service klienta a Webshare operací. |
| `yawsp_app/netflix_window.py` | Nativní Nocturne ovládání, hero, obrazovky, fokus a jednoduché handoffy do existujících plugin akcí. |
| `yawsp_app/netflix_controller.py` | Čistý stav obrazovek, fokusu, Back hierarchie a potlačení duplicitních handoffů. |
| `yawsp_app/netflix_data.py` | Immutable karty a normalizace TMDB, epizod a souborových dat bez Kodi objektů. |
| `yawsp_app/netflix_providers.py` | Lazy Objevit, watchlist, sezóny a Webshare adaptéry; TMDB HTTP a snapshot zůstávají ve službě. |
| `yawsp_app/webshare_operations.py` | Sdílené search/file/queue/history hodnoty, historie dotazů a mutace pro oba režimy. |
| `yawsp_app/runtime.py` | Kontext Kodi, sestavování URL, lokalizace a dokončení akcí. |
| `yawsp_app/webshare.py` | Webshare HTTP, XML validace, autentizace a doménové operace. |
| `yawsp_app/search.py` | Normalizace dotazů, Unicode porovnávání, stránkování a české řazení. |
| `yawsp_app/downloads.py` | Kontrolované streamování a bezpečný přechod přes dočasný soubor. |
| `yawsp_app/json_cache.py` | Defenzivní načítání, TTL záznamy a atomické ukládání cache. |
| `yawsp_app/genre_file_cache.py` | Striktní veřejný reader a sekvenční repozitář schématu 1 pro ID/názvy žánrů; nezmění neznámý vstup a nepřidává TTL. |
| `yawsp_app/watchlist_snapshot.py` | Kompletní snapshoty watchlistu oddělené účtem, médiem a jazykem. |
| `yawsp_app/download_jobs.py` | Omezená fronta stahování médií se skutečnými stavy úloh a typovanými rezervacemi; `DownloadJobKey` je pouze pro `media`. |
| `yawsp_app/metadata.py` | Jednotný adaptér `InfoTagVideo`, validace klíčů a celovstupový `setInfo` fallback pro starší Kodi. |
| `yawsp_app/discovery_ui.py` | Statický čtyřkategoriální výběr, čisté mapování typovaných výsledků katalogů, nativní řádky InfoWall a Webshare handoff Objevit. |
| `yawsp_app/tmdb.py` | TMDB transport a doménové operace, sessionless veřejný klient a cache adaptéry; služba je jejich jediný zapisovatel metadata, rodičovské adaptéry pouze čtou. |
| `yawsp_app/tmdb_service_protocol.py` | Uzavřené typované deskriptory, deduplikační klíče a striktní sanitizované výsledkové dokumenty bez přenosu callbacků či citlivých hodnot; transport zůstává v TMDB klientu. |
| `yawsp_app/tmdb_service_store.py` | Profilově globální OS transakce, nájem služby, rezervace, fronty a waiters, epochové ohrazení, durable continuations a bounded GC výsledků. |
| `yawsp_app/tmdb_service_client.py` | Neblokující rodičovský submit a abort-aware join/read/ACK; žádný parent HTTP fallback ani cache/snapshot zápis pro práci spravovanou službou. |
| `yawsp_app/tmdb_service_worker.py` | Sériový service-owned runner a doménové engines pro metadata, watchlist, identitu, katalogy a detaily; jedna relace na drain cyklus. |
| `yawsp_app/tmdb_youtube.py` | Plně ohraničená validace 11znakového YouTube ID a bezpečná `urlencode` konstrukce `PlayMedia` bez interpolace builtin syntaxe. |
| `yawsp_app/webshare_ui.py` | Prezentace vyhledávání, deduplikované historie, fronty a handoff stahování médií. |
| `yawsp_app/tmdb_ui.py` | Prezentace TMDB autorizace, QR, watchlistu, epizod a trailerů. |
| `yawsp_app/router.py` | Jednotné směrování akcí, adaptéry dokončení a hraniční zpracování chyb. |

`service.py` je jediná Kodi kompozice nativního konzumenta; protokol, store, client a worker neimportují `xbmc*`. **Veškeré mutace TMDB metadata cache, watchlist snapshotů a veřejných žánrů včetně migrací a deferred flushů vykonává pouze tento jeden service writer.** Rodičovské invocation jen čte kompatibilní cache/snapshoty a čeká na typované výsledky; výjimky z tohoto read-only pravidla jsou pouze explicitní TMDB QR/session autentizace a nezávislé Webshare/download operace, nikoli TMDB metadata. Neprázdné legacy trailer ID zůstane čitelné pro okamžité zobrazení, ale read-only parent mu nevytváří falešný svěží timestamp: vždy jej předá service k ověření a až service zapíše migraci. Legacy `None` se nemaže jako negativní cache hit.

## ⚡ Výkon, snapshoty a úlohy na pozadí

Verze **2.1.0** navazuje na modulární architekturu 2.0.0 a přidává nativní ošetření TMDB životního cyklu, použitelný kompletní fallback a úpravu titulků tak, aby Kodi nezdvojovalo rok/datování. Měření níže rozlišuje počty requestů, I/O a souběžných rezervací od tvrzení o latenci.

- **TMDB watchlist:** kompletní snapshot je klíčovaný podle **účtu TMDB, typu média, jazyka a verze schématu**, bez tokenů či přihlašovacích údajů. Warm kompatibilní snapshot se vykreslí lokálně s **nulovými account/watchlist HTTP požadavky**; filtrování a globální řazení stále pracují nad celým seznamem. Data mohou být **dočasně zastaralá**, protože obnova na pozadí se projeví až při **pozdějším otevření** (stale-while-revalidate). Při chybějícím, nekompatibilním nebo poškozeném snapshotu cold cesta znovu načte všechny stránky. Uloží se až po úspěchu a validaci **všech stránek**; při chybě vznikne **žádný částečný snapshot** a předchozí kompletní data zůstanou zachována. Změna identity, autentizace a pravidla watched akcí invalidují pouze příslušný rozsah.
- **Ruční refresh a lokální cache:** řádek **Obnovit** je viditelný i u prázdného watchlistu a otevírá stejnou kategorii s explicitním `refresh=1`. Manuální cesta načte a validuje všechny stránky před uložením. Kategorie **TMDB Watchlist / Místní mezipaměť** vysvětluje, že se právě ukazuje lokální snapshot; po chybě se opět použije poslední platný snapshot, pokud existuje a odpovídá aktuální identitě, a ohlásí se chyba načtení, nikoli částečná nová data. Dokončení manuální cesty nezařazuje duplicitní okamžitý watchlist refresh na pozadí. Běžné teplé otevření si ponechává dříve popsané stale-while-revalidate chování.
- **TMDB metadata:** listování použije jeden read-only průchod cache trailerů a epizod a odesílání se skládá do `post_complete` až po `endOfDirectory`. Nativní service worker ukládá atomicky po nejvýše osmi validovaných změnách (32 změn = nejvýše čtyři flush operace) a úspěšné on-demand výsledky jsou součástí stejné service-owned cesty; chyby se neukládají jako negativní cache. Sériový konzument střídá trailery a seriály, jeden transientní neúspěch dostane jedno krátké deferred retry ve stejné aktivní claim a všechny accepted same-key cally sdílejí jeden job ID, request a výsledek. Profilově globální strop je **32 background + 1 nezávislá interaktivní rezervace**, doplněný bounded backlogy 64/8. Interaktivní join kolizní background práce nepřidává rezervaci a označí ji prioritní; nezávislá interaktivní práce má přednost před dosud nezahájeným backgroundem. Každé otevření předá metadata prvních 50 viditelných řádků, nikoli neomezenou historii.
- **Historie odstraněné Backup DB:** dřívější implementace používala atomický **sidecar** mimo datový adresář s relativním jménem, velikostí a `mtime_ns` každého souboru. Shodná teplá instalace prováděla pouze **O(F)** kontrol metadat a `load()` parsoval **pouze vybraný soubor**. Tyto výsledky popisují odstraněný historický kód, ne současnou funkci; produkce už neobsahuje `BackupDBStore`, `backup_db.py` ani `backup_db_job_key`.
- **Stahování médií:** **přijetí úlohy do fronty není dokončení vzdálené operace ani vzdálený úspěch.** Skutečné získání odkazu, metadat a uspořádání souboru proběhne až ve workeru; duplicitní cíl se odmítne před druhou vzdálenou operací. Původní DB `Container.Refresh` a cold-install event evidence zůstávají pouze historickým měřením odstraněné funkce, nikoli současným chováním médií.
- **Omezený životní cyklus:** produkce už neobsahuje `BackgroundPrefetch` ani TMDB `ThreadPoolExecutor`. `service.py` drží OS nájem a vykonává nejvýše jednu TMDB operaci najednou přímo ve své nativní invocation; parent worker ani executor pro TMDB nevzniká. Service manifest je omezen na 128 jobů a 128 waiterů, 256 KiB manifest, 1 MiB na výsledek a 16 MiB agregátních terminálních výsledků; nepřečtené waiteren-pinované výsledky se GC nevyhazují a 32 nejnovějších unwaited výsledků/tombstonů zůstává bounded. Při stopping se nová práce odmítne a nezahájená práce dostane typovaný abort bez HTTP. Selhání publikace znovu načte autoritativní active+fence záznam: pokud terminál skutečně commitnutý je, nestane se druhý reject; jinak bounded `BACKPRESSURED` uvolní rezervaci i při pinned saturated results. Přetrvávající I/O chyba owner zastaví pro fresh recovery, nikoli nekonečný spin. No-op claim/drain logicky nezměněný manifest nezapisuje. První čtení výsledku vždy autoritativně odliší nonterminal od unknown job/tombstone/expiry. Teprve následné čekání na chybějící výsledek používá bezpečný lstat probe cesty; přítomný kandidát vždy spustí plnou locked validaci a 0.05s abort slicing zůstává. Parent `close()` pouze odpojí vlastní waiter a zavře invocation-local auth/Webshare zdroje, ne service. Aktivní socket se násilně neruší: dokončení je kooperativní, response/session se zavřou při běžném unwindingu a nájem se uvolní ve `finally`. Nezávislý `DownloadJobManager` ponechává jednoho media workera a **nejvýše čtyři** běžící i čekající úlohy; každá přijatá media práce používá a zavře **vlastní HTTP relaci** a jeho `close(wait=False)` zůstává idempotentní.
- **Webshare a historie:** hlavní menu, lokální hledání/historie, zrušení klávesnice a odstranění historie nevyžadují síťovou autentizaci. Skutečné hledání a zařazení do fronty ověří token až při použití a sdílí jej v rámci jedné akce. Historie používá rekurzivní kanonický klíč celého obsahu s O(H) deduplikací, zachovává první výskyt a při odstranění bez platného ID znovu použije již staženou odpověď.
- **TMDB identity:** account ID se uloží až po validované odpovědi a za stále platné session/jazyka. Cold i watched cesty, operace i background worker sdílejí owner lock krátké lokální identity transakce. Zpožděná 401 starého účtu nesmí smazat právě dokončenou novou QR session; explicitní odhlášení a aktuální 401 nadále invalidují identitu podle původního kontraktu. HTTP a retry čekání nejsou pod tímto lockem.
- **Bounded transport a soukromí:** každý TMDB GET/QR/watched response používá `stream=True`, 64 KiB bloky a skutečný strop **1,048,576 bajtů**. Oversized `Content-Length` se odmítne před čtením, chybějící hlavička neochrání překročení přes chunks a UTF-8/JSON dekódování stále končí typed error a `response.close()`. Account-scoped routa se v textu i nested traceback chyb nahrazuje fixním `{redacted}`; veřejné necitlivé cesty zůstávají čitelné. Trailer hit akceptuje pouze přesně 11 znaků `[A-Za-z0-9_-]`, jinak nevznikne negativní cache ani `PlayMedia`. Batch submit používá reversible per-key delta, jeden whole-document candidate copy a jednu finální `_fits()` strukturální kontrolu před autoritativním zápisem; přijaté kolizní siblings a bounded backpressure se nemění.
- **Snapshot I/O:** jedna refresh-state transakce sdílí snapshot, generation a due rozhodnutí. Fresh warm cesta používá **1 JSON load místo 2** a accepted complete save **1 místo 2**; dřívější měření stale UI + worker save **2 místo 5** je historická měřicí evidence před přesunem writeru do služby. Aktuální service drží identity compare-and-set, generation-checked snapshot mutation a manifest continuation v jednom krátkém OS identity kritickém úseku, ale HTTP ani stránkování pod tímto lockem neběží. Generation konflikt odmítne starý zápis a vytvoří/coalescuje forced continuation s nejnovější generation; cizí účet/scope obsah nezmění.
- **Streamování médií:** média používají výchozí bloky **256 KiB**, kontrolované zápisy, dočasné soubory a teprve potom replacement. Produkce nečte celé `response.content`. Atomičnost vzdáleného VFS rename závisí na backendu. Dřívější ZIP evidence popisovala extrakci kontrolující CRC bez druhého `testzip()` průchodu a `json.load()` **jeden JSON dokument** najednou; tato archivní cesta byla spolu s Backup DB odstraněna.

### Naměřené chování a jeho hranice

Offline Windows/CPython benchmarky používaly synthetická data, testovací HTTP/Kodi/VFS dvojníky a tehdejší produkční služby. Časové výsledky uvádějí opakovaný **medián a rozsah minimum–maximum**, nikoli akceptační časový limit. Zachovaná media evidence prokazuje například warm watchlist bez account/watchlist requestů, dvě otevření s původně chybějícím account ID za celkem **3 HTTP místo 4**, čtyři místo 32 cache flushů při 32 úspěších a čtyřikrát méně write callů při 256 KiB místo 64 KiB. Jediný datový JSON read při warm DB `ensure_installed()` + výběru souboru místo 55 a cold/migrační/tamper DB cesty jsou výslovně pouze historická evidence odstraněné Backup DB, nikoli reprodukovatelné tvrzení o aktuálním zdroji. U historie je kanonická varianta při H=1000 rychlejší, ale při H=20/200 je měřeně pomalejší a potřebuje lineární pomocnou alokaci. Media event benchmarky dokazují pořadí handoff → skutečné dokončení, nikoli latenci zařízení. Historické mapování původních PERF-01…PERF-09, včetně stavu `removed` pro DB požadavky, je v `.superpowers/sdd/2026-11-25-performance-remediation/performance-coverage.json`.

Aktuální offline regresní sada pokrývá OS-fenced admission, globální limity, recovery, atomické publikace, cross-instance cache/snapshot zápisy, identitu a stale-401, watched/refresh continuations, skutečné `SystemExit` i same-key deferred retry s nezávislým interaktivním jobem. Negativní mutační kontroly znovu zavádějí historické chyby v dočasné kopii; nejde o důkaz finálního nativního běhu. Nezávislé verdikty ze dne **2026-11-26** jsou: task-scoped **spec compliant / quality Approved**, functional/cache **ACCEPT** (FUNC-01 a CACHE-01), task-quality **Approved**, performance **PERFORMANCE_ADDRESSED** a security/privacy **SEC-01 fixed**, vše po fix round 2; SEC-02/SEC-03/PRIV-01 byly **ADDRESSED** již po fix round 1. Tyto verdikty potvrzují pouze task-scoped offline připravenost, nikoli final artifact ani vizuální akceptaci.

Historický **live smoke v hlavním profilu Kodi 21.2** ověřil verzi 1.3.15 tehdejšího runtime commitu před vydáním 2.0.0: hlavní menu s 6 položkami, 338 výsledků Webshare hledání „Matrix“, 66 filmů TMDB watchlistu včetně warm reopen a skutečné otevření/zrušení klávesnice. Jediné zaznamenané živé prostředí je **Kodi 21.2 (Omega), Windows Store x64**. Tato evidence se netýká aktuální service implementace ani nového Objevit této větve. Samostatná historická matice Objevit pro přesný commit `338b70f` proběhla v čerstvém **izolovaném profilu Kodi 21.2** přes **ActionRunner** a nativní Input: šest položek root, čtyři složky, **4 běžné list requesty** a **1 movie + 1 TV genre GET**, filmové i seriálové `getVideoInfoTag()` readback, Webshare handoff a **Application.Quit** s **exit 0**. Ani tato Input/metadata evidence není externí uživatelsky interaktivní nebo vizuální akceptace.

Původní integrovaná kontrola native lifecycle od `430d02f...` použila tehdejších 32 bajtově shodných runtime souborů a izolované klony **Kodi 21.2 / CPython 3.8.15**, nikoli hlavní profil ani reálné služby. Jde o **syntetické loopback fixtures a nativní plugin/service volání**. Rodiči pouze registrují práci přes reálný `TMDBServiceClient`; sítě patří service vlastníkovi. Parenti a service mají oddělená Python vlákna i session identitu a každá z nich se zavírá vlastní cestou. **Původní daemon/executor se nevyužívá a parent HTTP fallback nevzniká.** Přesná kvantitativní evidence a odkazy na event a machine JSON jsou v `native-verification.json` a `task-9-report.md` v adresáři SDD.

- **Cold start a životní cyklus:** production service publikovala `ready`, běžné statické menu mělo 6 položek a ukončení `Application.Quit` skončilo **0**. Tři čerstvé aktivní 12sekundové běhy **2960, 300, 14408** navíc oddělený owner abort **9776** prokázali request entry → quit před odpovědí → jedno HTTP 200, `SystemExit` bez response objektu, ABORTED místo successful cache, job/session/service cleanup a uvolněný lease bez `waiting on thread`. Owner ve stavu contention měl dva reálné waiters, typed abort dosáhl druhého parenta a nevznikl žádný nový request.
- **Kolize a bounded souběh:** dva nativní invokeri sdíleli jeden job ID, jeden GET a jeden typed výsledek, ale měli dvě registrace a ACKy. Při 40 různých background operacích plus dvě nezávislé interaktivní je maximum **32 background, 1 interactive, 33 total, 1 active**. Zbývající klíče čekaly v bounded backlogu a všechny se povýšily jednou, bylo **40 + 2 GET/terminal párů**, a konečný stav byl **32 retained results + 10 tombstones** s nulou live. Toto je strukturální limit, nikoli latence ani důkaz volného paralelismu.
- **Objevit:** první prázdná kategorie neměla žádný genre request. Všechny čtyři neprázdné použily přesně **4 list + 1 movie genre + 1 TV genre GET**, native `InfoTag` s rokem, žánry, ratingem, Unicode plotem a artworkem a skutečný Webshare handoff do `search`/`largest`. První úspěšný katalog v Estuary vyvolal `Container.SetViewMode(54)` pouze **jednou**; další otevření nic nevynucovalo. Veřejný 401 zavřený provider nepřepsal osobní session, account ani genre/snapshot/source soubory a parent HTTP nevznikl.
- **Cold/warm/manual/failure watchlist:** cold identita vedla k revision 1, generation 0, kompletním stránkám a movie/en-US mapě, warm reopen čte stejný validovaný snapshot bez account/list GET (reload 9→9 HTTP). Manuální `refresh=1` vytvořil plnou revision 2 s generation-check a bez okamžitého duplicitního background refreshu. Chybná pozdější stránka nepřepsala poslední platný snapshot na bajtové úrovni. Prázdný scope je skutečný `complete:true` s `results:[]` a Obnovit zůstal poslední. Epizody mají sezónu/číslo, datum, runtime, artwork a search URL; chybná detail cesta vytvořila **zero** nových trailer/show jobů.
- **Watched mutation a refresh:** po `POST /3/account/42/watchlist` s `media_type:"movie", media_id:7101, watchlist:false` se parent validoval **revision 2/generation 1**, jediná forced continuation byla rezervována před watched terminálem a skončila **revision 3/generation 1**, pouze ID 7102. Potvrzený enum **ACTION**, reálný `ActionResult(handled:true, refresh:true)` a jedno skutečné `xbmc.executebuiltin("Container.Refresh")` s návratem byly zachyceny. Předchozí chyby zůstaly bez refreshu.

Následná oprava admission/teardown waiterů na přesném commitu **`b7dd99862738745162644080cc7295673932de2f`** má nový archiv s **32 soubory** a SHA-256 **`f5f3cbd0912d6aae8dfac776d8d19f91f316488b38fb3cc9f4bdd1fab71fcd0f`** a vlastní čerstvé native důkazy, nikoli zpětně přepsané staré artefakty. Collision rerun **PID 13420** prošel **17/17** kontrol: dva skutečné overlap waiters na různých nativních threadech sdílely jediný target GET/job/terminal, obdržely dva typed výsledky a řádně ACK/close ukončily bez zbylého waiteru. Samostatný aktivní **12sekundový Application.Quit** na **PID 19172** prošel **11/11** kontrol s `SystemExit`, ABORTED, session/service/lease cleanup, exit 0 a nulou waiterů/live jobů. Ostatní výše uvedené native matice zůstávají historickou evidence z `430d02f...` a v této cílené fix vlně se znovu nespustily. Podrobný RED→GREEN a native provenance záznam je v SDD `final-fix-report.md`.

## 📸 Vizuální akceptace 2.1.0

Finální obrazová kontrola proběhla na skutečných nativních snímcích v **Kodi 21.2 (Omega), Windows Store x64 / CPython 3.8.15 a Estuary**, v čerstvých izolovaných profilech a bez hlavního uživatelského profilu. Executor posoudil root, čtyři Objevit složky, fokusované InfoWall a Info dialogy všech čtyř kategorií. Nezávislý reviewer otevřel a ohodnotil **13 vybraných snímků PASS**: root, čtyři složky, dva reprezentativní Info dialogy, cold/warm watchlist, kontextové menu originálního názvu, manuální refresh, fallback **Místní mezipaměť** po chybě druhé stránky, watched pouze se zbylým filmem Beta, epizody i detail Pilot s `24:00`.

Kontrola odhalila a regresně pokryla tři bývalé prezentační chyby: duplicitní rok v InfoTagu filmů, odchod z použitelného lokálního fallbacku na Files a duplicitní datování epizody v nativním detailu. Runtime identita, snapshot/hash vazby, postup `revision 1 → 2 → 3 / generation 0 → 1` u watched, jediný `Container.Refresh` a následná běžná GUI revize 4 jsou zdokumentovány v [ověřovací zprávě](docs/verification/2026-11-26-native-visual-acceptance.md). Čtyři katalogy použily přesně **4 list + 1 movie-genre + 1 TV-genre** requesty. `ActionRunner.succeeded` a `xbmc.executebuiltin` čtení slouží jen k ověření completion; nenahrazují samotné otevření PNG a posouzení textu, focusu či textur.

Fixtures jsou syntetické loopback údaje a artwork je lokální kontrolní PNG, nikoli obrázek UI vytvořený mimo Kodi. Česká a slovenská diakritika je čitelná; stock Estuary v použitém fontu pro testovaný astrální glyph 🐈 zobrazuje prázdné čtverce, i když ho InfoTag uchovává validně. Netvrdíme univerzální podporu všech glyfů, screen readerů, jiných skinů, rozlišení, OS/GPU či nezávislého hardware. Nebylo provedeno skutečné přehrávání, instalace do hlavního profilu, použití reálných účtů, test na Kodi 19/ARM/Linux/POSIX, SMB/NFS/VFS ani power-loss test.

Vizuální PASS tedy není publikace účtů, tajemství nebo generovaného binárního profilu. Tento repozitář neobsahuje profilové credentials, screenshot-fixtures ani odkazy na neveřejné dočasné profily. Tag, push, GitHub release a main-profile nasazení zůstávají samostatnými pozdějšími rozhodnutími.

Kompatibilita **Python 3.8** je kontrolovaná staticky pomocí **AST**/syntaxe a lokální testy běží také na **Python 3.12**; ani jedno nedokazuje spuštění na **Kodi 19**. POSIX adapter má pouze statické testy s doubles: Linux/POSIX flock, NFS/SMB a remote VFS runtime nejsou prokázány. Nebylo provedeno skutečné přehrávání na Kodi 19, ARM ani SMB/NFS a žádné z těchto prostředí se neprezentuje jako úspěšně otestované.

## ✅ Ověření pro vývojáře

Spusťte z kořene repozitáře:

```sh
python -m unittest discover -s tests -v
```

Workflow `.github/workflows/tests.yml` spouští při `push` a `pull_request` pouze čtení repozitáře (`contents: read`) a matici Python **3.8/3.12**. Akce jsou připnuté na `actions/checkout@11bd71901bbe5b1630ceea73d27597364c9af683` a `actions/setup-python@e797f83bcb11b83ae66e0230d6156d7c80228e7c`; nepoužívají tajné údaje ani release/write/upload operace. CI příkazy jsou:

```sh
python -B -m unittest discover -s tests -v
python -B scripts/verify_release.py
```

Verifier lze spustit také lokálně. Dynamicky vybírá runtime soubory sledované v git **HEAD**, takže nepoužívá zastaralý pevně zapsaný počet souborů. Ověřuje verzi a instalační odkazy README, přesný seznam a kořen ZIP, CRC i shodu každého bajtu se zdrojem. Výstup CLI obsahuje pouze `version=`, `runtime_files=` a `sha256=`. Bez explicitního testovacího výstupního adresáře vytvoří dočasný archiv a po kontrole jej odstraní; **neukládá trvalý release archiv ani artefakt**. Výsledky v této dokumentaci pocházejí z lokálních offline příkazů, nikoli z důkazu úspěšného běhu hosted GitHub Actions.

Reprodukovatelné offline benchmarky jsou v `.superpowers/sdd/2026-11-25-performance-remediation/`. Z kořene repozitáře lze spustit (výstupy se ukládají do stejného SDD adresáře):

```sh
python .superpowers/sdd/2026-11-25-performance-remediation/task-1_operation_benchmark.py
python .superpowers/sdd/2026-11-25-performance-remediation/task-2-benchmark.py
python .superpowers/sdd/2026-11-25-performance-remediation/task-3-benchmark.py .superpowers/sdd/2026-11-25-performance-remediation/task-7-metadata-counters.json
python .superpowers/sdd/2026-11-25-performance-remediation/task-5-event-benchmark.py
python .superpowers/sdd/2026-11-25-performance-remediation/task-6-dedup-benchmark.py --output .superpowers/sdd/2026-11-25-performance-remediation/task-7-history.json
python .superpowers/sdd/2026-11-25-performance-remediation/task-6-benchmark.py --output .superpowers/sdd/2026-11-25-performance-remediation/task-7-chunks-current.json
```

Historický `benchmark_backup_db.py` a jeho výstupy zůstávají v SDD evidenci, ale nejsou součástí ověření aktuálního zdroje po odstranění Backup DB.

Testy používají syntetická data a testovací dvojníky pro HTTP i Kodi. Běží offline, bez přístupu k síti a bez přihlašovacích údajů. Samy o sobě nedokazují aktuální chování vzdálených služeb ani hardware. Nebyla provedena živá ověření na ARM, NFS/SMB či vzdáleném VFS. Oddělený hlavní smoke test na Kodi 21.2 doplňuje ověření Webshare, TMDB a UI bez nové QR reautentizace; skutečné stahování filmu ani přehrávání v něm nebyly součástí testu.

## 📝 Changelog

Historie změn je v [GitHub releasesech](https://github.com/Hammanek/plugin.video.yawspreloaded/releases).

## 💬 Kontakt a podpora

Pokud narazíte na chybu nebo máte návrh na vylepšení, můžete mě kontaktovat:

- **Telegram:** [@hammanek](https://t.me/hammanek)
- **GitHub Issues:** [Zde](https://github.com/Hammanek/plugin.video.yawspreloaded/issues)

---
*Vytvořeno s ❤️ pro českou a slovenskou Kodi komunitu.*
