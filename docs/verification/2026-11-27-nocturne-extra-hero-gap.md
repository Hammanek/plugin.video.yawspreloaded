# Nocturne — dodatečná mezera nad Můj watchlist

> **Aktuální rozšíření:** navazujícím uživatelským krokem bylo další odsazení **7 grid px = 10,5 px nahoru**, tedy celkem **25,5 obrazového px** proti původní poloze. Finální kontrola i rohové spoje beze zdvojené průhlednosti jsou v [ověřené finální geometrii](2026-11-27-final-layout.md). Hodnoty 12 px níže zůstávají mezistádiem průběžných vizuálních iterací.

Datum: 2026-11-27. Finální stav rozvíjí přirozené nativní texty, `YAWSP`, Nocturne fontset a předchozí zvětšení mezery o dalších 6 obrazových px.

## Výsledek

Všechny prvky hero obsahu nad první řadou jsou posunuté o další **4 grid px = 6 obrazových px nahoru**, tedy o **12 px proti původní poloze**. Logo, navigace, názvy řad, karty, focus frame, font a obsah zůstávají beze změny.

| Prvek | Původní grid Y | Finální grid Y |
| --- | ---: | ---: |
| Kicker | 186 | 178 |
| Aktivní hero titulek | 204 | 196 |
| Fallback titulek | 207 | 199 |
| Metadata (aktivní / fallback) | 270 / 271 | 262 / 263 |
| Plot (aktivní / fallback) | 295 / 299 | 287 / 291 |
| Akce | 346 | 338 |
| Ikona přehrání | 359 | 351 |

I dynamické `_update_action_buttons()` používá pro Trailer `y=338`, takže se po načtení karty nevrací na nižší pozici. Přirozené vykreslení Nocturne fontem není změněno: titulek je **jeden přirozený text bez dalšího trackingu**, jeho inkoust má **294 px** přirozené šířky a x=49. Aktuální inkoustový vrchol je y=326, metadata y=404 a první/druhý řádek plotu y=442/469. Posun je expresivně uživatelsky požadovaný, nikoli snaha vynutit dřívější DOM vertikální souřadnice.

## Ověření

- Statická/runtime kontrola souřadnic: **33/33 OK** po RED testu starých pozic.
- Úplná offline sada: **757 testů, OK (3 skipped), 79,988 s, exit 0**; log `.superpowers/sdd/2026-11-27-nocturne-extra-hero-gap/full-suite.log`.
- Finální izolovaný Kodi 21.2 / Estuary: `nocturne-extra-gap-restored-navigation`, **26/26 PASS**.
- V logu není Python exception. Aktivní font během okna je `Nocturne`, po zavření se obnoví přesně `Default`.
- `verify_release.py`: version 2.1.0, tracked-HEAD inventory runtime_files=49, SHA-256 `36d37465df6d633e33763c751aaf8d98ebd908fd37a8e42cb06e587b37efb90c`, exit 0. `git diff --check` prošel (pouze CRLF varování).
- Finální snímek: `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs\nocturne-extra-gap-restored-navigation\nocturne-six-visible.png`.

Během experimentů s nestabilní pozdější vstupní sekvencí byly vyzkoušeny explicitní snapshot pozice, obnovení fokusu a ruční horizontální krok. Ruční horizontální krok způsobil v Kodi dvojitý posun a všechny navigační experimenty byly odstraněny. Akceptovaný poslední běh používá původní produkční navigaci, nikoli tyto odmítnuté pokusy. Izolovaný harness čeká podmíněně na přesný cílový fokus, bez nového produkčního časovače.

Nebyl použit hlavní Kodi profil, reálný účet ani produkční služba. No commit, merge, push, tag, release nebo instalátor. Tato zpráva není vydání ani tvrzení o bitově identickém DOM rasteru.
