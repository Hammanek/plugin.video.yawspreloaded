# Nocturne — shodný A/B důkaz proti schválené předloze

> Následující [audit rozestupů a scope](2026-11-27-nocturne-spacing-and-scope-audit.md) je novější než tento dokument. Zde ponechané snímky a testy patří stavu před tou dodatečnou dávkou oprav.

Tato zpráva se vztahuje k **aktuálnímu necommitnutému pracovnímu stromu po `c483b88`**. Starší archivová matrice 271/271 není důkazem těchto vizuálních změn ani nového archivu.

Autoritativní vizuální zdroj je původní galerie Nocturne z `http://localhost:63578/`. Její skutečný DOM, CSS a Unsplash mapa `--p1` až `--p6` byly použity pro kontrolní HTML `.nocturne-approved-ab.html`. Nešlo o odvozenou alternativní skicu.

## Historický TWS / Nocturne fontset snapshot (rebrand byl zrušen)

Následující historický verdikt patří k experimentální implementaci **TWS – TMDB Webshare Streaming** s `ui_mode=1` jako defaultem a fontset scope v izolovaném Kodi 21.2. **Uživatel následně rozhodl rebrand neprovádět; produkce je opět YAWsP Reloaded s původní 512×512 ikonou.** Starší měření Noto a odmítnutého zúženého titulku níže jsou rovněž historická, nikoli nastavení aktuální produkce. Interní `plugin.video.yawspreloaded` a bookmarks zůstávají zachované.

- Produkční scope používá `xbmcvfs.translatePath` pro skutečnou Estuary/`special://profile` cestu, jeden marker‑ohraničený XML blok, atomic replace a původní zálohu. Lokální `xbmc.executeJSONRPC` (`Settings.GetSettingValue` / `Settings.SetSettingValue`) aktivuje a obnovuje font. Nativní důkaz vyvrátil původní předpoklady `System.Setting` (prázdná hodnota) i builtin `SetSetting` (hodnota zůstala `Default`).
- Vybraný layout je `NetflixFontsetHome.xml`, pouze když jsou dostupné všechny tři lokální TTF a aktivace uspěla. Jinak zůstává `NetflixHome.xml`. Explicitní `layout_filename` se předává do WindowXML; nativní `xbmcaddon.Addon` se nemutuje o Python atributy.
- Titulek je **Segoe UI Semibold 52 s přirozeným aspectem**. Vyšší/užší varianta 70 / `0.765` je odmítnutá a není součástí implementace. Proprietární TTF nejsou v balíčku.
- Běh `nocturne-fontset-production-acceptance`: **23/23 PASS**, 1920×1080 `PrintWindow`, dvě řady po šesti kartách, správný přenos fokusu bez OS taskbaru, `GUIFontManager` skutečně načetl Nocturne a po ukončení readback vrátil `Default`. Záloha odpovídá původnímu Font.xml a blok je jediný.
- Běh `nocturne-fontset-arial-restore`: readback `Nocturne → Arial`, čímž je doloženo obnovení skutečné předchozí hodnoty, ne natvrdo výchozí hodnoty. Běh čistě exitoval s kódem 0. Původní focus overlay a původní routy zůstávají beze změny.
- Běhy `nocturne-fontset-idem-first` a `nocturne-fontset-idem-second`: **23/23 PASS**, potom reuse bez resetu Font.xml **24/24 PASS**. Spravovaný blok se při druhé aktivaci znovu použil bez přepisu XML, druhého marker bloku ani vytvoření nové zálohy; první blok v druhém přípravném souboru byl skutečně zachovaný (`begin=1`).

### Vizuální porovnání aktuální produkce

- Proti uživatelem schválenému fontset náhledu je celkový **MAE 0,084/255**. Hero i oblast karet mají **0,000**, hlavička **1,238**; jde o tehdejší náhradu původního textu `YAWsP` za `TWS`, která byla následně zrušena. Nebyl použit obrazový retuš ani náhrada fontu při screenshotu.
- Proti původnímu DOM `approved-ab-reference.png` je při stejném logickém stavu celkový **MAE 15,041/255**; hlavička 8,679, hero 12,128, první/druhá řada 21,628/18,895, spodních 32 px 4,157. Strojové výstupy jsou v `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\tws-production-ab-metrics.json`.
- Vizuální dílny tedy splňují schválený layout, přirozenou typografii, artwork a fokus s naměřeným důkazem. Výsledek **není bitově identický raster původního DOM**: zbývající rozdíl zahrnuje rasterizaci/hinting písma, resampling, scaler a záměrnou změnu brandingu. Nejde o nepodložené tvrzení „pixel perfect 1:1“.

### Ověření aktuálního pracovního stromu

