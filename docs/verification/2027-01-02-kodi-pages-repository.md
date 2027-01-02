# Verifikace Kodi repozitáře na GitHub Pages — 2027-01-02

## Rozsah a identita

- **Cíl:** nativní Kodi repository na `gh-pages` stejného GitHub repozitáře, počáteční distribuce veřejné YAWsP Reloaded 2.5.7.
- **Plugin release:** `v2.5.7` / commit `305c8060314524c2b29e6f35ced6536ff61c7afa`.
- **Distribuční tooling:** `main` / commit `50205af16c90972333c86480341f182cd2d90327`.
- **Pages branch:** `gh-pages` / commit `19b603126f2a85de9d556168daeb8ba45b909fad`.
- **Veřejné úložiště:** https://hammanek.github.io/plugin.video.yawspreloaded/
- Verze pluginu, jeho vydaný tag ani instalační ZIP se prací na repository neměnily.

## Offline validace a review

- Závěrečný kandidát před publikací: **1584 unittestů OK (4 skipped)**; `verify_release`: verze 2.5.7, 70 runtime souborů, SHA-256 `0c5ea454dac2f0bae8f8f6d73f34864f6aae50935ccd430a114c1cd6dca72949`.
- Task 1 prošel nezávislým review a dalším fix kolem: duplicate/ancestor planned destinations končí před jakýmkoli zápisem a CLI povoluje jen stabilní numerický `vX.Y.Z`.
- Task 2 prošel review publikačního oddělení `main` tooling vs. detached tag checkout, poté i opravou job env po hostovaném API 422 (`runner.temp` nepřípustný v job env).
- Celkové offline review před mergi: **READY YES, 0 findings**.
- `main` push na `50205af`: Offline tests workflow `53240160999` prošel v Pythonu **3.8 i 3.12** včetně verifikace release archivu.

## Publikace a veřejný obsah

První API dispatch skončil ještě před jobs na syntaktické chybě v `env`. Po opravě a novém zeleném CI:

- Seed `v2.5.7`, workflow run `53240338666`: **SUCCESS**, všechny kroky včetně tag/ancestry, detached `verify_release`, downloaded asset byte comparison, bootstrap katalogu i non-force push.
- GitHub Pages povolen jako **Deploy from a branch → `gh-pages` / root**, `build_type=legacy`, HTTPS vynucené. Build na `19b603126f2a85de9d556168daeb8ba45b909fad`: **built**.
- Nezávislé stažení sedmi veřejných souborů potvrdilo HTTP 200, `addons.xml` s jedním kořenem `<addons>`, repository 1.0.0 a plugin 2.5.7, správný `<dir>` (info/checksum/datadir), MD5 přesně nad zveřejněnými bajty XML a externí ikony shodné s ikonou v ZIP.
- Veřejný plugin ZIP je **byte-identický** s originálním GitHub release assetem (SHA-256 výše).
- Opakovaný dispatch, workflow run `53240695625`: **SUCCESS** bez změny branch commitu, souborů nebo historie. `gh-pages` zůstal na `19b603…`. Nešlo o prázdný commit ani force-push.

## Živá nativní aktualizace Kodi 21.2

### Záloha a počáteční stav

- Původní instalovaná verze byla **2.5.6**. Před přípravou proběhla lokální kopie runtime a addon dat do `%LOCALAPPDATA%\Temp\opencode\kodi-repository-live-backup-2027-01-02`.
- Ověřovač porovnal bajty kopie proti originálu: **124 runtime/cache souborů a 52 addon_data souborů**; `backup_integrity=True`. Tato čísla nepopisují počet souborů v release archivu.
- Veřejné ZIP 2.5.6 (69 members) a 2.5.7 (70 members) i repository instalační ZIP prošly kontrolou CRC/member struktury.
- Počáteční instalace byla připravena výhradně z veřejného release ZIP 2.5.6; původní runtime kromě zálohy zůstal zachovaný i jako samostatná pojistná kopie. Žádné nastavení, hesla ani tokeny se do zprávy nekopírovaly.

### Co se skutečně stalo

1. Veřejný `repository.yawspreloaded-1.0.0.zip` byl instalován přes nativní **Doplňky → Instalovat ze souboru zip**. Kodi oznámilo instalaci a nainstalovaný manifest potvrdil `repository.yawspreloaded` 1.0.0.
2. Repository se zobrazil v **Install from repository** a veřejný plugin byl vidět v **Doplňky videí** jako **YAWsP Reloaded 2.5.7**. Read-only dotaz na `Addons33.db` potvrdil repo checksum a verzi z katalogu; neobsahoval přihlašovací údaje.
3. `UpdateAddonRepos` samotné místo update obnovilo katalog bez error signatur, ale v této instalaci samo nepřepnulo verzi od počátku ani bez UI vstupu. **Nepočítáme to jako samostatný důkaz automatické aktualizace na pozadí.**
4. Nativní **Install from repository → YAWsP Reloaded repozitář → Doplňky videí → YAWsP Reloaded 2.5.7 → Instalovat** ukázal požadované potvrzení náhrady ručně nainstalované 2.5.6 novější repozitářovou verzí. Potvrzení proběhlo volbou **Ano**.
5. V dalším dialogu **Chcete také odebrat všechna související data (např. nastavení)?** bylo zvoleno **Ne**. Uživatelská data se neměla odstranit a zůstala zachovaná.
6. Výsledný instalovaný manifest je **2.5.7**. Kontrola všech release členů potvrdila **70/70 runtime souborů bajtově shodných** s veřejnou 2.5.7; `mismatch_count=0`.
7. Aktuální `settings.xml` má stejný SHA-256 jako záloha před testem: **settings_preserved=True**. Obrazovka Kodi vybízející k instalaci úložiště i následný zaškrtnutý plugin 2.5.7 byly kontrolovány z nativních PNG snímků.

Tento živý test dokazuje skutečnou nativní aktualizaci veřejné 2.5.6 na 2.5.7 přes tento Pages repozitář, nikoli pouhou instalaci katalogu nebo ruční kopírování nové verze. Konkrétní běh vyžadoval potvrzení nahrazení ručně instalovaného doplňku; není tvrzením, že se všechny budoucí aktualizace provedou bez interakce bez ohledu na Kodi nastavení a původ instalace.

## Hranice a úklid

- Neočekávané dialogy a chyby dočasných testovacích skriptů byly vyšetřeny s okamžitým obnovením/zachováním původních dat. Nebyly označeny jako produkční chyby.
- Plugin ani release se neměnily. V aktuálně zamýšleném finálním stavu je nainstalovaná veřejná 2.5.7 a oficiální repository, nikoli dočasně downgradovaná verze.
- V této fázi nebyl opakován nový TMDB/Webshare playback probe, stahování, Webshare watchlist mutace ani SMB test. Předchozí úspěšný read-only TMDB/Webshare probe používal identickou veřejnou 2.5.7 runtime; nastavení bylo prokazatelně zachované.
- GitHub Actions hlásí neblokující varování o ukončení podpory `actions/checkout` Node 20; nevztahuje se k selhání buildu a nebylo změněno mimo schválený rozsah.
- Dočasná veřejná instalační složka a screenshoty se odstraňují po inspekci mimo Git. Lokální záloha profilu zůstává pouze v uživatelově dočasném úložišti a není součástí repozitáře ani reportu.
