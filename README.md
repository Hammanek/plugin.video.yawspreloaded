# YAWsP Reloaded

**Webshare v Kodi s přehlednějším vzhledem, filmovými informacemi a vlastním seznamem.**

[![Verze](https://img.shields.io/badge/verze-2.1.0-blue.svg)](https://github.com/Hammanek/plugin.video.yawspreloaded)
[![Licence](https://img.shields.io/badge/licence-AGPL--3.0-green.svg)](LICENSE)

![Nocturne – domovská obrazovka YAWsP Reloaded](docs/screenshots/nocturne-home.png)

*Nový režim Nocturne v nativním Kodi 21.2 s reálnými daty katalogu a watchlistu. Snímek pochází z izolované testovací instalace; nejde o grafický návrh ani sestavený mockup.*

## Co je YAWsP Reloaded?

YAWsP Reloaded je **nezávislý doplněk pro Kodi**, který vychází z původního **[YAWsP od autora cache](https://www.xbmc-kodi.cz/prispevek-yet-another-webshare-plugin)**.

Umožňuje vyhledávat a přehrávat soubory dostupné ve vašem účtu [Webshare](https://webshare.cz), spravovat frontu **Chci si stáhnout** i historii a doplňuje filmové informace a obrázky z [TMDB](https://www.themoviedb.org).

Nejde o samostatnou streamovací službu ani přímý produkt Webshare, TMDB, Kodi nebo Netflixu. Doplněk sám žádný filmový katalog nevlastní; zobrazuje data zvolených služeb a vašeho účtu.

## Proč používat tento fork?

Původní YAWsP nabízel jednoduché Kodi seznamy pro Webshare. Reloaded zachovává jeho základní účel, ale výrazně rozšiřuje práci s katalogem a pohodlí ovládání.

| Oblast | Původní YAWsP | YAWsP Reloaded |
| --- | --- | --- |
| Vzhled | Běžné seznamy Kodi | Tmavý režim **Nocturne** s velkým obrázkem titulu, horizontálními řadami a tvůrčím návrhem ovládání |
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
- **Filmy a seriály:** vyhledání podle názvu, popularity nebo hodnocení.
- **Detail titulu:** popis, žánry, hodnocení, rok vydání, hledání na Webshare a trailer, pokud je dostupný.
- **Moje filmy a Moje seriály:** obsah z TMDB Watchlist, filtrování, ruční řazení a označení jako zhlédnuté. Na úvodní stránce jsou nejnovější položky a přes **zobrazit vše ›** otevřete celou kolekci s vlastním řazením.
- **Sezóny a epizody:** výběr konkrétní epizody bez hledání v dlouhém seznamu souborů.
- **Hledání:** vlastní dotaz na Webshare a přehled nalezených souborů.
- **Fronta a historie:** dostupné z akcí v detailu a navigačních prvků, včetně přidání či odebrání položky.
- **Ovládání dálkou i klávesnicí:** výrazný fokus, čitelná tlačítka, návrat na předchozí výběr a možnost opakovat načtení po chybě.

Při práci na pozadí se obrazovka nesnaží čekat na celý vzdálený katalog. Pokud poskytovatel odpověď nedodá, doplněk zachová použitelný stav a nabídne opakování.

## Co potřebujete

- **Kodi 21.2 Omega** — v této verzi byl nový vzhled skutečně ověřen s Estuary.
- Účet na **[Webshare](https://webshare.cz)** pro vyhledávání a přehrávání souborů.
- **TMDB API klíč** pro obrazový katalog a filmové informace. Pro osobní Watchlist a označování zhlédnutého také účet na TMDB.

Ostatní verze Kodi, skiny, platformy a síťová úložiště nejsou v README prezentována jako ověřená. Instalace Kodi z Microsoft Store může rovněž omezit zápis do chráněného skinu potřebný pro aktivaci vlastní sady písma; dokončená akceptace nového vzhledu právě v této variantě profilu se netvrdí.

## Instalace

### Stabilní vydání

Aktuální stabilní vydání je **[release v2.1.0](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/tag/v2.1.0)**.

1. Stáhněte **[instalační ZIP verze 2.1.0](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/download/v2.1.0/plugin.video.yawspreloaded-2.1.0.zip)** nebo otevřete [nejnovější vydání](https://github.com/Hammanek/plugin.video.yawspreloaded/releases/latest).
2. V Kodi otevřete **Doplňky → Instalovat ze souboru zip**.
3. Vyberte stažený ZIP a potvrďte instalaci.
4. Otevřete nastavení doplňku a vyplňte přihlašovací údaje k Webshare.
5. Pro filmové informace a Watchlist doplňte také TMDB API klíč.

**Důležité:** starší instalační ZIP `v2.1.0` ještě neobsahuje dokončený režim Nocturne. Screenshot a popis výše ukazují současnou vývojovou větev `main`; nový instalační balíček se touto aktualizací README nevydává.

### Připojení TMDB Watchlistu

1. Vytvořte si zdarma API klíč na [themoviedb.org/settings/api](https://www.themoviedb.org/settings/api).
2. V nastavení doplňku vložte **API Key** do sekce **TMDB**.
3. Zvolte **Připojit k TMDB…** a telefonem naskenujte zobrazený QR kód.
4. Autorizaci potvrďte ve svém TMDB účtu.

Váš TMDB klíč a přihlašovací údaje patří do nastavení Kodi, nikdy ne do veřejného issue nebo screenshotu.

## Základní ovládání

1. Otevřete doplněk **YAWsP Reloaded**.
2. Vyberte film nebo seriál šipkami a potvrďte.
3. U filmu zvolte **Najít na Webshare**, u seriálu nejprve sezónu a epizodu.
4. V seznamu vyberte soubor a v jeho detailu spusťte přehrání.
5. Z detailu můžete také upravit frontu, zobrazit informace nebo přidat soubor do stahování.

**Classic režim** najdete v **Nastavení doplňku → Vzhled → Režim rozhraní**.

## Kolik původního kódu zůstalo?

Aktuální projekt má **41 produkčních Python/XML souborů**, zatímco použitý původní zdroj má 5. Velká část dnešního kódu obsluhuje nový vzhled, TMDB, asynchronní načítání, životní cyklus a související opravy.

Přímé řádkové porovnání s poslední verzí v dochovaném zrcadle původního YAWsP našlo:

- **249 shodných řádků z 12 958**, tedy přibližně **1,92 %**;
- porovnávány byly pouze neprázdné a nekomentářové řádky produkčního Pythonu a XML;
- identifikátor doplňku byl před porovnáním sjednocen, opakované řádky byly započítány nejvýše tolikrát, kolikrát se vyskytují v původním zdroji.

**Jde o orientační řádkovou shodu, nikoli přesné právní měření autorství.** Stejnou funkci napsanou jiným způsobem měření nepozná a obvyklé programové příkazy považuje za shodné stejně jako delší původní úseky.

Původní repozitář **[cache-sk/plugin.video.yawsp](https://github.com/cache-sk/plugin.video.yawsp)** už není veřejně dostupný. Pro srovnání byla použita historie zachovaná v **[Tigi-avio/plugin.video.yawsp](https://github.com/Tigi-avio/plugin.video.yawsp)**, konkrétně commit `f1892bb` z 6. 12. 2022. Původ autora a původní odkaz potvrzuje [oznámení na XBMC-Kodi.cz](https://www.xbmc-kodi.cz/prispevek-yet-another-webshare-plugin).

Pro odlišení dvou pohledů: oproti dřívějšímu veřejnému stavu **`Hammanek/main`** vychází **orientační podíl zachování 62,35 %**. Je spočten jako `(12958 − 4879) / 12958`: jmenovatelem je **12 958 neprázdných nekomentářových aktuálních řádků** a odečítají se všechny přidané řádky podle `git diff --numstat`. Kombinace filtrovaného a nefiltrovaného počítání dává srovnávací odhad, nikoli přesnou stopu původu fyzických řádků. Toto druhé číslo **není** podíl kódu původního `cache-sk` repozitáře. Podrobnou metodiku a přesné vstupy uvádí [technický záznam měření](docs/verification/2026-11-29-code-origin.md).

## Podpora a licence

Pro vývojáře jsou podrobnosti o modulech, ověření a historických měřeních v samostatném **[TECHNICAL.md](TECHNICAL.md)**.

- [Nahlásit problém na GitHubu](https://github.com/Hammanek/plugin.video.yawspreloaded/issues)
- [Telegram: @hammanek](https://t.me/hammanek)
- Původní projekt: [cache na XBMC-Kodi.cz](https://www.xbmc-kodi.cz/uzivatel-cache)

Doplněk je šířen pod licencí **[AGPL-3.0](LICENSE)**. Zachovávání původní licence a uvedení původu je součástí tohoto forku. Při hlášení chyby přiložte popis kroků a verzi Kodi, ale neposílejte přihlašovací údaje, tokeny ani soukromé streamovací adresy.

---

**Pro českou a slovenskou Kodi komunitu.**
