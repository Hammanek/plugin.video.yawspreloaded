# Nocturne — native and exact-archive acceptance

**Predmet:** opt-in Nocturne UI nad celým doplňkem. **Výsledek v definiční matici: PASS – 271/271 kontrol, 0 FAIL.** Klasický režim zůstává dostupný a výchozí. Nešlo o tag, merge, push ani vydání.

## Přesná identita zdroje a archivu

- Commit: **`6c43e61ba48654a29de72cbde6c7681d38b666aa`**.
- ZIP: `plugin.video.yawspreloaded-2.1.0.zip`, vytvořený `scripts/verify_release.py` v samostatném adresáři každého runu.
- ZIP SHA-256: **`bd23dc71afedab22f95e3d0b7459237dd8aab5baf253f6d2f07d5055e2dab19c`**.
- Ověřeno **49** runtime souborů. Před spuštěním každé samostatné matice bylo znovu porovnáno SHA každého produkčního souboru ZIP s jeho umístěním v profilu.
- `addon.xml`, `main.py`, `netflix_home.py` a `service.py` mají vlastní původní kopie `production_*` pro explicitní bajtovou kontrolu. Instrumentační wrappery jsou pouze vedlejší ověřovací soubory; nejsou součástí runtime archivu a nemění původní produkční bajty.
- V HTML prohlížečovém mockupu vybrané vlastní rozložení je překresleno v nativním 1280×720 `NetflixHome.xml`; není vložen screenshot ani HTML mockup.

## Prostředí a hranice izolace

- Reálný Kodi **21.2 (Omega), Windows Store x64, CPython 3.8.15, Estuary**.
- Vždy nový `portable_data` profil za účelem ověření. Hlavní profil ani reálný uživatelský account nebyly použity.
- TMDB a Webshare jsou syntetická loopback prostředí. UID `42` a token jsou pouze testovací. Tajné hodnoty se nevypisují do URL, window properties, machine-readable evidence, logů ani repozitáře.
- `requests.Session.request`, vstupy service a image normalizery byly ověřeny proti loopbacku. Všechny akceptované běhy explicitně zkontrolovaly, že Kodi log neobsahuje `image.tmdb.org`, `api.themoviedb.org` ani `webshare.cz/api`.
- Vizuální důkazy jsou skutečné pixely foreground Kodi okna, ne mockup/prohlížeč. Starší snímky s Chrome se nepoužívají. Capture selže, pokud `GetForegroundWindow()` neodpovídá vlastněnému Kodi HWND.

Evidence je v `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-final\runs\<run-id>`: původní ZIP, machine-readable summary, probe a fixture event streams, Kodi log a PNGs. Cesty jsou ověřovací artefakty, nikoli in-repo linky. Vybrané probírané snímky jsou `final-07/final-01-home.png`, `final-07/final-02-all-rails.png`, `final-series-06/series-03-episodes.png`, `final-unicode-01/long-unicode-missing-art.png`, `final-webshare-04/ws-02-results.png`, `final-bookmark-01/classic-bookmark.png` a `final-focus-01/action-focus-trailer.png`.

## Kompletní akceptovaná matice