- `python -B -m unittest discover -s tests -v`: **734 testů PASS (3 skipped), exit 0**, 85,967 s.
- Fokusováno `nocturne_fontset`, `nocturne_fontset_home`, `netflix_home`, `ResourceShapeTests`: **23/23 PASS**, včetně přesného obnovení předchozího Arial a původní lambda‑routes.
- `python scripts/verify_release.py`: `version=2.1.0`, `runtime_files=49`, SHA-256 `5419786d60c287970b8a9250372bdc2efd90fd30354b35504f0e5635fa1876b9`, `exit 0`; `git diff --check`: `exit 0`.
- Tato release-inventory kontrola vychází z tracked HEAD. **Nový scope a layout zatím nejsou commitnuté**, proto výše uvedený dočasný inventární ZIP není vydávaným Nocturne instalačním archivem a nesmí se tak označovat. Dokumentace README je aktualizována o nový default a scoped font; verze se beze schváleného release nemění. Nebyl vytvořen merge, push, tag ani release hlavního Kodi profilu či reálných účtů.

Níže ponechaná A/B evidence popisuje baseline před touto produkční fontset implementací.

## Stabilní, identický stav na obou stranách

Původní mockup má statický hero `Příliš žluťoučký kůň` a současně fokus na `Tiché místo`. Schválená interakce však vyžaduje hero podle fokusu. Korektní A/B proto používá jediný logicky konzistentní stav **hero i první fokusovaná karta = Tiché místo**. Název, metadata, dlouhý plot, populární karty a všechna ostatní pravidla původní předlohy zůstávají zachována.

Obě strany obsahují:

- `2026 • 8.4 • Drama / Mysteriózní` v reálném English profilu; český a slovenský runtime používá ověřené `8,4`;
- watchlist `Tiché místo / Duna / Matrix / Interstellar / Blade Runner / Inception`;
- Populární filmy `Temno / Oppenheimer / Tropy / Arrival / Duna II / Tenet`;
- identické lokální artwork soubory `photo-1/2/3/5.jpg` odpovídající `--p2/p3/p4/p6`;
- průhledný fallback pro nedostupný `--p5` na kartách Interstellar a Oppenheimer. Server vrací reálné HTTP 404, takže žádná jiná fotografie není vydávána za původní asset.

Původní adresa `--p5` vrací chybu také ve zdrojové galerii (`net::ERR_BLOCKED_BY_ORB`). Fotografie `photo-5.jpg` pro Blade Runner/Tropy je skutečný stažený zdroj `--p6`, 360×240 px. Placeholder asset byl změněn na plně průhledný pixel, takže chybný artwork odkrývá správný backdrop místo šedého obdélníku. Titulek karty stále drží `card-shade.png`.

## Měřená geometrie

rozměry jsou přepočteny z 720p Kodi mřížky do skutečných pixelů 1920×1080. Hodnoty reference pocházejí z DOM `getBoundingClientRect`, hodnoty Kodi z XML a reálného nativního snímku.

| Prvek | Referenční CSS/DOM | Nativní Kodi |
| --- | --- | --- |
| První řada | `y=624` | `y=624` |
| Druhá řada | `y=864` | `y=864` |
| Karet v každé řadě | 6 | 6 |
| Výška karty | `180 px` | `180 px` |
| Šířka karty | `291,492 px` | `291 px` — delta `0,492 px` |
| Mezera mezi kartami | `15 px` | `15 px` |
| Vnější fokus | `x=37,5, y=613,5` | `x=37,5, y=613,5` |
| Velikost fokusu | `312,492×201 px` | `312×201 px` |
| Fokus druhé karty | grid `x=229` | grid `x=229`, ověřeno `Right` |
| Primární akce | `x=48, y=519, 222,867×54` | `x=48, y=519, 223,5×54` |
| Trailer | `x=279,867, y=519` | `x=280,5, y=519` |
| První řádek plotu | končí `aktualizuje` | končí `aktualizuje` |
| Primární text | kompletní `Najít na Webshare` | kompletní, `textoffsetx=30`, `textwidth=149` |
| Navigace | bez elips | `width=auto`, bez elips |

Původní fokus má `outline:3px` plus `outline-offset:4px` a radius `3px`. Kodi používá globální overlay `5401`, protože vnější rámeček v `focusedlayout` renderer ořezával. Má průhledný střed a separátní PNG radius. Primární a sekundární akce používají PNG radius odpovídající zdrojovému `border-radius:4px`.

Kicker, hero, popisky, tlačítka i `zobrazit vše ›` jsou lokalizované. Neaktivní navigace používá odstín odpovídající zdrojovému `opacity:.62`.

## Nativní důkaz bez OS taskbaru

Akceptovaný běh:

`C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-printwindow-ab-03`

Výsledek: **18/18 PASS**, `exit 0`, **34 loopback requestů**. Snímky jsou získané přes read-only Win32 **`PrintWindow(PW_CLIENTONLY | PW_RENDERFULLCONTENT)`** po ověření vlastního foreground okna. Nebyl použit `SetWindowLongPtrW`, `WS_POPUP`, `SetWindowPos`, nelze tedy mluvit o skrytí okna nebo taskbaru změnou jeho stylu.

