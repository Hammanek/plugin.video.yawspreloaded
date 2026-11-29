# Nocturne — native DOM title tracking

Datum: 2026-11-27. Cílem tohoto doplňku je doložit záporný letter-spacing a inkoustovou šířku titulku podle původní předlohy. Nevydává se za úplnou pixelovou identitu celého DOM obrazu.

> **Historický experiment:** samostatné glyph kontroly a všechny GDI/SFNT tracking pokusy byly na uživatelskou žádost odstraněny. Aktuální stav je [jeden přirozený nativní label bez trackingu](2026-11-27-nocturne-natural-labels.md).

> **Pozdější aktuální revize:** po uživatelské zprávě o nerovnoměrných mezerách nahradily GDI odvození pozic nehintované SFNT advances a explicitní DOM tracking −1,33 grid px. Hero blok se zároveň posunul o 6 obrazových px nahoru. Viz [finální zprávu o fractional letter-spacing](2026-11-27-nocturne-fractional-letter-spacing.md); stará souřadnice y a čísla MAE níže jsou historický snímek před touto revizí.

Během otevřeného okna je aktivní fontset **Nocturne**. `Default` nebo `Arial` se v nativních kontrolách obnoví **až po jeho zavření**, podle přesného původního nastavení izolovaného profilu. Nejde o přepnutí aktivního Nocturne vzhledu na Arial. Později uživatelem schválený header je **YAWSP**; veřejný název doplňku zůstává `YAWsP Reloaded`.

## Výsledek pro schválený výchozí stav

| Oblast | DOM reference | Nativní Kodi |
| --- | --- | --- |
| Hero titulek `Tiché místo` | `x=49, y=338`, width **285 px** | `x=49, y=338`, width **285 px** |
| Logo v hlavičce | `YAWsP` | **`YAWSP`** — pozdější explicitní uživatelská volba |
| Kicker | `x=49, y=285`, width 250 px | `x=49, y=285`, width 251 px (native ink rounding +1) |
| Metadata, 1. řádek plotu | y=416 / 454 | y=416 / 454 |
| Druhý řádek plotu | y=481 | y=481 |
| Titulky řad | y=589 / 829 | y=590 / 829; raster ink difference +1 / 0 |
| Karty | dvě řady po šesti originálních položkách | shodně |

Pro referenční hero titulek je **inkoustová šířka i počáteční vertikální souřadnice shodná** s předlohou. Poslední descender přináší rozdíl výšky rastrového inkoustu — reference končí y=381, nativní y=378. Neoznačujeme to za absolutní pixelovou shodu celého písma ani obrazu.

MAE RGB v rozsahu 0–255 proti `approved-ab-reference.png` v daném stavu:

| Oblast | MAE |
| --- | ---: |
| Hlavička | 8,344 |
| Hero | 11,209 |
| První řada | 21,478 |
| Druhá řada | 18,539 |
| Spodních 32 px | 4,157 |
| Celý obraz | **14,494** |

Předchozí produkční hodnota před uppercase logem byla 14,472. Explicitně požadovaná změna `YAWsP` → `YAWSP` zvýšila MAE hlavičky z 8,127 na 8,344 a celkový MAE na 14,494; hero a obě řady se nezměnily. Nejde o důkaz bitové identity. Vstupní fotografie jsou bajtově stejné a residual difference zahrnuje rasterizaci/hinting textu a primárně rozdílný image scaler DirectX a prohlížeče.

## Konstrukce

