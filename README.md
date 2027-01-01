# YAWsP Reloaded

**Webshare v Kodi s přehlednějším vzhledem, filmovými informacemi a vlastním seznamem.**

[![Verze](https://img.shields.io/badge/verze-2.5.4-blue.svg)](https://github.com/Hammanek/plugin.video.yawspreloaded)
[![Licence](https://img.shields.io/badge/licence-AGPL--3.0-green.svg)](LICENSE)

![Nocturne – domovská obrazovka YAWsP Reloaded](docs/screenshots/nocturne-home.png)

*Režim Nocturne v nativním Kodi 21.2 s reálnými daty katalogu a watchlistu. Snímek pochází z izolované testovací instalace; jde o historický vzhled před aktuální vertikální mřížkou, nikoli o grafický návrh ani důkaz nové navigace či návratu z přehrávání.*

## Co je YAWsP Reloaded?

YAWsP Reloaded je **nezávislý doplněk pro Kodi**, který vychází z původního **[YAWsP od autora cache](https://www.xbmc-kodi.cz/prispevek-yet-another-webshare-plugin)**.

Umožňuje vyhledávat a přehrávat soubory dostupné ve vašem účtu [Webshare](https://webshare.cz), spravovat frontu **Chci si stáhnout** i historii a doplňuje filmové informace a obrázky z [TMDB](https://www.themoviedb.org).

Nejde o samostatnou streamovací službu ani přímý produkt Webshare, TMDB, Kodi nebo Netflixu. Doplněk sám žádný filmový katalog nevlastní; zobrazuje data zvolených služeb a vašeho účtu.

## Proč používat tento fork?

Původní YAWsP nabízel jednoduché Kodi seznamy pro Webshare. Reloaded zachovává jeho základní účel, ale výrazně rozšiřuje práci s katalogem a pohodlí ovládání.

| Oblast | Původní YAWsP | YAWsP Reloaded |
| --- | --- | --- |
| Vzhled | Běžné seznamy Kodi | Tmavý režim **Nocturne** s velkým obrázkem titulu, vertikální mřížkou šesti sloupců a tvůrčím návrhem ovládání |
| Filmy a seriály | Především soubory z Webshare | Doplňující názvy, popisy, žánry, hodnocení, obrázky a data epizod z TMDB |
| Přehrávání | Soubory nalezené na Webshare | Webshare přehrávání, vlastní soubory přes **lokální SMB knihovnu** i **trailery** přes YouTube |
| Váš výběr | Historie a fronta Webshare | Navíc **Moje filmy** a **Moje seriály** z TMDB Watchlist, označení jako zhlédnuté a ruční obnovení seznamu |
| Objevování | Vyhledávání převážně podle zadaného názvu | Kategorie populárních a nejlépe hodnocených filmů a seriálů |
| Seriály | Jednotlivé soubory | Přechod přes **seriál → sezónu → epizodu** |
| Ovládání | Základní akce v seznamu | Detail titulu, související akce, pouštění z detailu souboru a zachování výběru při návratu |
| Klasické rozhraní | Ano | Stále dostupné jako volba **Classic** |
| Pokročilá údržba | Původní experimentální Backup DB | Odstraněná Backup DB; historie stahování a skutečné stahování médií zůstávají zachované |

Ne všechno je přepracované od začátku. Pro vyhledávání, přihlášení, frontu, historii, přehrání a stahování fork i nadále využívá stejné služby a část původní logiky, nově rozdělenou do menších celků.

## Co umí nový vzhled Nocturne

- **Domů:** váš watchlist a návrhy filmů a seriálů v přehledných řadách.
- **Filmy a seriály:** pouze katalogové návrhy podle popularity a hodnocení; osobní výběr zůstává v **Můj seznam** a na domovské stránce.
- **Lokální knihovna (SMB):** vlastní filmy a seriály ze zadané síťové cesty v samostatných řadách **Filmy / Seriály**. Doplněk po zpracování vnořených složek doplní dostupné informace a obrázky z TMDB a nabídne **přímé přehrávání** bez hledání na Webshare. Seriály otevřete přes sezónu a epizodu. I nerozpoznaný soubor zůstane dostupný a chybějící obrázek nahradí tmavá karta se zkratkou názvu nebo označením epizody. Síťovou cestu lze vybrat v nativním dialogu pro **procházení sítových umístění**, který nabízí také Síť Windows (SMB). Přihlašovací údaje se zadávají pouze v **Nastavení doplňku → Lokální knihovna**.
- **Přímá aktivace:** Kliknutí nebo Enter na film otevře rovnou výsledky Webshare bez mezikroku detailu. Samotný fokus pouze zobrazí informace o titulu. **Uložený dotaz** se stejným způsobem znovu vyhledá beze změny textu; seriály nadále vedou přes sezóny a epizody.
- **Detail titulu:** popis, žánry, hodnocení, rok vydání, původní název, označení zhlédnutého a trailer, pokud je dostupný. Popis má nativní automatickou výšku v mezích tří řádků a delší text se posouvá uvnitř textboxu, takže tlačítka a řady zůstávají bez překrývání.
- **Moje filmy a Moje seriály:** obsah z TMDB Watchlist, filtrování, ruční řazení a označení jako zhlédnuté. Každý náhled obsahuje samostatně až **23 nejnověji přidaných filmů a 23 nejnověji přidaných seriálů**. Tmavá karta **zobrazit vše ›** následuje hned za posledním titulem, takže náhled má nejvýše čtyři řady po šesti pozicích a celá kolekce s vlastním řazením zůstává dostupná.
- **Sezóny a epizody:** výběr konkrétní epizody bez hledání v dlouhém seznamu souborů.
- **Výsledky hledání:** jednořádkové seznamy souborů používají celou šířku obsahu. Fokusovaný dlouhý název se posouvá nativně v Kodi a velikost zůstává vpravo. První Enter nebo klik na soubor jej **rovnou přehraje**, bez opakovaného hledání. Po zastavení nebo přirozeném skončení se obnoví původní seznam, řádek a pozice.
- **Fronta a historie:** dostupné z akcí v detailu a navigačních prvků, včetně přidání či odebrání položky.
- **Mřížka a seznam:** katalogové kategorie mají jednu nebo více řad v šesti sloupcích. Horní navigace zahrnuje Domů, Filmy, Seriály, Můj seznam, Hledat, Lokální knihovnu, Frontu, Historii a Nastavení; vše je dostupné šipkami. Šipky, kolečko myši, PageUp/PageDown a viditelný posuvník ovládají společný obsah i seznam souborů. Současný zdroj 2.4.1 převádí nativní `getAmount2()` souřadnici pro drag a první klik do trough po dragu váže na jeden receipt interakce. V naměřeném pořadí **click → action** se nepoužije okamžitě stará souřadnice; pozdější akce přečte aktuální Y a provede právě jeden scroll. Opačné pořadí je ošetřeno proti duplicitě a uzavření, nové čtení, změna fokusu nebo nesouvisející vstup nevyřízený receipt zneplatní — bez nového časovače či workeru. Omezený nativní PASS a jeho hranice uvádí [aktuální verifikační matice](docs/verification/2026-12-09-resolve-remaining-nocturne.md). Fokus zůstává plně viditelný, včetně akce **Zkusit znovu**.
- **Ovládání dálkou i klávesnicí:** všechny viditelné prvky jsou dostupné šipkami — horní navigace, karty a souborové řádky, **zobrazit vše ›**, **Najít**, stránkování a CTA. Šipka nahoru na první položce obnoví hero a další krok vede do horního menu. Výrazný fokus, kompaktní primární tlačítka s kompletními lokalizovanými popisky, návrat na předchozí výběr a možnost opakovat načtení po chybě. Omezený textbox popisu nemění fokus ani nespouští časované přepočty rozložení ovládacích prvků. Hero a bloky pod ním jsou posunuté nahoru pro volný prostor pod nimi a rámeček sleduje identitu vybrané karty i při posouvání celou mřížkou. Při skutečném fokusu horní navigace nebo CTA se rámeček karty i souborové řady okamžitě skryje bez nového přepočtu mřížky.
- **Jednotný router dálkového ovládání:** nativní události sdílejí jedna pravidla pro šipky, Enter, Back, PageUp/PageDown a kolečko; směrové vazby horního menu a CTA nemohou zdvojit krok ještě před routerem. Druhotné **Click → SELECT** echo se spotřebuje jednou a neaktivuje cílovou obrazovku; samostatný první Enter na file-row nadále spustí právě jedno přehrání. Korelace používá laditelných **250 ms** s monotonickými hodinami, bez nového časovače. Jakýkoli nezávislý vstup ji okamžitě ukončí.
- **Stabilní fokus a mezistavy:** dokončení čtení zachová novější horní navigaci nebo CTA, obnoví kartu podle identity a při **zobrazit vše ›** drží původní řadu i při opačném dokončení. Loading je inertní. **Zkusit znovu** načte pouze chybnou řadu s původním dotazem, stránkováním, kategorií, řazením či kolekcí. Návrat z **Nastavení** obnoví pouze nedokončená nebo zneplatněná čtení aktuální obrazovky, nikoli nezávisle úspěšné řady. Search ponechá utility dostupné a Back obnoví původní hledání. Ve Frontě souhlasí popisek **Odebrat z fronty** se skutečnou operací a Fronta či Historie se jedním OK nezačnou přehrávat. Utility navigace se během přepnutí obrazovky dočasně neskryje, takže Back z Fronty nebo Historie zachová svou původní položku horního menu bez nežádoucího skoku na Domů.
- **Návrat po přehrání:** během přehrávání souboru zůstává původní Nocturne obrazovka a její nativní vlastník otevření. Návrat po skončení nebo zastavení přehrávání proto obnoví původní obrazovku s detailem, původní kartu nebo řádek souboru, fokus i svislou pozici bez vytvoření druhého modálního vlastníka. Médium se samo znovu nespustí. Stav se drží pouze v paměti běžícího vstupního skriptu, ne v nastavení ani logu.

Při práci na pozadí se obrazovka nesnaží čekat na celý vzdálený katalog. **Přehrát**, změny fronty/historie a označení zhlédnutého se v Nocturne vyřizují přes omezené operace mimo GUI; duplicitní konfliktní akce se nezasílají podruhé a pozdní výsledek nemůže přehrát jiný výběr ani obnovit již zavřené okno. Pokud poskytovatel odpověď nedodá, doplněk zachová použitelný stav a nabídne opakování.

Vykreslování sdružuje prezentační změny, znovu používá geometrii mřížky a aktualizuje jen změněné nativní sloty. Nezměněný hero a navigace se od verze 2.4.4 vyhýbají opakovaným zápisům stejného stavu. Doplňkové filmové informace se přednačítají pouze pro prvních 24 položek každé kategorie, zatímco plné kolekce zůstávají kompletní a další informace se doplňují podle potřeby. U dlouhých seznamů se geometrie počítá jen pro viditelné bloky a jejich bezprostřední preload oblast. Velký obrázek hero využívá existující mezipaměť textur Kodi, takže při opětovném výběru dříve zobrazeného titulu lze použít již uloženou texturu. Řešený stream zůstává v jednorázovém paměťovém handoffu mimo obecné výsledky operací, diagnostickou historii a trvalé snímky. Diagnostická historie je omezená, zastaralá čtení se kooperativně ukončují a souběžná dokončení sdílejí GUI notifikaci.

### Přehrávání Webshare bez VIP předplatného

V **Nocturne** použije ověřený účet s `vip=0` běžné stahování bez hlavičky `Range` do soukromého dočasného souboru v profilu doplňku. Kodi přehraje až existující lokální médium; žádný veřejný překladový HTTP server, falešný VIP stav ani falešné seekování nevzniká. Doplněk odhaduje bezpečnou rezervu z velikosti, bitrate, skutečně naměřené rychlosti a desetivteřinové zásoby. Odhad i procenta se průběžně přepočítávají, GUI zůstává použitelné a umožňuje přípravu zrušit tlačítkem Back. Stahování pokračuje i po spuštění přehrávání.

- Před předáním do přehrávače se kontroluje skutečný obsah a délka souboru. MP4 potřebuje úplné `moov` metadata pro časné spuštění v bezpečném prefixu. AVI může začít po vypočtené bezpečné rezervě s ověřeným úvodem. Pokud formát vyžaduje celý soubor, chybí velikost či bitrate, nebo rezerva dosáhne jeho velikosti, doplněk odmítne free přehrání místo čekání na celý soubor. To zahrnuje MKV i MP4 bez včasných `moov` metadat.
- Stop, přirozený konec, chyba, zrušení či přepnutí operace uzavřou producenta a smažou pouze vlastněné, značkou ověřené cache položky. Neprofilové stahování ani uživatelské soubory se tím nemění.
- Free přenos se **nezrychluje** a neobchází limit účtu. Když nelze bezpečně začít před koncem souboru, zobrazí se „Tento soubor nelze s free účtem přehrát“. Přehrávač se nespustí a dočasná cache se uklidí; neznámá velikost nevede k vymyšleným procentům ani odhadu. Vyžadovaný je režim **Nocturne**, nikoli zvláštní doložka VIP účtu.

Živý test na účtu `vip=0` ověřil **MPEG-4 `Sample.avi`**, spuštění před dokončením stahování, pokračující růst lokálního bufferu během skutečného obrazu a zvuku a obnovení vybraného řádku po Stop a vyčištění cache. Samostatně ověřené MP4 a MKV zobrazily konkrétní odmítnutí bez nativního `OpenFile`, bez dotažení zbytku a s prázdnou cache. Změněná VIP/legacy cesta zůstává zachovaná, ale placený účet ani kontinuální AV1 přehrávání nebyly živě ověřené. Podrobnosti a hranice jsou v [ověřovací zprávě](docs/verification/2026-12-27-free-playback-rejection.md) a technickém přehledu [TECHNICAL.md](TECHNICAL.md).

## Co potřebujete

- **Kodi 21.2 Omega** — jediná verze zahrnutá v aktuální omezené nativní matici. Konkrétní měření používala Windows, Estuary a uvedené veřejné fixtures; nejde o obecný compatibility PASS pro ostatní verze, skiny, zařízení ani fyzickou TV.
- Účet na **[Webshare](https://webshare.cz)** pro vyhledávání a přehrávání souborů.
- **TMDB API klíč** pro obrazový katalog a filmové informace. Pro osobní Watchlist a označování zhlédnutého také účet na TMDB.

Aktuální připravené řádky Kodi 21.3/Estuary 4.0.0 a Kodi 21.2/Confluence 5.0.9 skončily **BLOCKED_ENVIRONMENT_INPUT_UNAVAILABLE ještě před stage 0**: na kontrolovaných vstupních cestách chyběly potřebné oficiální runtime/skin/soubory prostředí. Nejsou to důkazy nekompatibility Windows, Nocturne nebo skinů. Instalace Kodi z Microsoft Store má chráněný skin v `WindowsApps`; režim Nocturne proto na této cestě nepokouší o vlastní sady písma v chráněném skinu a používá Noto fallback větev implementovanou ve zdroji, ale aktuální práce její nativní funkčnost v Classic režimu neověřila. Historická izolovaná měření z 7. prosince prokázala v zapisovatelném Kodi 21.2 skutečný `NocturneFontScope`, 11 aliasů a bounded vizuální PASS pro Home a media grid. Čerstvý pokus z 9. prosince je jiná evidence: GUI operátor selhal před F12 a všech šest obrazovek, Search/files/detail i media-grid fallback jsou **UNVERIFIED_NO_NATIVE_CAPTURES**. Starší vizuální PASS se tím nemění ani nepřenáší na nový běh.

## Instalace

### Veřejné stabilní vydání

Aktuální vydání je **[release v2.5.4](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/tag/v2.5.4)**. Podporuje SMB cesty s vloženými přihlašovacími údaji z nativního Kodi browseru na Androidu, aniž by je používalo v kartách, cache nebo identitách souborů. Horní menu má jednotný nativní padding. Všechny funkce z verze 2.5.2 včetně Webshare, Watchlistu, fronty a historie zůstávají zachované.

1. Stáhněte **[instalační ZIP verze 2.5.4](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/download/v2.5.4/plugin.video.yawspreloaded-2.5.4.zip)** nebo otevřete [nejnovější vydání](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/latest). Při aktualizaci použijte nový ZIP stejným postupem jako při první instalaci.
2. V Kodi otevřete **Doplňky → Instalovat ze souboru zip**.
3. Vyberte stažený ZIP a potvrďte instalaci.
4. Otevřete nastavení doplňku a vyplňte přihlašovací údaje k Webshare.
5. Pro filmové informace a Watchlist doplňte také TMDB API klíč.
6. Pro vlastní soubory otevřete **Nastavení doplňku → Lokální knihovna** a vyberte síťovou cestu SMB v nativním dialogu procházení, například přes **Síť Windows (SMB)**. Cestu lze zadat i ručně, například `\\server\slozka`. U zabezpečeného serveru doplňte uživatelské jméno a heslo pouze do polí v Kodi. Potom zvolte **Lokální knihovna** v horním menu. Pokud jste nastavení otevřeli přímo z lokální knihovny, po jeho zavření se obsah obnoví bez restartu Kodi.

### Historický lokální kandidát 2.3.3 a archiv

Tato historická zdrojová matice před verzí 2.4.0 vychází z produkčního commitu **`6ceddf59573a30f8de6a32eacdf7b4f73b34c9d2`** a následných reviewed dokumentačních commitů. Po jediném skutečném buildu má lokální **`plugin.video.yawspreloaded-2.3.3.zip`** **301608 bajtů**, **60 members** a SHA-256 **`6ab0127289e2816d15cad6512fe4456a7c35a2e4a23292ed75f127a264b39e90`**. Byl nezávisle vytvořen z PACKAGE_SOURCE_HEAD **`d7c2d42f3ce7d8e079a6c28752bfcdcd0973f969`** funkcí `verify_release`, prošel `validate_archive`, kontrolou CRC/safe unique members a všech **60/60 bajtů proti commitnutému zdroji**. Veřejná staging kopie má stejný hash. Jde o **historický lokálně sestavený a ověřený kandidátský archiv 2.3.3**, nikoli o instalační balíček verze 2.4.0. Pro aktuální instalaci platí odkazy výše. Balíček je po nezávislé artifact/disposition review **`COMPLETE_BUILD_ONLY`**. Ordinary Store instalace má konečný verdikt **`BLOCKED_PYWINAUTO_MODULE_NOT_FOUND`**: schválený GUI backend není dostupný, proto se instalátor **neprovedl**. Pokusy/handoffs/Popen/dialogy jsou **0** a installed runtime comparison je **NOT_RUN**. Python `pywin32` import sice prošel, ale **není schváleným ekvivalentním Store backendem** a nic z něj nevyvozujeme. Samotný oficiální `Kodi.exe 21.2` na testovaném stroji existuje; jeho přítomnost neproměňujeme v tvrzení o dostupnosti celého prostředí ani v produktový/instalační FAIL. Neproběhla instalace ani native PASS 60/60. Přesné příkazy, externí předchozí checkpoint, staging cestu a pre-GUI Store metadata uvádí [aktuální verifikační zpráva](docs/verification/2026-12-09-resolve-remaining-nocturne.md).

**Předchozí checkpoint z 7. prosince:** archiv sestavený z package/source HEAD `f11ff78d80fcb6c61c5b8dda292b0a75610fa42c` měl **301013 bajtů**, **60 members** a SHA-256 **`e517e844f195d6a7a2e6f46209ea33950910a5e866014ccd7c05f6108b9020b9`**. Tehdy prošly CRC/safety a 60/60 source kontroly a archiv byl právě jednou nainstalován běžným Kodi GUI s 60/60 shodnými installed-runtime bajty a uzavřenými procesy. **Jde o zachovanou historii, ne o balíček aktuálního zdroje `6ceddf…`; jeho `netflix_window.py` je starší než reviewed source `20ca…`.** Původní baseline ZIP (`300852` bajtů, SHA-256 `836a8fc03faad94541e19efc5878056de9b47e1c5d4343549472aa8924982121`) je rovněž pouze historie. Podrobnosti zůstávají v [původní verifikační zprávě](docs/verification/2026-12-07-nocturne-remote-router.md) a [původní comprehensive evidence](docs/verification/2026-12-07-comprehensive-nocturne-evidence.md). Historický ZIP ani instalace nejsou důkazem nového native úspěchu či fyzické TV akceptace.

**Rozsah verze 2.5.4:** nativní browser na Androidu může do `local_path` uložit **vložené přihlašovací údaje**. Nově se použijí pro SMB spojení, zatímco kořen zdroje, karty, cache a identity souborů zůstávají **bez údajů v cestě**. Samostatná pole Username/Password mají přednost před údaji v URL. Nativní diagnostika od uživatele rozlišila odmítnutí typu `credentials` a umožnila cílenou opravu; samotné Android načtení knihovny touto verzí ještě čeká na potvrzení na zařízení. Horní menu má v obou XML centrované texty a jednotný nativní horizontální offset 8 i u položek s automatickou šířkou; mezery mezi prvky zůstávají stejné jako v 2.5.2. **Rozsah verze 2.5.2:** po zavření nastavení se lokální knihovna znovu načte **bez restartu Kodi**, a to z výzvy k nastavení i z již zobrazeného obsahu nebo jeho obnoveného snapshotu. Opakované zavření nastavení spouští jediný nový scan a staré odpovědi zůstávají zneplatněné. Šipky procházejí horní menu v jeho vizuálním pořadí včetně přechodů mezi Lokální knihovnou a pravými utility položkami. Všechna navigační tlačítka mají v obou definicích skinu **vycentrovaný text** a **jednotné mezery** uvnitř levé i pravé skupiny. Živý běh Kodi 21.2 ověřil opětovné načtení obsahu po návratu z nastavení bez dalšího restartu, postupný focus přes všechna pravá tlačítka i nové zarovnání; alternativní fontset má stejné XML, ale nový vzhled na něm nebyl samostatně živě ověřen. **Rozsah verze 2.5.1:** cesta k lokální SMB knihovně se nově vybírá nativním Kodi dialogem pro **procházení sítových umístění**. Uživatel může přejít přes Síť Windows (SMB), uložené síťové zdroje a lokální disky, případně zadat cestu ručně. Funkce knihovny z verze 2.5.0 zůstávají beze změny. Živý běh ověřil samotné otevření dialogu a nabídku Síť Windows (SMB), nikoli změnu uložené cesty. **Rozsah verze 2.5.0:** nová lokální SMB knihovna v režimu Nocturne načte vlastní filmy a seriály včetně vnořených složek. Nabízí řady **Filmy / Seriály**, dostupné údaje a obrázky TMDB, sezóny a epizody a přímé přehrávání z nastavené síťové cesty bez Webshare fallbacku. Nerozpoznané soubory zůstávají přehratelné; chybějící obrázek zakryje tmavá karta se zkratkou názvu nebo číslem epizody. Ovládání má stejný vzhled fokusu a textové tlačítko **Přehrát**. Přihlašovací údaje se ukládají pouze v nastavení Kodi, ne do karet, snapshotů nebo logů. Windows Kodi 21.2 ověřil reálné čtení SMB knihovny, start filmu i epizody a návrat po Stop; alternativní fontset, přirozený konec přehrávání a záporné autentizační stavy na živém serveru ověřené nejsou. **Rozsah verze 2.4.4:** Nocturne odstraňuje opakované zápisy stejného stavu hero a navigace a přednačítá doplňková metadata pouze pro prvních 24 skutečných položek každé kategorie. Při velkých kolekcích a jednořádkových seznamech souborů zpracovává geometrii pouze pro viditelné bloky, bez změny pozic, ořezání, fokusu nebo lazy načítání. Náhledy i plné kolekce, globální řazení, počet karet, rozlišení obrázků, texturová cache a pravidla free/VIP přehrávání zůstávají zachované. Měření prokázala méně redundantní práce v kontrolovaných desktopových modelech; rychlost, CPU/GPU a odezva na fyzické televizi nebyly měřeny. **Rozsah verze 2.4.3:** Každý samostatný náhled **Moje filmy** a **Moje seriály** ukazuje nejvýše 23 skutečných položek v původním pořadí `created_at.desc`; akční karta **zobrazit vše ›** je 24. pozicí, případně následuje bez vyplňování prázdných míst hned za kratším seznamem. Plné kolekce nadále obsahují všechny tituly a používají zvolené globální řazení. Velký obrázek hero povoluje existující cache Kodi při každé změně obrázku, včetně návratu k dříve zobrazenému titulu. Pravidla free/VIP přehrávání se nemění. **Rozsah verze 2.4.2:** Free Webshare stále používá vypočtenou bezpečnou rezervu s průběžným odhadem a pokračujícím stahováním po startu. Soubor však již nikdy jako fallback nestahuje celý jen proto, aby mohl začít. Při neznámé velikosti či bitrate, MKV, MP4 bez včasných `moov` metadat nebo rezervě rovné celému souboru přípravu ukončí, odstraní vlastněnou cache a oznámí „Tento soubor nelze s free účtem přehrát“. Podporované AVI zůstává progresivní a VIP/legacy cesta je beze změny. **Rozsah verze 2.4.1:** Nocturne používá pro přípravu free přehrávání vypočtenou bezpečnou rezervu z velikosti souboru, bitrate a průběžně měřené rychlosti. Zobrazuje aktualizovaný odhad spuštění a procenta, přípravu lze ukončit tlačítkem Back a stahování po spuštění pokračuje. Živě bylo ověřeno dřívější spuštění AVI i pokračující růst bufferu za skutečného obrazu a zvuku. MP4 čeká na metadata `moov` potřebná k bezpečnému spuštění a bez nich po kompletním stažení skončí chybou; MKV se prozatím stáhne celý. U některých souborů nebo pomalého spojení je proto stále nutné počkat na celý soubor. Primární CTA má tmavé neaktivní pozadí a bílé pouze při fokusu, **Moje filmy** a **Moje seriály** zůstávají oddělené. **Rozsah verze 2.4.0:** Nocturne nově umí u ověřeného free Webshare účtu vytvořit jediný soukromý lokální buffer a přehrát jej v Kodi bez posílání `Range` na vzdálený server. Kapacita účtu se ověří také po novém nebo obnoveném přihlášení; odpověď `file_info` bez opakovaného `ident` je opět použitelná. Přehrávání MP4 s `moov` až na konci může vyžadovat kompletní stažení, protože free rychlost se neobchází. Stop, konec, chyba i zrušení mají idempotentní uvolnění vlastněných cache souborů a zámek producenta se nepřenáší do veřejného handoffu. Kontrola soubor nelze vydávat za dokončené přehrání: živý test použil H.264 `Sample.mp4` (320×240, 1 744 845 bajtů), jedno nativní spuštění, nárůst času přehrávání 0,158 → 3,434 s a `Player.Stop` s obnovením stejného řádku a vyčištěním cache. Účet VIP položka Legacy nebo kontinuální AV1 nebyly nezávisle živě ověřeny. **Rozsah verze 2.3.4:** veřejný instalační ZIP `v2.3.4` obsahuje dokončený režim Nocturne z předchozího vydání a tři cílené opravy ovládání. Rámeček souborové řady je svázaný se skutečným `focus_id` a při vstupu na CTA se rámeček karty i souboru skryje bez znovusestavení mřížky či odebrání nativního fokusu. Horní utility navigace se při resetu obsahu dočasně neschovává, takže se předejde automatickému skoku na Domů a Back z Fronty či Historie obnoví původní položku menu. Živý běh Microsoft Store Kodi 21.2 ověřil skrytí rámečku na CTA i navigaci, zachování *Chci si stáhnout* po Back a obnovení původní karty. Závěrečný tok neměl žádnou novou chybu, traceback ani diagnostickou událost. Testovací sada navíc čeká na skutečný readiness validního worker outcome místo snímku dynamického seznamu workerů, čímž odstraňuje časově závislý falešný FAIL. Bez placeného předplatného Webshare nebylo skutečné přehrání ani načtení informací o souboru ověřeno; vydání o nich proto nečiní žádné nové tvrzení. **Rozsah verze 2.3.3:** veřejný instalační ZIP `v2.3.3` obsahuje dokončený režim Nocturne s vertikální mřížkou, přímou aktivací filmů a uložených dotazů, jednořádkovými výsledky Webshare a návratem na původní prezentaci po přehrání. Řešení souboru přehrávač spustí na původním GUI vlákně a ponechá původní nativní okno-vlastník otevřené; po Stop nebo Ended se tak obnoví původní řádek a vstup bez druhého modálního okna. Zachovává kolekce **Moje filmy** a **Moje seriály**, **zobrazit vše ›**, opětovné spuštění Nocturne po zavření a delší popisy třířádkovým textboxem s nativním posouváním textu a staticky bezpečnými pozicemi ovládání. Router sjednocuje nativní vstupy, potlačuje SELECT echo bez blokování prvního nového Enter na souboru a drží viditelný fokus, CTA, původní Show More řadu i novější uživatelskou navigaci při dokončení čtení. Loading je inertní, retry obnovuje jen chybný zdroj, Nastavení restartuje pouze potřebná čtení, Search zachovává utility a Back kontext a Fronta má popisek shodný s operací. Zachované jsou opravy natural-end restore a Kodi abort, přehrávání a mutace účtu mimo GUI, zápisy jen změněných nativních slotů, omezená retence a kooperativní ukončení zastaralých čtení. Logování chyb TMDB obsahuje bezpečný typ příčiny bez citlivých údajů. Novější zdrojový kandidát `6ceddf…` navíc váže první trough klik na jeden scoped receipt, použije aktuální souřadnici a zabrání duplicitnímu scrollu; jeho bounded native výsledek přesně vymezuje aktuální matice níže. Pro novou instalaci používejte ZIP aktuálního veřejného vydání výše nebo archiv připojený k nejnovějšímu vydání; repozitářový pracovní strom sám není instalační ZIP.

### Historické výsledky původních Tasks 1–8

Tato historická fáze před verzí 2.4.0 je popsána v **[verifikační zprávě Resolve Remaining Nocturne z 9. prosince 2026](docs/verification/2026-12-09-resolve-remaining-nocturne.md)**. Nejde o ověření nové free cesty, upgrade všech dřívějších native verdictů ani o důkaz kompatibility s TV.

| Oblast | Aktuální výsledek | Přesný rozsah |
| --- | --- | --- |
| Task 1 — trough receipt | **SOURCE/UNIT PASS** | Commit `6ceddf…`, source `20ca…`; jedna aktuální souřadnice na interakci, inverse dedupe a invalidace. |
| Task 2 — první trough po dragu | **BOUNDED NATIVE PASS** | Kodi 21.2, Windows, 1920×1080, public fixture, click-before-action: žádný okamžitý stale-scroll, jeden vlastní `384→747`, consume 1/replay 0. Neprokazuje jiné pořadí, DPI, rozlišení ani TV. |
| Task 3 — CTA a empty-inert | **INCONCLUSIVE_SETUP** | CTA narazila na neplatný fokus; final EMPTY zastavil visible-only render gate před šipkami. Není to produktový FAIL ani no-trap PASS. |
| Task 4 — Input přes loopback | **BLOCKED** | Loopback-only konfigurace nebyla bezpečně prokázána; 0 Kodi startů, RPC a aktivací. Offline oracle prošel, native akceptace neproběhla. |
| Task 5 — čerstvý fontscope běh | **INCONCLUSIVE** | Jeden handoff skončil GUI chybou před F12; primární operator error/result/exit jsou `UNRECORDED`. Všech 6 obrazovek je `UNVERIFIED_NO_NATIVE_CAPTURES`, fyzická obnova je COMPLETE. |
| Task 6 — alternativní prostředí | **BLOCKED_ENVIRONMENT_INPUT_UNAVAILABLE** | Offline launcher gates 161/161; oba vybrané řádky skončily před stage 0 kvůli chybějícím oficiálním vstupům na kontrolovaných cestách. |
| Task 7 — syntetické mutace | **OFFLINE PASS / NATIVE BLOCKED** | 12 workflow, 93 checks a 48 negatives offline; 12/12 native případů not run. Pouze dočasné public fixture soubory, žádné reálné účetní mutace. |
| Task 8 — nový reálný provider discriminator | **BLOCKED_NO_NEW_PLAYABLE_ROW** | Bez nového dotazu či čtení soukromého poolu nebyla dostupná jiná neprobed row; 0 play attemptů, Started/AV/video/time/Stop/Ended `NOT_RUN`. |

Historická práce původních Tasks 1–8 neověřila alternativní prostředí, Search/files/detail/font fallback, reálné AV/rendering/Stop/Ended ani native account mutation workflows. Běžné přehrávání zůstává povolené, ale Task 8 žádné nové neprovedl; offline evidence nemůže vyloučit obvyklý player housekeeping Kodi. Fyzická TV/remote akceptace neproběhla, **čeká na uživatelské ověření** a všechna pole [uživatelského manuálního checklistu](docs/verification/2026-12-07-nocturne-manual-tv-checklist.md) zůstávají **nezaškrtnutá**. Starší **Nativní akceptace** dlouhých názvů souborů, kolečka, Show More, Search retry, CTA a navigace detail → sezóna → epizoda → soubory proběhla v Kodi 21.2 s `LOCAL_MEDIA_FIXTURE`, takže neprokazuje vzdálený provider stream. Starší FAIL/PASS výsledky, včetně původního stale trough FAIL a historického Home/media-grid bounded visual PASS, jsou zachovány v reportech z 7. prosince a odděleny od čerstvé evidence; nejsou přepsány ani zaměněny za aktuální běh.

### Připojení TMDB Watchlistu

1. Vytvořte si zdarma API klíč na [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api).
2. V nastavení doplňku vložte **API Key** do sekce **TMDB**.
3. Zvolte **Připojit k TMDB…** a telefonem naskenujte zobrazený QR kód.
4. Autorizaci potvrďte ve svém TMDB účtu.

Váš TMDB klíč a přihlašovací údaje patří do nastavení Kodi, nikdy ne do veřejného issue nebo screenshotu.

## Základní ovládání

1. Otevřete doplněk **YAWsP Reloaded**.
2. Vyberte film nebo seriál šipkami a potvrďte; film se rovnou vyhledá na Webshare, u seriálu pokračujte sezónou a epizodou.
3. V seznamu vyberte soubor a potvrďte; přehrání začne rovnou. Při prvním vstupu po výběru dotazu se nesmí zavolat hledání znovu.
4. Dálkou můžete přecházet i do nabídek fronty, historie, stahování a zobrazení vše; případné selhání řešení streamu ponechá seznam otevřený.

**Classic režim** najdete v **Nastavení doplňku → Vzhled → Režim rozhraní**.

## Kolik původního kódu zůstalo?

Aktuální projekt má **48 produkčních Python/XML souborů**, zatímco použitý původní zdroj má 5. Velká část dnešního kódu obsluhuje nový vzhled, TMDB, asynchronní načítání, životní cyklus a související opravy.

Přímé řádkové porovnání s poslední verzí v dochovaném zrcadle původního YAWsP našlo:

- **249 shodných řádků z 12 964**, tedy přibližně **1,92 %**;
- porovnávány byly pouze neprázdné a nekomentářové řádky produkčního Pythonu a XML;
- identifikátor doplňku byl před porovnáním sjednocen, opakované řádky byly započítány nejvýše tolikrát, kolikrát se vyskytují v původním zdroji.

**Jde o orientační řádkovou shodu, nikoli přesné právní měření autorství.** Stejnou funkci napsanou jiným způsobem měření nepozná a obvyklé programové příkazy považuje za shodné stejně jako delší původní úseky.

Původní repozitář **[cache-sk/plugin.video.yawsp](https://github.com/cache-sk/plugin.video.yawsp)** už není veřejně dostupný. Pro srovnání byla použita historie zachovaná v **[Tigi-avio/plugin.video.yawsp](https://github.com/Tigi-avio/plugin.video.yawsp)**, konkrétně commit `f1892bb` z 6. 12. 2022. Původ autora a původní odkaz potvrzuje [oznámení na XBMC-Kodi.cz](https://www.xbmc-kodi.cz/prispevek-yet-another-webshare-plugin).

Podrobnou metodiku tohoto porovnání a přesné vstupy uvádí [technický záznam měření](docs/verification/2026-11-29-code-origin.md).

## Podpora a licence

Pro vývojáře jsou podrobnosti o modulech, ověření a historických měřeních v samostatném **[TECHNICAL.md](TECHNICAL.md)**.

- [Nahlásit problém na GitHubu](https://github.com/Hammanek/plugin.video.yawspreloaded/issues)
- [Telegram: @hammanek](https://t.me/hammanek)
- Původní projekt: [cache na XBMC-Kodi.cz](https://www.xbmc-kodi.cz/uzivatel-cache)

Doplněk je šířen pod licencí **[AGPL-3.0](LICENSE)**. Zachovávání původní licence a uvedení původu je součástí tohoto forku. Při hlášení chyby přiložte popis kroků a verzi Kodi, ale neposílejte přihlašovací údaje, tokeny ani soukromé streamovací adresy.

---

**Pro českou a slovenskou Kodi komunitu.**
