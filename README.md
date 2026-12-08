# YAWsP Reloaded

**Webshare v Kodi s přehlednějším vzhledem, filmovými informacemi a vlastním seznamem.**

[![Verze](https://img.shields.io/badge/verze-2.3.3-blue.svg)](https://github.com/Hammanek/plugin.video.yawspreloaded)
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
| Přehrávání | Soubory nalezené na Webshare | Webshare přehrávání i **trailery** přes YouTube |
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
- **Přímá aktivace:** Kliknutí nebo Enter na film otevře rovnou výsledky Webshare bez mezikroku detailu. Samotný fokus pouze zobrazí informace o titulu. **Uložený dotaz** se stejným způsobem znovu vyhledá beze změny textu; seriály nadále vedou přes sezóny a epizody.
- **Detail titulu:** popis, žánry, hodnocení, rok vydání, původní název, označení zhlédnutého a trailer, pokud je dostupný. Popis má nativní automatickou výšku v mezích tří řádků a delší text se posouvá uvnitř textboxu, takže tlačítka a řady zůstávají bez překrývání.
- **Moje filmy a Moje seriály:** obsah z TMDB Watchlist, filtrování, ruční řazení a označení jako zhlédnuté. Na úvodní stránce jsou nejnovější položky a přes **zobrazit vše ›** otevřete celou kolekci s vlastním řazením.
- **Sezóny a epizody:** výběr konkrétní epizody bez hledání v dlouhém seznamu souborů.
- **Výsledky hledání:** jednořádkové seznamy souborů používají celou šířku obsahu. Fokusovaný dlouhý název se posouvá nativně v Kodi a velikost zůstává vpravo. První Enter nebo klik na soubor jej **rovnou přehraje**, bez opakovaného hledání. Po zastavení nebo přirozeném skončení se obnoví původní seznam, řádek a pozice.
- **Fronta a historie:** dostupné z akcí v detailu a navigačních prvků, včetně přidání či odebrání položky.
- **Mřížka a seznam:** katalogové kategorie mají jednu nebo více řad v šesti sloupcích. Osmičková horní navigace zahrnuje Domů, Filmy, Seriály, Můj seznam, Hledat, Frontu, Historii a Nastavení; vše je dostupné šipkami. Šipky, kolečko myši, PageUp/PageDown a viditelný posuvník ovládají společný obsah i seznam souborů. Současný lokální balíček 2.3.3 také převádí nativní `getAmount2()` souřadnici pro drag; tato část má pouze omezený native PASS, zatímco **první klik do trough po dragu zůstává prokázaně nevyřešený FAIL**. Fokus zůstává plně viditelný, včetně akce **Zkusit znovu**.
- **Ovládání dálkou i klávesnicí:** všechny viditelné prvky jsou dostupné šipkami — horní navigace, karty a souborové řádky, **zobrazit vše ›**, **Najít**, stránkování a CTA. Šipka nahoru na první položce obnoví hero a další krok vede do horního menu. Výrazný fokus, kompaktní primární tlačítka s kompletními lokalizovanými popisky, návrat na předchozí výběr a možnost opakovat načtení po chybě. Omezený textbox popisu nemění fokus ani nespouští časované přepočty rozložení ovládacích prvků. Hero a bloky pod ním jsou posunuté nahoru pro volný prostor pod nimi a rámeček sleduje identitu vybrané karty i při posouvání celou mřížkou.
- **Jednotný router dálkového ovládání:** nativní události sdílejí jedna pravidla pro šipky, Enter, Back, PageUp/PageDown a kolečko; směrové vazby horního menu a CTA nemohou zdvojit krok ještě před routerem. Druhotné **Click → SELECT** echo se spotřebuje jednou a neaktivuje cílovou obrazovku; samostatný první Enter na file-row nadále spustí právě jedno přehrání. Korelace používá laditelných **250 ms** s monotonickými hodinami, bez nového časovače. Jakýkoli nezávislý vstup ji okamžitě ukončí.
- **Stabilní fokus a mezistavy:** dokončení čtení zachová novější horní navigaci nebo CTA, obnoví kartu podle identity a při **zobrazit vše ›** drží původní řadu i při opačném dokončení. Loading je inertní. **Zkusit znovu** načte pouze chybnou řadu s původním dotazem, stránkováním, kategorií, řazením či kolekcí. Návrat z **Nastavení** obnoví pouze nedokončená nebo zneplatněná čtení aktuální obrazovky, nikoli nezávisle úspěšné řady. Search ponechá utility dostupné a Back obnoví původní hledání. Ve Frontě souhlasí popisek **Odebrat z fronty** se skutečnou operací a Fronta či Historie se jedním OK nezačnou přehrávat.
- **Návrat po přehrání:** během přehrávání souboru zůstává původní Nocturne obrazovka a její nativní vlastník otevření. Návrat po skončení nebo zastavení přehrávání proto obnoví původní obrazovku s detailem, původní kartu nebo řádek souboru, fokus i svislou pozici bez vytvoření druhého modálního vlastníka. Médium se samo znovu nespustí. Stav se drží pouze v paměti běžícího vstupního skriptu, ne v nastavení ani logu.

Při práci na pozadí se obrazovka nesnaží čekat na celý vzdálený katalog. **Přehrát**, změny fronty/historie a označení zhlédnutého se v Nocturne vyřizují přes omezené operace mimo GUI; duplicitní konfliktní akce se nezasílají podruhé a pozdní výsledek nemůže přehrát jiný výběr ani obnovit již zavřené okno. Pokud poskytovatel odpověď nedodá, doplněk zachová použitelný stav a nabídne opakování.

Vykreslování sdružuje prezentační změny, znovu používá geometrii mřížky a aktualizuje jen změněné nativní sloty. Řešený stream zůstává v jednorázovém paměťovém handoffu mimo obecné výsledky operací, diagnostickou historii a trvalé snímky. Diagnostická historie je omezená, zastaralá čtení se kooperativně ukončují a souběžná dokončení sdílejí GUI notifikaci.

## Co potřebujete

- **Kodi 21.2 Omega** — v této verzi byl nový vzhled skutečně spuštěn a vybrané obrazovky/ovládání byly s Estuary částečně ověřeny; nejde o bezpodmínečný PASS celé matice.
- Účet na **[Webshare](https://webshare.cz)** pro vyhledávání a přehrávání souborů.
- **TMDB API klíč** pro obrazový katalog a filmové informace. Pro osobní Watchlist a označování zhlédnutého také účet na TMDB.

Ostatní verze Kodi, skiny, platformy a síťová úložiště nejsou v README prezentována jako ověřená. Samostatné pokusy Kodi 21.3/Estuary 4.0.0 a Kodi 21.2/Confluence 5.0.9 skončily **INCONCLUSIVE před WindowXML callbackem**, takže nezakládají compatibility PASS ani produktový FAIL. Instalace Kodi z Microsoft Store má chráněný skin v `WindowsApps`. Režim Nocturne proto na této cestě nepokouší o zápis ani aktivaci vlastní sady písma a použije funkční Noto layout; nativní akceptace jednotlivých obrazovek a ovládání v této variantě profilu se i nadále hodnotí samostatně. V izolovaném zapisovatelném Kodi 21.2 se skutečný `NocturneFontScope`, 11 aliasů a `NetflixFontsetHome.xml` aktivovaly, ale pouze Home a media grid mají bounded vizuální PASS; Search/files, detail a media-grid hero fallback zůstávají neověřené.

## Instalace

### Stabilní vydání

Aktuální stabilní vydání je **[release v2.3.3](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/tag/v2.3.3)**.

1. Stáhněte **[instalační ZIP verze 2.3.3](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/download/v2.3.3/plugin.video.yawspreloaded-2.3.3.zip)** nebo otevřete [nejnovější vydání](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/latest).
2. V Kodi otevřete **Doplňky → Instalovat ze souboru zip**.
3. Vyberte stažený ZIP a potvrďte instalaci.
4. Otevřete nastavení doplňku a vyplňte přihlašovací údaje k Webshare.
5. Pro filmové informace a Watchlist doplňte také TMDB API klíč.

**Ověřený aktuální lokální FINAL archiv** `plugin.video.yawspreloaded-2.3.3.zip` byl sestaven z package/source HEAD `f11ff78d80fcb6c61c5b8dda292b0a75610fa42c`: verze **2.3.3**, **301013 bajtů**, **60 members**, SHA-256 **`e517e844f195d6a7a2e6f46209ea33950910a5e866014ccd7c05f6108b9020b9`**. Nezávislá kontrola CRC/bezpečných members a všech 60 bajtů proti package/source HEAD prošla; archiv byl právě jednou nainstalován běžným Kodi GUI a finální instalace má 60/60 shodných runtime bajtů, žádný diagnostic/generated residual a uzavřené procesy. Původní baseline ZIP (`300852` bajtů, SHA-256 `836a8fc03faad94541e19efc5878056de9b47e1c5d4343549472aa8924982121`) je pouze historie a je zachován externě, nikoli aktuální instalační artefakt. Případný pozdější docs-closeout commit mění jen dokumentaci a netvoří ani nemění bajty tohoto FINAL archivu; package/source HEAD zůstává `f11ff78…`. [Verifikační zpráva](docs/verification/2026-12-07-nocturne-remote-router.md) a [comprehensive evidence](docs/verification/2026-12-07-comprehensive-nocturne-evidence.md) uvádějí primární transkripty a přesné meze; samotný ZIP ani instalace není důkazem nativního úspěchu ani fyzické TV akceptace.

**Obsah vydání:** instalační ZIP `v2.3.3` obsahuje dokončený režim Nocturne s vertikální mřížkou, přímou aktivací filmů a uložených dotazů, jednořádkovými výsledky Webshare a návratem na původní prezentaci po přehrání. Řešení souboru přehrávač spustí na původním GUI vlákně a ponechá původní nativní okno-vlastník otevřené; po Stop nebo Ended se tak obnoví původní řádek a vstup bez druhého modálního okna. Zachovává kolekce **Moje filmy** a **Moje seriály**, **zobrazit vše ›**, opětovné spuštění Nocturne po zavření a delší popisy třířádkovým textboxem s nativním posouváním textu a staticky bezpečnými pozicemi ovládání. Router sjednocuje nativní vstupy, potlačuje SELECT echo bez blokování prvního nového Enter na souboru a drží viditelný fokus, CTA, původní Show More řadu i novější uživatelskou navigaci při dokončení čtení. Loading je inertní, retry obnovuje jen chybný zdroj, Nastavení restartuje pouze potřebná čtení, Search zachovává utility a Back kontext a Fronta má popisek shodný s operací. Zachované jsou opravy natural-end restore a Kodi abort, přehrávání a mutace účtu mimo GUI, zápisy jen změněných nativních slotů, omezená retence a kooperativní ukončení zastaralých čtení. Logování chyb TMDB obsahuje bezpečný typ příčiny bez citlivých údajů. Současný lokální balíček 2.3.3 z package/source HEAD `f11ff78…` dále přidává `getAmount2()` převod render-pixel Y na logické souřadnice a dřívější action-100 cache refresh s regresními testy; první native trough klik ale ani po těchto dvou opravách nefunguje, proto se změny nevydávají za vyřešení scrollbaru. Pro novou instalaci používejte ZIP z odkazu `v2.3.3` výše nebo po samostatném schválení publikace archiv připojený k nejnovějšímu vydání; repozitářový pracovní strom sám není instalační ZIP.

**Hranice aktuálního ověření:** předchozí baseline měl `1266` testů a druhá pointer TDD vlna `1275` testů `OK (skipped=3)`; tyto historické výsledky nejsou samy o sobě fresh testem phase-1 commitu. Starší **Nativní akceptace** dlouhých názvů souborů, kolečka, Show More, Search retry, vrstev detail → sezóna → epizoda → soubory, Back a pending/settled návratů z Nastavení proběhla softwarovou myší/klávesnicí v reálném Kodi 21.2 a používala `LOCAL_MEDIA_FIXTURE`; neprokazuje vzdálený provider stream. V nové comprehensive matici skutečný provider resolve/start sice proběhl, ale video nedosáhlo AVStarted/progress/renderingu: real playback i viditelný Stop jsou **BLOCKED/INCONCLUSIVE**, natural Ended **BLOCKED bez native operace**. Wheel/Page/current target a amount2 drag mají bounded PASS, avšak první trough click po dvou reviewed opravách zůstává **FAIL**; CTA a empty-inert navigace jsou **INCONCLUSIVE**. Input.ExecuteAction i Input.Select jsou **BLOCKED před službou/callem**, pouze click-only je supporting PASS a ostatní echo/expiry/cancel jsou INCONCLUSIVE. Skutečné fonty a Home/media grid mají izolovaný bounded PASS, ne však Search/files/detail/hero fallback. Oba alternativní environmenty mají zero WindowXML callbacks a zůstávají INCONCLUSIVE. Z kontrolovaných mutací prošel nativně pouze Home→Movies→Home bez mutace; všechny enqueue/dequeue/history/watched/stale/Settings/playback-return případy jsou NOT_REACHED. Offline validátory a unit testy tyto meze nemění. Hodnota **250 ms** není změřená univerzální hodnota Kodi. **Nativní akceptace** fyzického dálkového ovladače/TV a destruktivních operací nebyla provedena; fyzická TV akceptace čeká na uživatelské ověření podle zcela nezaškrtnutého [manuálního checklistu](docs/verification/2026-12-07-nocturne-manual-tv-checklist.md). Přesné scénáře, primární transkripty/hashes a deferred Minors uvádí [comprehensive evidence](docs/verification/2026-12-07-comprehensive-nocturne-evidence.md) a [ověřovací zpráva routeru](docs/verification/2026-12-07-nocturne-remote-router.md).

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

Aktuální projekt má **45 produkčních Python/XML souborů**, zatímco použitý původní zdroj má 5. Velká část dnešního kódu obsluhuje nový vzhled, TMDB, asynchronní načítání, životní cyklus a související opravy.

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