- Fontset titulku je **Segoe UI Bold 55** z existujícího lokálního Windows fontu (`segoeuib.ttf`). Žádná proprietární TTF data nejsou v doplňku ani se neinstalují.
- Prefixové `advance` a šířky samostatných glyphů dodává **Windows GDI `GetTextExtentPoint32W`**, pracující s vlastním memory DC a font objectem. Před uvolněním font objektu obnoví původně vybraný font a uzavře všechny vlastněné handles při normálním i chybovém `__enter__` průběhu. Sekundární chyba cleanupu nezakryje původní výjimku a nezabrání pokusu uvolnit zbývající handles. Nevytváří se nová služba ani background thread.
- Test naměřil pro `Tiché místo` celkový GDI extent **307 px**; po `/1.5` je to **204,666667** grid units. Cílový advance **192** v 720p gridu je zafixován podle reálného DOM inkoustu. Tracking z těchto dat vychází **−1,266667 grid/písmeno**. Standalone advances jsou `[35,15,31,34,31,15,48,15,31,18,34]` raw pixels, včetně mezery. Jejich součet odpovídá celkovému 307 px extentu.
- `layout_tracked_title()` počítá tracking z celého prefix extentu, ale x souřadnice skládá z **standalone advances skutečně vykreslovaných kontrol**, nikoli z prefixových rozdílů, které by mohly obsahovat párový kerning. Výsledné x/y jsou předávané do kontrol `6101–6164` jako celá čísla, protože nativní `setPosition()` přijímá pouze `int`.
- Glyphy jsou skutečné WindowXML textové kontroly, nikoli bitmapy. Původní celý text zůstává zachovaný v `1002` pro fallback. Kontrola additivity, neplatné metriky a nepodporované shaping/Unicode/RTL sekvence vedou k celému původnímu labelu, takže nevznikne změněný vizuální nebo logický text.
- Native cache `width="auto"` po `setLabel()` vracela 1. Proto finální implementace **nepoužívá cache WindowXML** pro dynamické měření, nýbrž GDI. Bílé znaky nemají vlastní zobrazený glyph, ale jejich skutečný advance zůstává zachovaný.
- Glyph sloty jsou v XML registrovány s `visible=true`, protože `visible=false` zabránilo jejich aktivní registraci v native WindowXML. `_render_title_text()` skryje nepoužité sloty, mezery a vše při fallbacku/výmazu hero části. Nepřepíše původní routy ani žádnou původní akci.

## Fallback a životní cyklus

Chybějící font, GDI handle chyba, `None`, prázdný vstup, padající prefix width, nepoužité metriky a texty nad limit vedou k původnímu celému labelu, nikoli ke chybě nebo falešným glyphům. K původnímu labelu se vrací také combining/non-BMP/control znaky a bidi třídy `R`, `AL`, `AN`; logické RTL znaky se tedy nerozdělí do vizuálně obrácených samostatných kontrol. Validní text se přepočítává při změně fokusu; starý text se nejprve skryje.

`NetflixHome.xml` zůstává fallbackem mimo aktivní fontset. `NetflixFontsetHome.xml` používá schválení typografie jen během registered Nocturne scope, který dále pracuje atomicky s původní zálohou a jedním marker blokem. Povolená upgrade cesta rozpozná pouze bajtově definované vlastní předchozí Semibold 52 varianty a nahradí je aktuálním blokem; cizí nebo upravené bloky stále odmítne. Původní identita **YAWsP Reloaded** a původní ikona zůstávají zachované; experimentální TWS rebrand byl zrušen. Samostatné schválení změnilo pouze zobrazení loga na **YAWSP** v obou Nocturne layoutech.

## Native kontroly

- `nocturne-title-standalone-production`: **26/26 PASS**, PrintWindow 1920×1080, dvě řady 6+6 karet, fokus `Duna`, `Matrix`, `Interstellar`, skrytí starých glyphů, `Nocturne → Default` až při zavření.
- `nocturne-title-arial-standalone`: **26/26 PASS**. Aktivní hodnota v okně je `Nocturne`; `Arial → Nocturne → Arial` ověřuje výhradně obnovení původního izolovaného nastavení po zavření, včetně první zálohy.
- `nocturne-uppercase-header-verified`: **26/26 PASS** pro finální `YAWSP` a aktuální RTL fallback. Stejný návazný harness kromě snímku ověřil všechny fokus přechody a původní navigaci. V jeho Kodi logu není Python exception.
- Měřeno s `measure_vertical_alignment.py`. Poslední soubor: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-uppercase-header-verified\vertical-alignment-metrics.json`.
- Full offline po poslední změně: **774 tests PASS (3 skipped), exit 0**, 108,519 s; log `.superpowers/sdd/2026-11-27-nocturne-uppercase-header/full-suite.log`. Snímek zachovává původní UI akce, ikonu a fallback na prázdný/obecný název.

The full DOM is not a claim of universal pixel identity. User-facing Color/dark contrast enhancement of `zobrazit vše` is intentional; remaining title glyph-height/AA and image-resampling differences are recorded as known renderer differences rather than modified to create false bit-identical metrics.

## Ověření a není release

No main Kodi profile, real accounts or services were used. Windows GDI reads only authorized system font metrics, not another user's/private font bytes. No merge, push, commit, tag, installer, release or external production service mutation was performed.

Version remains `2.1.0`. The release inventory verifier is a tracked-HEAD check, not a release of the untracked scope/title tracking files. See this report and the latest test outputs in `.superpowers/sdd/2026-11-27-nocturne-title-tracking/` for verification continuity.
