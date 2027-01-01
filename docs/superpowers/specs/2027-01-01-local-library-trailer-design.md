# Lokální knihovna — trailer u filmů a seriálů

## Intent

Uživatel chce v detailu lokálního filmu a seriálu přehrát trailer stejně jako v ostatních Nocturne katalozích. Přímé přehrávání vlastního SMB souboru musí zůstat beze změny.

## Goals

- Přidat stávající textové tlačítko **Trailer** do detailu lokálního filmu a seriálu.
- Pro trailer použít veřejné TMDB ID odpovídající lokální kartě.
- Použít stávající validovaný TMDB → YouTube tok, včetně kontroly YouTube doplňku a chybových hlášení.
- Při chybějící TMDB shodě zobrazit stávající hlášení „Trailer nebyl nalezen“ bez pokusu o Webshare hledání.

## Non-goals a anti-goals

- Nepřidávat Trailer do samostatných sezón nebo epizod; stávající Trailer je určen filmu/seriálu.
- Neměnit identitu souboru, show ID, SMB přehrávání, sezóny, epizody ani mapování přihlašovacích údajů.
- Nevytvářet druhou YouTube nebo Webshare cestu a nepřepisovat přihlašovací URL.
- Nedokladovat existenci traileru bez odpovědi TMDB.

## Approaches

1. **Zvoleno — získat TMDB ID ze stávajícího lokálního katalogu.** `LocalLibraryService` už drží mapování lokální identity na metadata filmu a seriálu. Dohledání veřejného ID umožní v `NetflixProviders` sestavit úplně stejnou trailer akci jako dřív. Malá změna, žádné nové schéma karet ani YouTube kód.
2. **Zamítnuto — přidat TMDB ID do každé `Card`.** Vyžadovalo by rozšíření datového modelu, snapshotů a karet bez přínosu pro stávající lokální katalog.
3. **Zamítnuto — vlastní lokální YouTube handler.** Duplikoval by existující `tmdb_trailer` validaci, hlášení a kontrolu pluginu.

## Implementation boundaries

- `LocalLibraryService.trailer_identity(file_or_show_id)` převede lokální filmovou/show identitu na dvojici `movie|tv` a TMDB ID; neznámá identita nebo soubor bez shody vrátí `None`.
- `NetflixProviders.local_trailer_action(card)` použije tuto identitu ke stejné `tmdb_trailer` URL jako standardní trailer. Neznámá identita vrací `None`.
- `netflix_window` povolí Trailer jen na lokálních obrazovkách pro `movie` a `tvshow`. Hlášení pro chybějící TMDB shodu použije existující lokalizaci 30423; standardní vrstva dál řeší YouTube chyby a dostupnost pluginu.
- Karty a jejich `media_id`/`action` zůstávají beze změny. Lokální metadata, cache a soukromé údaje se nemění.

## Verification

- RED→GREEN převod filmové a show identity, fallback bez shody, odmítnutí cizí identity.
- Sestavení stejné pluginové trailer URL a chování bez ID.
- UI: lokální film i seriál zobrazí Trailer a použije správnou identitu; přímý Play sezóny, epizody a ostatní lokální CTA zůstanou zachované.
- Kontrola stávajícího chybového stavu „Trailer nebyl nalezen“ a standardního YouTube toku bez nového handleru.
- Kompletní offline regrese a živá kontrola UI v Kodi; samotné YouTube spuštění žádat pouze při existujícím traileru a pluginu, jinak hranici zdokumentovat.

## Related approved additions

### Compact right navigation

Cílem uživatele jsou menší prázdné plochy mezi texty pravých položek horního menu, nikoli změna jejich funkce nebo umístění skupiny. Pevné šířky 155/165/100 nahradíme nativní `auto` šířkou současných lokalizovaných tlačítek se zachovaným `textoffsetx=8`. Sdílený navigační layout získá volitelné ukotvení k pravému okraji 1248 a pravou skupinu uspořádá zprava doleva se stejnou mezerou 4 jako levou. Nehádáme šířku podle počtu znaků; neznámý text ponechá současnou nativní šířku. Oba layouty a centrální text zůstávají zachované. Nové testy porovnají šířku, mezeru a pravé ukotvení se stávajícím chováním levé skupiny.

### Standalone CZdab tag při TMDB hledání

Uživatel potřebuje, aby `Clayface CZdab.mkv` hledalo **Clayface**, nikoli `Clayface CZdab`. Čištění lokálního názvu před rozpoznáním roku odstraní samostatný case-insensitive token `CZdab`/`CZdabing` s mezerou, pomlčkou či podtržítkem, nikoli podřetězec uvnitř jiného slova. Skutečný SMB soubor se nepřejmenuje. Nejde o obecný filtr dabingu v obsahu TMDB metadat, který by mohl odlišné skutečné názvy sloučit. Testy pokryjí `Clayface CZdab`, varianty oddělovačů, zachování roku a zachování jiných názvů; služba dostane dotaz bez tagu a stávající lokální karta se zapíše podle TMDB filmu.

## Implementation order

1. Test-first model/tag cleanup a nezávislý převod lokální identity na TMDB trailer identitu.
2. Propojení Trailer CTA a posílení negativních hran bez dopadu na Play.
3. Nativní auto-width pravé navigace a sdílené pravé ukotvení s testy obou layoutů.
4. Review, kompletní offline regrese a živé Kodi ověření ve schváleném rozsahu.
