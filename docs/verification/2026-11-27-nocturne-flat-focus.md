# Nocturne — bílý focus z plochých geometrických proužků

> **Pozdější uživatelská volba:** potvrzení jednotné 3px rastrové tloušťky bylo dalším experimentem, ne definitivním vzhledem. Aktuální provedení je [jemnější 1-grid průsvitný obrys s přibližně 72 % opacity](2026-11-27-nocturne-soft-inner-focus.md). Geometrie 2 grid px níže zůstává historií samostatné kontroly nerovnoměrné rasterizace.

Datum: 2026-11-27. Finální implementace zachování přírodní bílé bez černého rámečku a řeší i obavy z roztažení nízkorozměrné bitmapy.

## Proč ne obrysové PNG

Dočasný 32×32 `card-focus.png` byl odstraněn. V produkčních Python/XML souborech už na něj neexistuje reference. Nová varianta **nemá žádný vlastní obrysový bitmapový asset**, tedy ani rozlišení, které by se při zoomu rozostřovalo.

Kodi WindowXML nedeklaruje CSS `border`. Místo něj se používá povolená nativní cesta: čtyři `image` kontroly s plnou texturou **Estuary `colors/white.png`**, barevným tónem **`#F6F6F7`** a `aspectratio=stretch`. Jde o běžný stejný mechanismus barevných ploch používaný samotným Estuary. Nekopíruje žádné složité pixely ani obrys.

## Geometrie

Tloušťka je **2 grid px** a obrys je uvnitř původní karty **194×120**, ne jako větší rámec kolem ní. Na výsledné obrazovce je to **stejné 3 px na všech čtyřech stranách**, viz měření níže.

| ID / část | x | y | width | height |
| --- | ---: | ---: | ---: | ---: |
| 5401 / horní | 32 | 416 | 194 | 2 |
| 5402 / dolní | 32 | 534 | 194 | 2 |
| 5403 / levá | 32 | 416 | 2 | 120 |
| 5404 / pravá | 224 | 416 | 2 | 120 |

Svislé proužky mají width=2; vodorovné height=2. Pravý proužek začíná na x=224, aby jeho vnější okraj skončil přesně na gridové hraně karty; spodní začíná na y=534 a rovněž končí na gridové hranici karty. První karta má levý okraj x=48 obrazových px a střed zůstává průhledný. Druhá viditelná řada používá stejné x/y geometrii s posunem **160 grid px**. Dynamická pozice sloupců je `32, 236, 441, 645, 849, 1054` a všechny čtyři proužky se skryjí, když není vybraná platná karta. `NetflixHome.xml` a `NetflixFontsetHome.xml` mají shodnou definici. Fotografie ani text se nezměnily.

## Měření stejné tloušťky v pixelech

Při škálování gridu 1,5 způsobovalo provedení s tloušťkou 1 grid px různý počet pixelů podle okraje. Výstupní kontrola skutečných barev RGB ukázala horní a levou stranu **2 px**, spodní a pravou **1 px**. Přechod na 2 grid px odstranil právě tento nesoulad:

| Strana | Plně bílá úroveň RGB #F6F6F7 | Skutečná tloušťka |
| --- | --- | ---: |
| Horní | y=624–626 | **3 px** |
| Dolní | y=801–803 | **3 px** |
| Levá | x=48–50 | **3 px** |
| Pravá | x=336–338 | **3 px** |

Vzorek horní a dolní strany pokrýval 240 sloupců, vzorek levé a pravé strany 90 řádků. Počítány byly pouze pixely s přesnou RGB hodnotou bílé linky, nikoli odhad tloušťky z odchylek barevné fotografie. Deklarované `width/height` tedy bylo ověřeno nejen staticky, ale i měřením nativního rasteru.

## Skutečný důkaz v Kodi

- Kontrola všech rozměrů XML, barvy a runtime pozic: **21/21 OK**. Také se kontroluje absence původního `card-focus.png`.
- Izolovaný `nocturne-uniform-border`: **26/26 PASS**.
- Druhá karta má `selected=1, xy=[236,416]`; původní navigace a Matrix/Interstellar fungují. `Nocturne` je aktivní během okna a původní font se obnoví až po zavření.
- V logu není Python exception ani chyba zdroje. Snímek skutečně vykazuje čistou bílou linku uvnitř karty, bez vnějšího černého rámečku.
- Finální screenshot: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-uniform-border\nocturne-six-visible.png`.

Po sjednocení tloušťky prošla úplná sada `python -m unittest discover -v`: **757 testů, OK (3 skipped), 86,320 s, exit 0**. Log pro tuto konkrétní variantu: `.superpowers/sdd/2026-11-27-nocturne-focus-mockups-and-gap/full-suite-uniform-border.log`.

Ranná kontrola zachytila překlep `</posx>` místo `</posy>` v jednom novém XML řádku a neplatný XPath v novém testu; obojí bylo opraveno před úspěšnou sadou a snímkem. Původní runtime implementace tím není nahrazena neověřeným buildem.

Úplná offline sada `python -m unittest discover -v`: **757 testů, OK (3 skipped), 99,253 s, exit 0**. Log je `.superpowers/sdd/2026-11-27-nocturne-focus-mockups-and-gap/full-suite-flat-focus.log`. `verify_release.py` a `git diff --check` prošly.

Nebyl změněn hlavní Kodi profil, použit žádný reálný účet, produkční služba, commit, merge, push, tag, release ani instalátor.
