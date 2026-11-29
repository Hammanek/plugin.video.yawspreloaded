# Nocturne — audit rozestupů, akcí a fontset scope

Datum: 2026-11-27. Stav: **opraveno po read-only fázi auditu**; změny jsou necommitnuté a bez vydání.

Rozsah: prvky odpovídající schválené Nocturne předloze (`topline`, hero akce), související utility karty, výběr layoutu a izolovaný Windows/Estuary fontset. Nejde o tvrzení o kompletním bezpečnostním auditu celého Kodi ekosystému.

> **Historický podklad:** pojmy „aktuální“ Semibold 52, tehdejší počty testů a ještě neimplementovaný tracking popisují stav k datu jednotlivých fází, nikoli finální implementaci. Aktuální **Bold 55**, GDI standalone metriky, fallbacky, legacy migrace a pozdější **YAWSP** header jsou v [finální title-tracking zprávě](2026-11-27-nocturne-title-tracking.md).

## Referenční zdroj a měření

Autoritativní DOM je `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\nocturne-approved-ab.html`, doplněný původním `http://localhost:63578/`. Při 1920×1080:

- `.topline`: flex `gap:24px` → **36 px mezi textovými položkami**;
- navigace DOM x: `[176,930; 257,719; 331,969; 415,477; 539,203]`;
- primární akce: `x=48`, `y=519`, **148,578×36 v 720p**, padding 14;
- Trailer: `x=279,867`, **63,453×36 v 720p**.

Původní nativní runtime metrics byly `nav_x=[110,164,214,269,357]`, `nav_width=[45,40,47,75,47]` a primární `textoffsetx=30`, `textwidth=149`. Vadou nebyl nedostupný text, ale neanalyzovaný vnitřní model paddingu a fixní souřadnice vůči proměnné šířce.

## Matice nálezů a provedených oprav

| ID / váha | Důkaz a dopad | Oprava a regresní důkaz |
| --- | --- | --- |
| UX-01 / kosmetická | `NetflixHome.xml:15-19`, `NetflixFontsetHome.xml:15-19`: `width="auto"` při fixním `posx` produkovalo nepřesné souřadnice navigace vůči DOM. | Explicitní nativní `textoffsetx=8`, souřadnice `[110,164,214,269,351]` pro texty zarovnané s DOM gap 36 px. Test `test_navigation_and_primary_action_match_reference_spacing`. |
| UX-02 / kosmetická | Obě XML `:28`: `width=149`, `textoffsetx=30`, `textwidth=149` nerezervovaly pravý padding. | `textwidth=105` → `149−30−105=14` grid px rezervy vpravo. Nativní text zůstává kompletní, bez elips. Desetinná šířka 148,578 byla v Kodi zaokrouhlena na 148; ponechána přesnější celá 149. |
| UX-03 / kosmetická | Původní předloha Trailer 63,453 v 720p, XML mělo 63. | Nativní `width=63.453`; Kodi renderer používá 63, tedy nepřidává deklarovanou deformaci. |
| UX-04 / vysoká | `yawsp_app/netflix_window.py:345-378`: utility hero s prázdným `action=""` mohlo zobrazit akci, která pouze zavřela okno. | `queue`, `history`, `settings` nemají primární akci ani `_visible_actions`. `test_utility_cards_do_not_offer_an_empty_primary_action`. |
| SAFE-01 / vysoká | `yawsp_app/nocturne_fontset.py:48-86,156-164`: pouhá přítomnost začátku/konce nebránila duplicitě, obráceným markerům nebo cizímu managed bloku. | Přípustná je pouze žádná definice **nebo právě jedna uspořádaná marker dvojice obklopující přesně vlastní Nocturne fontset**. Ostatní případy se odmítnou před backup/zápis/nastavení. Regrese `test_malformed_or_mixed_marker_blocks_are_rejected_without_writes` (duplicate/reversed/foreign). |
| SAFE-02 / vysoká | `nocturne_fontset.py:114-122,185-211`: RPC chyba po aktivaci mohla zabránit `__exit__` a ponechat Nocturne globálně. | Dedikovaný rollback vrací přesný původní font a použije Noto fallback; nezdar rollbacku se propaguje, nikoli zakrývá. `test_activation_rpc_exception_restores_previous_font_and_uses_fallback`. |
| COMP-01 / nízká | `netflix_home.py:15-21,77-82`: keyword argument přidaný do všech custom factories porušoval staré `window_factory(addon)`. | Signature-aware volání; mimo explicitní `layout_filename`/`**kwargs` se zachová addon-only volání. Není zachytáván vnitřní `TypeError`. `test_existing_addon_only_window_factory_remains_compatible`. |
| XML-01 / nízká | `nocturne_fontset.py:71-82,180-181`: cesta TTF mohla obsahovat `&` nebo `<`; XML se nevalidovalo před atomickým replace. | XML escaping plus `ET.fromstring(new_source)` před backup/zápis. |
| XML-02 / nízká | `nocturne_fontset.py:83,155-157`: universal-newline čtení normalizovalo celý hostitelský soubor. | Čtení i zápis bez newline konverze; blok používá newline zdroje. Test obsahuje českou cestu s `&` a CRLF a kontroluje beze změny bajtů mimo blok. |
| TEST-01 / test gap | Hash samotný neprokazoval absenci atomic replace při reuse. | `_atomic_write` je druhou aktivací explicitně vymezen jako **0 calls**; původní backup se znovu porovnává bajtově. |
| DOC-01 / dokumentace | Ledger ještě obsahoval historické „production acceptance pending“. | Připsány skutečné native acceptances a uzavření review. Chronologické záznamy původních chyb nejsou vydávány za současný stav. |

