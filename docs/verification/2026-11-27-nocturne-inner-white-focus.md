# Nocturne — nasazený bílý vnitřní fokus bez černého rámečku

> **Následující finální varianta:** po otázce na roztažení bitmapy byl tento 32×32 PNG asset znovu odstraněn. Aktuální produkční fokus používá [čtyři ploché geometrické proužky bez vlastní obrysové bitmapy](2026-11-27-nocturne-flat-focus.md). Níže uvedený rasterový důkaz je historií dočasné varianty.

Datum: 2026-11-27.

Uživatel zvolil **přírodní bílou** jemnou vnitřní linku a explicitně nepřeje černou oddělovací vrstvu. Tato varianta je již převedena do skutečného assetu a focus geometrie, nikoli jen do mockupu.

## Implementace

- `resources/skins/default/media/card-focus.png` je nyní **32×32 RGBA PNG** s tenkým obrysem **#F6F6F7** a průhledným středem i vnějším prostorem.
- Každé neprůhledné pixelové RGB v assetu je přesně `(246, 246, 247)`. Není tam červená ani černá druhá linka; průhlednost barevného okraje postačuje bez samostatné stínové vrstvy.
- Ve Windows XML je focus rovnou na kartě: `x=32`, `y=416`, `width=194`, `height=120`, `texture border="1"` místo původní `x=25`, `y=409`, `208×134`, `border=4`.
- Dynamická `_update_focus_frame()` používá stejné **194×120** a sloupce `32, 236, 441, 645, 849, 1054`. Odpovídá pitch karet `204.333333`, nepřidává vnější offset ani jiný layout shift.
- Hodnoty jsou shodné v `NetflixHome.xml` i `NetflixFontsetHome.xml` a při změně fokusu nebo řad. Nocturne fontset, `YAWSP`, přirozené texty a navigace zůstávají nedotčené.

Původní asset SHA-256: `f10b5fdd9a6c45a2b8d72a818327daf7ccc37e8738f01ef791ab13c53d4238c5`.
Nový asset SHA-256: `277495a9a78b31a08a883158aacc4b919e505cca69d20d275361f53e05a4cd0d`.

## Důkazy

- Kontrola RGBA assetu, obou layoutů a dynamických souřadnic: **21/21 OK**.
- První i poslední karta mají rozměr 194×120; test předchozího velkého rámečku byl nahrazen kontrolou vnitřního tvaru a čistě bílého obrysu.
- Finální izolovaný Kodi 21.2 / Estuary: `nocturne-inner-white-focus`, **26/26 PASS**, včetně druhé karty `selected=1`, `xy=[236,416]`.
- Původní navigace mezi řadami, Matrix, Interstellar a obnovení původního fontu až po zavření zůstaly zachované. Log nemá Python exception.
- Finální skutečný snímek: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-inner-white-focus\nocturne-six-visible.png`.

Nebylo použito hlavní Kodi profilové nastavení, reálný účet ani produkční služba. Testovací framework pouze doplnil odpovídající `setWidth`, `getWidth`, `setHeight` a `getHeight` stub metody.

Úplná sada `python -m unittest discover -v`: **757 testů, OK (3 skipped), 115,610 s, exit 0**, log `.superpowers/sdd/2026-11-27-nocturne-focus-mockups-and-gap/full-suite-inner-white.log`.

Nevznikl commit, merge, push, tag, installer ani veřejný release.