| Run | PASS | Co dokazuje |
| --- | ---: | --- |
| `final-08` | 18/18 | Přesná instalace, šest řad, čtyři lazy TMDB kategorie, backdrop a **running restore jediného existujícího okna**. |
| `final-series-06` | 22/22 | Seriál → sezóny → epizody → canonical `S01E04`; Back episodes→seasons a custom results→plná Home. |
| `final-webshare-04` | 27/27 | Keyboard/search/results, raw-count stránkování, info, download-folder validace, queue add/remove, history add-to-queue/remove podle `download_id`, jeden play handoff a `file_link`. |
| `final-cold-01` | 16/16 | Cold snapshot/paginované kompletní osobní načtení a ruční refresh. |
| `final-fallback-01` | 16/16 | Chyba druhé stránky a použitelný kompletní lokální snapshot místo falešného prázdného stavu. |
| `final-error-01` | 17/17 | Public error a explicitní retry s novým dedup generation, fyzické `503 → 200 → movie detail`. |
| `final-unicode-01` | 17/17 | Dlouhá česká diakritika a chybějící poster/backdrop s použitelným fokusem/fallbackem. |
| `final-missing-api-02` | 18/18 | Bez TMDB API klíče: lokální CTA a **0 HTTP požadavků**. |
| `final-missing-session-01` | 18/18 | Chybějící osobní session neskrývá veřejnou Objevit obsah. |
| `final-empty-01` | 17/17 | Explicitní prázdné stavy bez deklarace falešného erroru. |
| `final-classic-01` | 17/17 | Classic se po přepnutí nezmění v Nocturne a zůstane funkční root se šesti položkami. |
| `final-trailer-01` | 18/18 | Stávající trailer owner, bez duplicitního handoffu/close; custom original-title search. |
| `final-bookmark-01` | 16/16 | Explicitní nativní Webshare routa obchází Nocturne root i při opt-in nastavení a používá Classic. |
| `final-stale-01` | 17/17 | Zpožděná stará Aktivace se ukončí bez GUI a bez přepsání running stavu náhradní aktivity. |
| `final-focus-01` | 17/17 | Left/Right mezi dvěma viditelnými akcemi skutečně přeskakuje skryté kontroly. |
| **Celkem** | **271/271** | **0 FAIL, 0 neoznačených deklarovaných matricových kontrol, 24 nativních PNG snímků; všechny procesy exit 0.** |

Kontrola pokrývá watched, warm/preview data, ruční refresh, kompletní fallback, detaily, canonical search, raw-count visible-empty/pagination, real accepted/failed outcomes loopback ownerů, reentrantní GUI handoffy a Classic kompatibilitu. U transportního fake media není tvrděno skutečné přehrání reálného filmu; důkazem je vlastnictví `play` completion a syntetická `file_link` cesta plus její návratová struktura. Offline pending-TTL/constructor boundaries jsou pokryty unit regresími; finální stale fence a running restore jsou v reálném Kodi.

## Vizuální posouzení Nocturne

Vlastní XML má tmavý backdrop s left/bottom scrimem, horní kompaktní navigaci, čitelný hero, bílé primární tlačítko s černým textem, sekundární akce a dvě horizontální řady `192×120` karet s názvy uvnitř a červeným fokusovým rámem. Skutečně schválený Nocturne mockup používá šest landscape karet; config nebyl přepracován na jiný portrait grid. Postery a jejich artwork selectors používají existující TMDB metadata, bez falešných file/TMDB entit.

Byly zohledněny také prázdné a konfigurační stavy, chybějící artwork, diakritika a souborově neutrální karty. Šesticiferné textové barvy mají explicitní alpha. `font36_title` je skutečně instalován v cílovém Font.xml. A pseudo-failure z nedokončeného lazy renderu se nepočítá za vizuální PASS: poslední rail PNG čeká na `Synthetic Show 401`.

## Offline kontroly

- `python -B -m unittest discover -s tests -v` — **701/701 PASS, 3 skipped** (`task-8-offline-final.log` ve workspacu).
- Python 3.8 AST — **33 runtime souborů**, bez syntax error.
- `git diff --check` — PASS.
- `python -B scripts/verify_release.py` — STEJNÝ **49-file archiv a výše uvedený SHA**.
- Nezávislý reviewer původně označil C1/I1–I5. One fix pass řešil activation fence, Back, fokus, exception boundary, Specials 0 i nearest focus. Native retry, stale fence, focus i celá matice jsou uvedeny výše.

## Explicitní limity

Matice **není tvrzením o chování reálných vzdálených účtů, reálném filmovém přehrávání/skutečných stahováních, Kodi 19, jiných skinů nebo rozlišeních, Linux/POSIX, ARM, SMB/NFS/VFS či asistivních technologií**. Statické AST kompatibility nenahrazuje runtime na Kodi 19. Validace stahování bez cílové složky je schválně syntetická negativní cesta s oficiálním settings dialogem, nikoli falešné dokončení stahování.

Tato větev není publikovaná instalace Nocturne: starý release ZIP v2.1.0 novou funkcionalitu neobsahuje. Samostatné vydání musí nejprve ladit verzi, README a instalační artefakt. Nebyl vytvořen tag, merge, push ani GitHub release.
