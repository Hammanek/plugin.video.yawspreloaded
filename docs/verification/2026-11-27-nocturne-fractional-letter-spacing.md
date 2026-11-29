# Nocturne — fractional glyph metrics a odsazení hero bloku

Datum: 2026-11-27. Tato zpráva doplňuje a technicky aktualizuje starší title-tracking dokumentaci. Reaguje na uživatelskou zprávu o velké mezeře mezi `mís` a `to` a příliš malé mezeře před `Můj watchlist`.

> **Experiment ukončen:** po další uživatelské kontrole byl glyph tracking i s touto metrikou odstraněn, protože stále působil nepřirozeně. Aktuální stav používá jeden nativní label bez jakýchkoli fontových metrik a bez tenkých mezer i v kickeru. Viz [aktuální zprávu o přirozených nativních textech](2026-11-27-nocturne-natural-labels.md).

## Změřený problém

Před opravou byly celkové krajové souřadnice titulku správné, ale vnitřní rozložení vycházelo z GDI celopixelových advances. To není ekvivalent fractional advances používaným DOM:

| Glyph | DOM unhinted advance ve 38px gridu | Původní GDI / 1,5 |
| --- | ---: | ---: |
| `T` | 22,265625 | 23,333333 |
| `c` | 18,239258 | 20,666667 |
| `m` | 34,808594 | 32,000000 |

Referenční architektura v prohlížeči také potvrdila, že DOM `getComputedStyle(h2).letterSpacing` je **−1,33px**. Tato hodnota je již v logickém gridu 1280×720, proto se pro nativní umístění znovu nedělí 1,5. Vykreslovací font zůstává **Segoe UI Bold 55**, bez deformace aspectu a bez bitmapových náhrad.

## Implementace

`yawsp_app/font_metrics.py` obsahuje omezený SFNT reader pouze pro existující lokální `segoeuib.ttf`. Čte `head`, `maxp`, `hhea`, `hmtx` a Unicode `cmap` formát 4. Kontroluje dostupné bajty, meze tabulek, počty glyphů, mapování a velikost fontu do 4 MiB. Nepoužívá fontTools v produkci; FontTools byl pouze nezávislý referenční nástroj pro porovnání naměřených advances.

Pokud struktura, mapování nebo podpora chybí, čtecí cesta použije dřívější GDI metriky. GDI také nadále provádí shaping/standalone kontrolu. Titulky s combining/control/non-BMP/RTL sekvencemi pokračují původním celým labelem. Nepoužívá se žádná nová služba, vlákno, TTF kopie ani proprietární font data v doplňku.

`tracking_override=-1.33` se použije jen pokud text skutečně vyžaduje zúžení k cíli. Přirozeně krátké titulky jako `Duna` a `Interstellar` zachovávají whole-label fallback. `setPosition()` dostává až na konci celá grid čísla; samotný výpočet fractional pozic zůstává desetinný.

## Aktuální horizontální důkaz

Měření sloupců bílého inkoustu v referenci a nativním snímku:

| Úsek / okraj | DOM | Po opravě v Kodi |
| --- | --- | --- |
| Začátek titulku | x=49 | x=49 |
| Konec inkoustu (exclusive bbox) | x=334 | x=334 |
| Celková inkoustová šířka | **285 px** | **285 px** |
| Mezera `s` → `t` | 1 px | **2 px** (předtím 8 px) |
| Mezera `t` → `o` | 1 px | **2 px** (předtím spojené) |
| Mezera `c` → `h` | 4 px | 6 px (předtím 8 px) |

Požadovaná oddělenost `místo` je tedy obnovená a nekontrolovaná velká mezera byla odstraněna. Zbývající rozdíly 1–2 px v mezerách a rozdíl v šířce rastrového inkoustu jsou důsledkem rozdílného FreeType/DirectX/Chromium rasteru, nikoli skryté deformace fontu. Stále nejde o tvrzení bitové identity každého glyph pixelu.

## Posun celého hero bloku

Na explicitní požadavek se všechny texty a akce nad první řadou posunuly o **4 grid px = 6 obrazových px nahoru**. Karty, řádky, focus frame, navigace a artwork zůstaly beze změny.

| Oblast | Předtím | Aktuálně |
| --- | --- | --- |
| Kicker inkoust y | 285 | 279 |
| Titulek inkoust y | 338 | 332 |
| Metadata inkoust y | 416 | 410 |
| První řádek plotu y | 454 | 448 |
| Druhý řádek plotu y | 481 | 475 |
| Akční tlačítka v gridu | 346 | 342 |
| Ikona přehrání v gridu | 359 | 355 |

Runtime pozice Traileru je současně změněna i v `_update_action_buttons()`, tedy se po načtení dat nevrací na původní souřadnici. Uživatelsky požadované větší odsazení je záměrně odlišné od staré DOM polohy; dřívější přesná shoda `y=338` se proto už neuvádí jako aktuální cíl. Celkový MAE obrázku se po tomto schváleném vertikálním posunu nemá vyhodnocovat jako izolovaná metrika zlepšení horizontální typografie.

## Ověření

- Cílená sada font/typography/window/layout: **52/52 OK** po RED→GREEN cyklu.
- Úplná offline sada: **776 testů, OK (3 skipped), 81,882 s, exit 0**. Log: `.superpowers/sdd/2026-11-27-nocturne-title-tracking/full-suite-fractional-spacing.log`.
- Reálný izolovaný Kodi 21.2 / Estuary / Windows: `nocturne-dom-fractional-gap-fix`, **26/26 PASS**.
- Aktivní font v otevřeném Nocturne zůstává `Nocturne`; původní `Default` se obnoví až po zavření.
- Finální obraz: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-dom-fractional-gap-fix\nocturne-six-visible.png`.
- Finální snímek má `YAWSP` header a původní addon název `YAWsP Reloaded` i ikonu. Nebyl použit hlavní Kodi profil, reálný účet ani produkční služba.

Není vytvořen commit, merge, push, tag, release ani instalátor. Tato zpráva není povolením vydání.