Kontrola `reference_fullscreen_has_no_os_taskbar` prošla luminancí spodních 30 px. Obraz je celých **1920×1080**, bez Windows taskbaru; druhá řada karet není ořezaná.

Kontrolované snímky:

- `nocturne-six-visible.png`: identická data, hero, fokus a `6+6` karet;
- `nocturne-second-card-focus.png`: po `Right` přesun fokusu na `x=229` a aktualizace hero;
- `nocturne-second-rail-focus.png`: po `Down` přechod na naplněnou public kategorii, nikoli skrytou watchlist.

## A/B obraz a reálné rozdíly

- Porovnání: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\matched-ab-comparison.png`;
- zvětšené karty: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\matched-card-crops-2x.png`;
- zvýrazněný diff ×3: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\matched-ab-diff-x3.png`;
- strojová měření: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-nocturne-compare\matched-ab-metrics.json`.

MAE kanálů RGB, stupnice `0–255`:

| Oblast | MAE |
| --- | ---: |
| Hlavička | 8,289 |
| Hero | 16,222 |
| První řada | 23,248 |
| Druhá řada | 22,074 |
| Spodních 32 px | 4,157 |
| Celý obraz | 16,478 |

Hodnota není vydávána za obecné pixelové „PASS“. Zvětšené výřezy dokazují **shodný obsah i crop jednotlivých karet**; zbylý diff obsahuje rozdílné font metriky/hinting a scaler DirectX versus Chrome. Rozměrové a datové chyby byly odstraněny výše uvedenými úpravami. Zpráva tedy dokládá 1:1 vizuální směr, kompozici, data, crop i měřenou geometrii, nikoli neplatný dogmatický závěr o bitově identickém font antialiasingu.

## Doplňující iterace subpixelového sladění

Po prvním shodném A/B byl rozdíl analyzován znovu, pouze bez dopadu na produkci. Výsledky jsou separátní větev experimentů, nikoli nový globální fontset:

- Fractional `itemlayout/focusedlayout width=204.333333` a správná šířka řady `1216`: celkový MAE **16,478 → 15,446**. Srozumitelně šlo o přesnou CSS hodnotu `(1216−5×10)/6 + 10`, kterou Kodi skutečně podporuje.
- Samostatné globální fokusové overlay pozice `25/229/434/638/842/1047`. Test `test_focus_frame_uses_fractional_pitch_position_for_last_card` nejprve prokázal původní hodnotu 1045 místo správné 1047.
- Sladění opacity a fontových velikostí snížilo MAE na **15,090**. Poslední textový rendering vizuálního layoutu je `15,091`.
- Změna 360px dat za na pravou 780px variantu MAE dále nezlepšila (**15,522** místo aktuálních 15,446). Nejde primárně o rozlišení assetu.
- Pouze v uživatelem schváleném **izolovaném Estuary klonu** bylo dovoleno ověřit vlastní `Nocturne` fontset. Původní fontset addonů v Kodi 21.2 postačuje jen pro poskytování souborů na existující aliasy; neposkytuje nové aliasy bez Font.xml aktivního skinu.
- Nejlepší izolovaná varianta `nocturne-fontset-isolated-04`: celkový MAE **14,572**, hlavička **7,768**, hero **14,607**, řady **20,637 / 18,501**. Rozměry titulku byly `286×41 px` proti `285×42 px`; vertikální korekce ~25 px snížila hero z `16,511 → 14,607`.
- Navazující zvětšení card/rail/action textu vedlo na horší **14,771**, proto nebylo zvoleno jako release.

Celkové zlepšení je `16,478 → 14,572` (−11,6 %). Nebyl dokázán bitově identický obraz: největší zbylá chyba je v hintingu a scaleru. Fontset má navíc vliv i na ostatní prvky aktivního skinu, proto **není automatickou produkční součástí** a aktuální Classic zůstává beze změny. Dočasná acceptance se po experimentu vrací na `lookandfeel.font=Default` a původní produkční Nocturne.

## Ověření dodání

- Kompletní offline sada: **717/717 PASS (3 skipped), exit 0**, 78,369 s.
- Cílené window/Webshare/resource kontroly včetně nového locale a průhledného placeholderu prošly.
- `resource.language.cs_cz → cs-CZ`, `sk_sk → sk-SK`, `en_gb → en-US` má samostatný regresní test.
- České/slovenské metadata `8,4`, anglická `8.4` mají samostatný regresní test.
- `python scripts/verify_release.py`: `version=2.1.0`, `runtime_files=49`, SHA-256 `87aa619f2b6b54064286abf7376e7eb003ee40bae585f825f6d6b0e1c8e3cedd`, `exit 0`.
- `git diff --check`: `exit 0`.

Nebyl vytvořen commit, merge, push, tag, release ani nový instalační archiv. Kompletní nativní matice ostatních obrazovek musí být při release přípravě spuštěna znovu na novém archivu; tato zpráva je specifická pro vizuální Nocturne Home A/B.