## Výsledek nativní a obrazové kontroly

Běh: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-spacing-final`.

- **23/23 PASS**, skutečné okno Kodi 21.2, PrintWindow 1920×1080;
- primární akce `x=32`, `width=149`, celý label `Najít na Webshare`;
- navigace explicitně separovaná, poslední položka `x=351`;
- `Settings.GetSettingValue` po pořadí **Nocturne → Default**;
- obě naplněné řady po 6 kartách, správný fokus druhé karty a druhé řady, žádný OS taskbar, původní artwork a backendový loopback.

Vizuální důkazy:

- celý 1920×1080 snímek `nocturne-spacing-final/nocturne-six-visible.png`;
- detail před/po `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\spacing-after-fix.png`.

Změny před/po mají MAE 0,579/255 v hlavičce a 0,992/255 v oblasti akcí; celý obraz se změnil jen o 0,079/255. MAE proti původní DOM předloze je 15,043/255; nadále jde o naměřenou vizuální shodu, nikoli bitově identický DirectX/Chrome raster.

## Ověření

- `python -B -m unittest discover -s tests -v`: **743 testů PASS (3 skipped), exit 0**, 81,714 s;
- `python scripts/verify_release.py`: `version=2.1.0`, `runtime_files=49`, SHA-256 `629779f22c2eb1747539ef9325dd737cedec6a20230916bd8c4f1aa81df084fe`, exit 0. Inventár podle tracked HEAD nezahrnuje nové necommitnuté scope/layout;
- `git diff --check`: exit 0;
- žádný commit, merge, push, tag, release, instalátor ani použití hlavního Kodi profilu / reálných účtů.

## Závěr

V rámci stanoveného rozsahu nejsou známé nevyřešené nálezy z tohoto auditu. Opravené jsou nejen dva nahlášené vizuální defekty, ale i utility akce, validace hostitelského XML, rollback po RPC selhání a kompatibilita původních callbacků. Původní design, přirozený Semibold 52 titulek a zbytek geometrie zůstávají zachované.

## Navazující A/B vertikálního zarovnání

Po rozboru reálného inkoustu proti DOM byly odstraněny měřitelné layoutové odchylky, aniž by došlo ke změně schváleného tvaru Semibold 52 písma:

| Prvek | Původní problém | Nový nativní důkaz |
| --- | --- | --- |
| Hero titulek | inkoust `y=352` proti referenci `338` | `posy 216→207`, inkoust **339** (delta **+1 px**) |
| Kicker | `y=291` proti `285` | `posy 190→186`, inkoust **285** (delta **0 px**) |
| První řada — titulek | `y=594` proti `589` | `posy 388→385`, inkoust **590** (delta **+1 px**) |
| Druhá řada — titulek | `y=834` proti `829` | `posy 547→544`, inkoust **829** (delta **0 px**) |
| Metadata | `y=416` | beze změny, inkoust **416** (delta **0 px**) |
| Plot, první řádek | `y=454` | beze změny, inkoust **454** (delta **0 px**) |
| Plot, druhý řádek | `y=483` proti `481` | `linespacing 1,22→1,136`, inkoust **481** (delta **0 px**) |

Statický XML i dynamické `_render_rail_controls()` mají vlastní regresní kontrolu, aby se opravené souřadnice nepřepsaly při načtení řad. Nový běh je `nocturne-vertical-match`, opět **23/23 PASS** s doloženým obnovením `Default`. Kompletní offline sada je **746 testů PASS (3 skipped), exit 0**, 79,152 s.

Celkový MAE klesl **15,043 → 14,742/255**, hero **12,128 → 11,733**, první/druhá řada **21,628/18,895 → 21,410/18,539**. Reprodukovatelná měření jsou v `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\vertical-alignment-metrics.json` a její zdroj je `measure_vertical_alignment.py`.

### Co zůstává skutečným fontovým rozhodnutím, nikoli dalším layout fixem

- DOM explicitně používá `h2 font-weight:700`, `font-size:38px`, `letter-spacing:-1.33px`. Při zoomu 1,5 nemá totéž metriky jako schválené **Segoe UI Semibold 52 s aspect 1**. Inkoust reference je přibližně 285 px široký, aktuální schválené písmo 268 px. Změna vertikální polohy tuto šířku nenapraví a nesmí být nahrazena deformací.
- Kicker používá `letter-spacing:.17em`; reference má inkoust 250 px podél délky textu, aktuální alias 185 px. Kodi Font.xml nabízí `aspect` a `linespacing`, nikoli CSS letter-spacing. Neschválené roztahování písma ani vkládání oddělovačů do přístupného textu proto neprovádíme.
- Vstupní fotografie jsou bajtově stejné (`photo-1/2/3/5`: `same_bytes=True`). Oficiální dokumentace Kodi potvrzuje `scale` = zachovaný poměr stran + crop, odpovídá tedy CSS `cover`. Neexistuje podklad pro deklaraci chybného assetu nebo pro změnu na `stretch`; zbylý obrazový rozdíl je reálná odchylka resample/rasterizace DirectX versus Chrome.

Další snižování glyph odchylky vyžaduje uživatelsky potvrdit prioritu mezi dosavadním schváleným Segoe UI Semibold 52 a fontmetrikami přesné DOM reference. **Cíl „1:1“ se i po těchto layout opravách považuje za nezrealizovaný v rastrové typografii; neoznačujeme MAE 14,742 za pixelovou shodu.**

## Čitelnost odkazů „zobrazit vše“

Na základě uživatelské připomínky jsou všechny kontroly `5301–5306` v `NetflixHome.xml` i `NetflixFontsetHome.xml` změněny z `FF9D9D9D` na `FFF6F6F7` a doplněny o `shadowcolor=FF101014`. Nemění se barva ostatní navigace, pozice, rozměry ani obsah odkazů.

- `test_more_links_use_readable_active_text_color`: oba layouty, všech dvanáct kontrol — text i stín.
- Izolovaný běh `nocturne-readable-more-shadow`: **23/23 PASS**.
- Kompletní offline sada: **750 testů PASS (3 skipped), exit 0**, 79,928 s; `verify_release.py` a `git diff --check`: exit 0.
- Reálný detail výřezu: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\nocturne-readable-more-shadow-link-crop.png`.

První kontrolní běh `nocturne-readable-more-links` jednou vybral druhou veřejnou kartu místo první. Následný běh s instrumentovaným `action_before` prošel 23/23 a samostatný jednotkový reproduktor s identickým native fixturem prošel bez úpravy produkční logiky. Nebyl tedy proveden skrytý fallback fix ani potvrzena vazba chybného jednorázového kroku na změnu barvy. Nova regrese `test_first_visit_to_public_rail_starts_at_first_card` dušuje očekávaný přechod na první veřejnou kartu.

Do produkce se nepřebírají oddělené throwaway fontové spiky (`nocturne-dom-font`, `nocturne-dom-tracking` či příprava `nocturne-measure`). Měření použité Semibold/Bold a thin-space prověrky zůstává izolované od právě dodané změny čitelnosti.
