# Nocturne — jemný průsvitný obrys uvnitř karty

Datum: 2026-11-27. Finální volba po srovnání opakových rastrových měření: tvrdá plná čára vystačila pouze jako experiment, finální vzhled má být jemnější a průsvitnější.

## Schválená varianta

- **Tloušťka: 2 grid px** — varianta uživatelsky potvrzená po vizuálním měření. Předchozí stejné měření prokázalo **3 px na každé straně**; průhlednost zůstává odděleným atributem od této geometrie.
- **Průsvitnost: `B8F6F6F7`** — přibližně **72 % opacity** (`184/255 ≈ 0,722`).
- **Barevný tón stále přírodní bílá `#F6F6F7`**, s průsvitným barevným tónem vykreslovaným nativní texturou, bez černého oddělovacího rámečku i bez červené.
- Focus stále tvoří **čtyři geometrické proužky**, nikoli roztažený vlastní PNG obrys. `card-focus.png` není využíván ani distribuován.

## Implementace

Static XMLs use four native image strips with base Estuary texture `colors/white.png`, `colordiffuse=B8F6F6F7` and `aspectratio=stretch`. Position of top and bottom is `416 + (0 or 160)` and `534 + (0 or 160)`; side strips have the matching `width=2`, while top and bottom have `height=2`. Rectangle remains exactly inside `194×120`, with right edge beginning at `x+192`, bottom edge at `y+118`.

`_update_focus_frame()` uses identical dimensions and geometry for every focused card index. Four strips are hidden when no valid card is focused. This changes no photo, font, Hero spacing, rail navigation or click/hover behavior. The fontset restore scope is unchanged.

## Rohy bez zdvojené průhlednosti

Původní křížení vertikálních a horizontálních proužků svádělo opacity dvou různých textur. Proto byla **posunuta levá hrana obou horizontálních proužků na `x+2`, jejich délka je 190 místo 194**. Vertikální proužky mají stále tloušťku 2:

- levý proužek končí na `x+2`, kde horizontální proužek začíná;
- horizontální proužek končí na `x+192`, kde pravý proužek začíná.

To je vzájemnost mezi sousedními stranami znázorňující styčnou hranu, **nikoli překrivou plochu**. Když se obrazové části skutečně nepřekrývají, alfa se neskládá dvakrát za sebou a rohy proto nejsou výraznější než zbytek linky. Navíc je přesně zachována zvolená geometrie **2 grid px** a opacita `B8F6F6F7` pro všechny části.

Testováno jsou statické i runtime souřadnice na první kartě. Vizuální obrys se při tom nemění na nový asset a souřadnice prvního horizontálního proužku se posouvají o 2 grid px úměrně poloze vertikálního proužku — druhá vybraná karta má proto `xy=[238,416]` namísto [236,416]. To je očekávaný přesun začátku linky, ne posun samotné navigace.

## Ověření

- Testy obou layouts, barevného režimu a čtyř runtime obrysů: **21/21 OK**.
- Kontrola `colordiffuse` počítá `0xB8 / 255` jako **0,72 a toleranci 0,01**, takže průhlednost není jen nestandardizovaný text v dokumentaci.
- Skutečný Kodi 21.2 / Estuary `nocturne-no-overlapping-focus-corners`: **26/26 PASS**, druhá karta `selected=1`, `xy=[236,416]`; původní navigace i font restore prošly, kodilog nemá Python exception.
- Nový obraz: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-no-overlapping-focus-corners\nocturne-six-visible.png`. Vizuálně je to jemný, průsvitně bílý rám uvnitř karty, ne silná obrys linka pod textem.

Oficiální Kodi API `setWidth()` a `setHeight()` přijímá celá čísla, proto tato varianta nedeklaruje jinou fyzickou tloušťku než tu, kterou renderer skutečně použije. Průsvitnost je explicitně kontrolovaná vlastnost zvoleného vzhledu, nikoli obcházení nativní logiky skrývání rámečku v obrázku.

Úplná sada `python -m unittest discover -v`: **757 testů, OK (3 skipped), 86,139 s, exit 0**. Log `.superpowers/sdd/2026-11-27-nocturne-focus-mockups-and-gap/full-suite-translucent-uniform.log`. `verify_release.py` a `git diff --check` prošly.

Aktuální rohová varianta byla akceptována runem `nocturne-no-overlapping-focus-corners` a **26/26 PASS**. Zachovává GUI styl, font scope, navigaci i průsvitnou alfou, ale lepší beze spojů, bez dvojitého prokreslení a bez vlastní obrysové bitmapy. Dočasný high-resolution PNG experiment během dřívějších iterací není implementován a jeho soubor byl odstraněn.

Nebyl použit hlavní Kodi profil, žádné reálné účty, produkční služby, commit, merge, push, tag, release nebo instalátor.
