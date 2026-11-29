# Nocturne — finální geometrie hero bloku a průsvitných rohů

Datum: 2026-11-27. Finální vizuální stav po uživatelských úpravách: výraznější odsazení hero obsahu a rohové spoje bez zdvojeného alpha vrstvení.

## Posun hero bloku

Všechny texty a akce nad `Můj watchlist` jsou posunuty o dalších **7 grid px = 10,5 obrazového px nahoru**. Kodi umisťuje data na celé grid jednotky, proto to je nejbližší krok k požadovaným deseti obrazovým pixelům. Celkové odsazení proti původní poloze je **25,5 px**.

| Prvek | Aktivní layout Y | Fallback Y |
| --- | ---: | ---: |
| Kicker | 169 | 169 |
| Titulek | 187 | 190 |
| Metadata | 253 | 254 |
| Plot | 278 | 282 |
| Akční tlačítka a Trailer | 329 | 329 |
| Ikona přehrání | 342 | 342 |

Aktivní i fallback XML mají tytéž hodnoty. Dynamické `_update_action_buttons()` používá pro Trailer `y=329`. Čáry, karty, hlavička `YAWSP`, fontset Nocturne a přirozený text se nikam jinam nemění. Pozice hero titulku zůstává stále přirozeným `WindowXML` textem, nikoli rozděleným textem podle písmen.

## Rohy bez zdvojené průhlednosti

Vertical strips (left/right) retain width **2 grid px**. Top and bottom horizontal strips have **width 190** and **start at x+2** instead of width 194 at x.

- left vertical edge ends at `x+2`, where top/bottom horizontal strip starts;
- right vertical edge begins at `x+192`, where top/bottom horizontal strip ends;
- the color/tone of every section remains **#F6F6F7** with **B8F6F6F7 ≈ 72 % opacity**.

Closed boundaries meet; they do not form a shared pixel surface where translucent strokes would be blended twice. This is implemented directly in native Estuary color-strip controls, **not by a custom PNG outline**. The second card's horizontal start changes accordingly to `xy=[238,416]` without moving its actual selection or rail navigation.

## Evidence

- Geometry, alpha encoding and all four exact join/rectangle contracts: **33/33** Nocturne/window tests and **21/21** border/window tests (crossing requirement subsets).
- `nocturne-final-layout-verified`: **26/26 PASS**. This valid acceptance covers the second card, row navigation, Matrix, Interstellar, font restoration and lack of Python exception in the log.
- Earlier 24/26 case `nocturne-final-layout` was retired as non-accepting due the same known delayed harness `onFocus` timing. The subsequent run changed no production code.
- `verify_release.py` and `git diff --check` both passed: **exit 0** with only existing Windows CRLF warnings.
- Final native screenshot: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-final-layout-verified\nocturne-six-visible.png`.

The older title detector is fixed to old crop bounds. Its latest bbox now overlaps part of the subsequently moving metadata line, so this report does not present that automatic bbox as evidence of a broken title shape or a new stretch. The accepted declaration is about actual XML coordinates and native screenshot/navigation proof, not a claim of bit-identical DOM raster.

Final full offline suite: **757 tests, OK (3 skipped), 80,030 s, exit 0** — log `.superpowers/sdd/2026-11-27-nocturne-focus-mockups-and-gap/full-suite-final-layout.log`.

No main Kodi profile, real account or production service was used. No commit, merge, push, tag, installer or release was created; all files remain uncommitted and non-released.
