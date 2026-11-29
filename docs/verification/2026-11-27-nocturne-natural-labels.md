# Nocturne — přirozené nativní texty bez vlastního trackingu

Datum: 2026-11-27. Toto je aktuální stav po explicitním uživatelském rozhodnutí „udělej to tak“ na návrh napsat titulek prostě jedním fontem. Nahrazuje předchozí experimenty se samostatnými glyphy a měřením letter-spacingu.

Následné uživatelské požadavky postupně zvětšily mezeru nad `Můj watchlist`; aktuální posun je celkem **25,5 obrazového px**. Finální odsazení i rohové spoje beze zdvojené průhlednosti jsou v [závěrečné geometrické zprávě](2026-11-27-final-layout.md). Historické [varianty PNG mockupů](2026-11-27-nocturne-focus-mockups.md) zůstávají pouze jako porovnání alternativ.

## Rozhodnutí a rozsah

- Hero titulek se vykresluje jako **jeden nativní textový label `1002`**. Nepoužívá se žádné dělení písmen, umělá mezera, bitmapový text, GDI ani SFNT čtení metrik.
- V běžném fontovém Nocturne scope je pro něj stále **Segoe UI Bold 55**. `Arial`/`Default` se pouze po zavření okna obnoví podle předchozího nastavení izolovaného uživatele.
- Odstraněny jsou `yawsp_app/font_metrics.py`, `yawsp_app/netflix_typography.py` a jejich specifické testy. V XML bylo odstraněno všech **64 glyph slotů `6101–6164`**. Fallback je nadále celý původní label.
- I kicker používá čistý text `POKRAČOVAT VE SLEDOVÁNÍ`; původně vkládané mezery `\u2009` jsou odstraněné.
- Zachována je hlavička `YAWSP`, přirozené fontové vykreslení ostatních textů, navigace, akce, řady a pozdější posun hero bloku o **6 obrazových px nahoru**.

## Co už není cílem

Uživatelsky potvrzená priorita je přirozený a čitelný nativní text, nikoli vynucená simulace DOM `letter-spacing`. Proto inkoust `Tiché místo` měří **294 px** místo dříve vynucených 285 px. Rozdíl **9 px** je očekávaný přirozený šířkový kompromis; písmeno se ani nedeformuje, ani se mu nemění aspect. Přirozený kerning celého titulku není uměle upravován.

## Ověřené chování

Test `test_nocturne_natural_text.py` ověřuje celý label, viditelnost, přepnutí titulku při fokusu a nepřítomnost `_tracked_title_metrics`. Další kontrola prochází `Tiché místo`, hebrejštinu a bengálštinu bez vlastního shaping/metric gate. XML test potvrzuje nepřítomnost všech dřívějších 64 slotů. Metadata, popis, akce i ikona přehrání zůstávají ve schválené vyšší poloze.

Nativní Kodi 21.2 / Estuary / Windows:

- run `nocturne-natural-title-step-probe`: **26/26 PASS**;
- `tracked_text_render` obsahuje `original_visible=true`, `glyphs=[]` pro `Tiché místo`, `Duna`, `Matrix`, `Interstellar` i veřejnou kartu;
- `step_rail_result`: dolů `direction=4, result=true, visible_start=1`, nahoru `direction=3, result=true, visible_start=0`;
- aktivní font během okna je `Nocturne`, log nemá Python exception;
- finální snímek: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-natural-title-step-probe\nocturne-six-visible.png`.

Úplná sada: **757 testů, OK (3 skipped), 80,617 s, exit 0**; log `.superpowers/sdd/2026-11-27-nocturne-title-tracking/full-suite-natural-labels.log`. Cílená sada po odstranění glyphů: **49/49 OK**. Grep produkčního Pythonu a XML nenašel zbytky `native_design_text_metrics`, `layout_tracked_title`, `font_metrics`, `netflix_typography`, `_tracked_title_metrics`, `\u2009` ani glyph ID.

Dřívější průběžné harness běhy byly odmítnuty jako neplatná akceptace, když diagnostika volala list-only metody na tlačítkách nebo zrušená ID. Opravená je pouze izolovaná instrumentace, nikoli produkční navigace kvůli ní. Původní testy focus výsledků potvrzují výše uvedený skutečný stav.

Nezávislé read-only review této zjednodušené varianty skončilo **bez Critical/Important nálezů**. Jediná drobná evidence limitace: unit test prokazuje předání hebrejského a bengálského textu do nativní whole-label kontroly, ale neexistuje nativní screenshot jejich platformového shapingu. Není to důkaz chyby ani důvod obnovit vlastní glyph metriky.

Bez hlavního Kodi profilu, reálných účtů, produkčních služeb, commitu, merge, push, tagu, release nebo instalátoru.
