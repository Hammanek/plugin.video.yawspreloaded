# Kodi repository na GitHub Pages — návrh

## Záměr

Uživatel jednou přidá do Kodi oficiální YAWsP repository. Další stabilní vydání YAWsP Reloaded už Kodi najde a nainstaluje podle jeho nastavení automatických aktualizací; ruční instalace ZIP zůstane dostupná.

## Cíle

- Veřejná stránka `https://hammanek.github.io/plugin.video.yawspreloaded/` na větvi `gh-pages` existujícího repozitáře.
- Repository doplněk `repository.yawspreloaded` verze 1.0.0, instalovatelný jednorázově ze ZIP.
- Aktuální `plugin.video.yawspreloaded` 2.5.7 v počátečním katalogu; každá další stabilní publikovaná release se přidá automaticky.
- Viditelná sekce **Automatické aktualizace** v README hned u instalace, s odkazem na repository ZIP, jednorázovým návodem a zachovaným manuálním postupem.
- Stručný český `index.html` se stejným instalačním odkazem pro uživatele, kteří Pages otevřou v prohlížeči.
- Počáteční publikace již vydané 2.5.7 přes `workflow_dispatch` s povinným release tagem; použije přesně stejnou validační a publikační cestu jako budoucí release události.

## Necíle a omezení

- Nezmění se kód, verze ani vydaný ZIP `plugin.video.yawspreloaded` 2.5.7.
- Žádný server, účet Webshare/TMDB, token v katalogu ani automatická instalace bez jednorázového přidání repository a povolení aktualizací v Kodi.
- Draft a prerelease se nepublikují do stabilního katalogu. Starší verze se z Pages nemažou.
- Repository adresář pouze distribuuje již veřejné release assety; nevytváří novou distribuční větev addon kódu.

## Zvolený přístup a odmítnuté alternativy

- **Zvoleno: `gh-pages` v tomto GitHub repozitáři.** Jedna správa release i distribuce, bez nového repozitáře a externí služby.
- **Samostatný `Hammanek/kodi-repo`:** oddělil by distribuci, ale přidal druhý repozitář a workflow bez praktického přínosu pro jeden addon.
- **Vlastní kontrola GitHub API v addonu:** byla by nová produkční logika místo nativního Kodi update mechanismu; nepoužijeme ji.

## Struktura Pages

```text
addons.xml
addons.xml.md5
index.html
repository.yawspreloaded/
    repository.yawspreloaded-1.0.0.zip
    resources/icon.png
plugin.video.yawspreloaded/
    plugin.video.yawspreloaded-2.5.7.zip
    resources/icon.png
```

`addons.xml` obsahuje jediný kořen `<addons>` s manifestem repository i všech zachovaných verzi pluginu. `addons.xml.md5` je standardní kontrolní součet a indikátor změny katalogu, nikoli důkaz pravosti. Repository manifest používá pro Kodi 21 `<extension point="xbmc.addon.repository"><dir>…</dir></extension>`; uvnitř je nekomprimovaný `addons.xml`, `addons.xml.md5` a `datadir zip="true"` na stejném HTTPS původu. Všechny cesty deklarované v `<assets>` existují také vedle ZIP pod `datadir/<addon-id>/`, jak vyžaduje Kodi; publikují se jen validované regulární deklarované soubory.

## Generátor a ověření

- Nový stdlib generátor vezme existující Pages strom, ověří CRC, jediný bezpečný kořen a `addon.xml` v každém ZIP a znovu vytvoří katalog a MD5.
- Odmítne necestující ZIP členy, symlink/neregulární položky, nesouhlas addon ID nebo verze s názvem archivu a chybějící články.
- Každý plugin release musí mít přesně jeden očekovaný asset. Resolve a peel release tagu určí immutable commit; tag musí být `v` + verze z addon.xml, nikoli libovolný lidský release titulek. Commit musí být předkem čerstvě načteného `origin/main`.
- Vydaný plugin asset se před publikací porovná s reprodukovatelným výstupem `verify_release` v čistém detached checkoutu přesně tohoto tag commitu, nikdy s pozdějším `main`. Kontroluje se byte/hash shoda archivu, CRC, manifest ID/version, tag, asset filename i Pages filename.
- Všechna rozhodnutí a validace pokryjí izolované testy s dočasnými ZIP/BOM/unicode případy; žádné nové závislosti.
- Při selhání validace se `gh-pages` nezmění.

## Release automatizace

- Nový workflow reaguje na `release: published`, vyřadí prerelease a použije jednu serializovanou `pages-publish` frontu bez rušení běžících publikací. `workflow_dispatch` s povinným tagem spustí stejnou cestu pro prvotní seed 2.5.7 i kontrolované opakování.
- Počáteční setup povolí **Settings → Pages → Deploy from a branch → `gh-pages` / root** (ekvivalentní oficiální API lze použít při implementaci). Branch deployment potřebuje jen `contents: write`, ne Pages/OIDC deployment permissions.
- Povolení bude minimální potřebné pro čtení release a zápis `gh-pages`; použijí se pouze existující pinnuté `actions/checkout` a `actions/setup-python`, bez nové akce nebo credentials v souborech.
- Workflow obnoví dosavadní `gh-pages`, přidá právě vydaný ZIP, ověří origin a asset, spustí generátor a testy změněných částí a atomicky commitne celý vylepšený katalog zpět do `gh-pages`.
- Publikace je serializovaná, append-only/non-force a idempotentní. Opakovaný stejný asset se přeskočí; již existující Pages soubor s jinými bajty validation odmítne, místo přepsání historické distribuce.
- Po pushi převezme běžný GitHub Pages branch deployment; žádné smazání starých verzí ani přepis cizího obsahu.

## Uživatelská dokumentace

README a `index.html` ukážou:

1. stažení `https://hammanek.github.io/plugin.video.yawspreloaded/repository.yawspreloaded/repository.yawspreloaded-1.0.0.zip`,
2. **Doplňky → Instalovat ze souboru zip** v Kodi,
3. povolení automatických aktualizací v Kodi,
4. poznámku, že první instalace doplňku z release ZIP a ruční aktualizace nadále fungují.

## Akceptace

- Izolované testy generátoru a existující plná regrese v Pythonu 3.8/3.12.
- Vytvořený `gh-pages`, povolený Pages branch deployment a veřejné odpovědi katalogu, MD5 i ZIP s kontrolou sha256 proti release assetu.
- Zálohovaná izolovaná kontrola v Kodi 21.2 s veřejným pluginem 2.5.6, repository a refresh/update přes nativní Kodi mechanismus musí skončit skutečně nainstalovanou 2.5.7. Samotná instalace repository a načtení katalogu nestačí; zkušební nová verze pluginu se nepublikuje.
- Po publikaci čistý pracovní strom, README s funkčním odkazem a žádné secrets v logu/reportech.
