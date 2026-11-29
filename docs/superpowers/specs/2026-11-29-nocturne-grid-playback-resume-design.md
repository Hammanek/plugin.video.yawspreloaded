# Nocturne vertikální mřížka a návrat po přehrání

**Stav:** vertikální grid a paměťový playback-return jsou implementovány v lokální větvi 2.3.0 a prošly automatizovanými regresními testy a nezávislým read-only review. Nativní vizuální akceptace kolečka, mřížky, detail Back a skutečného ukončení videa v Kodi nadále čeká na uživatele; tato specifikace sama ji neprohlašuje za splněnou.
**Východí bod:** lokální release 2.2.4, commit `2a2202a`
**Předpokládaná nová verze:** minor release 2.3.0, protože jde o uživatelsky viditelnou změnu navigace

## Schválený uživatelský záměr

1. Odstranit horizontální posouvané řady karet.
2. Zachovat šest karet na řádku a zobrazit více řad pod sebou.
3. Posouvat celý obsah svisle, ne jednotlivé pásy.
4. Podporovat kolečko myši, klávesnici a viditelný svislý posuvník.
5. Po skončení nebo zastavení přehrání obnovit přesnou původní obrazovku,
   detail, řadu, kartu, fokus a svislou pozici v UI.

Obnova pozice v UI nemění existující resume-policy přehrávače; čas videa
nadále řeší Kodi a Webshare handler.

## Prokázané příčiny a nativní omezení

- Přehrávání z Nocturne dnes zavolá `_close_once()`
  (`yawsp_app/netflix_window.py:1731-1732`). `netflix_home.run()` následně
  uzavře prostředky a publikuje `exited` (`netflix_home.py:100-116`).
  Nejsou zachovány instance controlleru, prezentace ani GUI. Příčinou resetu
  tedy není chyba nativního fokusu.
- Kodi 21.2 nemá v `GUIControlFactory` typ `scrollgroup`. Samotný nativní
  `scrollbar` vydává `GUI_MSG_PAGE_CHANGE`, nikoli automaticky celý Python
  viewport. `CGUIBaseContainer.OnMouseEvent()` navíc spotřebuje kolečko nad
  horizontálním listem a posouvá tento list, ne okno.
- Z těchto důvodů nemá být dalším horizontálním listem ani maskovaným
  horizontálním panelem nahrazena mřížka. Dnešní model šesti nativních listů
  je pro schválený záměr nevhodný.

## Rozložení a vzhled

- Horní navigační lišta zůstává připevněná na `y=22` jako dosud.
- Pozadí a stín zůstávají na celou obrazovku. Posouvá se pouze obsah pod
  navigační lištou: hero, metadata, popis, CTA, nadpisy kategorií a karty.
- Dnešní hero začíná pod navigační lištou; bounded textbox zůstane
  `min=45/max=68` v klasické variantě a `min=41/max=62` v Nocturne.
  Autoscroll `3000/6000/10000` zůstane. Neměnit úspěšnou geometrii textu
  z 2.2.4 kromě přičtení offsetu stránky.
- Každá kategorie má vlastní nadpis a za ním jednu nebo více řad mřížky.
  Prázdné watchlist-kategorie se na Home nadále přeskakují. Chybové, prázdné
  a načítací stavy zůstávají čitelné a retry použitelný.
- Mřížka má šest sloupců při stávajících rozměrech karty 194×120 a stejném
  rozestupu jako v 2.2.4. Poslední neúplná řada je zarovnaná vlevo; karty se
  neroztahují.
- Fokus je dosavadní nenápadný čtyřdílný rámeček. Karta a hero se musí shodovat
  bez ohledu na myš, klávesnici, odposlech asynchronního načtení nebo scroll.
- Při přetečení je na pravém okraji úzký track a dobře viditelný thumb.
  Nepřekrývá karty. Bez přetečení se skryje.
- Žádné nové barvy, fonty, animované přechody ani další timer.
  Zachovat přístupný kontrast a kompletní viditelnost fokusu pod připevněnou
  lištou.

## Model viewportu místo horizontálních listů

Nový čistý model vytvoří neměnný seznam vizuálních bloků:

- hero;
- nadpis kategorie;
- každá řada až šesti karet, případně stavová řada kategorie.

Virtuální obsah je jediný zdroj souřadnic. Python pool viditelných nativních
`image`/`button` prvků vykresluje pouze bloky protnuté s viewportem. Neobsahuje
žádný nativní horizontální list, který by mohl spotřebovat kolečko pro
horizontální pohyb.

- Kolečko posune obsah o jednu řádkovou jednotku nahoru/dolů.
- PageUp/PageDown posune obsah o viditelnou výšku s omezením na rozsah.
- Šipky pohybují kartou v mřížce podle vizuálního sloupce a řádku. Pohyb z
  krátké poslední řady vybere nejbližší dostupnou kartu; nepřeskakuje tajně
  do jiné kategorie.
- Jakákoli volitelná akce je dostupná klávesnicí i myší. Kliknutí na kartu
  používá identitu svázanou s jejím aktuálním slotem; po scrollu se stará
  vazba nesmí použít pro jiný film.
- Fokus na řadě mimo viewport nejprve posune viewport tak, aby celá karta byla
  vidět. Horní navigace zůstává vždy dostupná.
- Model omezuje offset na `[0, max_scroll]`; žádné hodiny ani poll cyklus.
  Změny modelu invalidují pouze dotčenou prezentaci.
- Původní `Container(<id>).Column` logika se na nové button-sloty nepoužije.
  (`getSelectedPosition()` pak není zdroj identity mřížky.)
- Operační drain zůstává výhradně na stávajícím `59999`; nevzniká nový layout
  control ani `Timer`.

## Načítání a zámky

Zdroje zůstávají líně načtené. Řádky, které se dostanou do nebo těsně před
viewport, vyžádají pouze dosud nenačtený zdroj přes existující generačně
ohráničeného koordinátora. Scrolling nesmí spouštět nový request při každé
jednotce pohybu.

Pozdní výsledek:

1. musí projít stejnými lifetime/source/intent generacemi jako dosud;
2. nahradí pouze odpovídající kategorii;
3. zachová vybranou identitu `(media, media_id)` a nejbližší bezpečný fokus;
4. přepočítá virtuální bloky a omezí starý offset;
5. nespustí přehrávání ani nový request kvůli samotnému vykreslení.

Controller drží metadata již stažených karet; nativní GUI pool má pevnou,
omezenou velikost podle viewportu. Nenatahuje se podle počtu všech karet.

## Návrat po přehrávání

Před `PlayMedia` se v paměti on-demand skriptu uloží prezentační snapshot:

- controller screen, immutable rails, vybrané identity a omezená historie;
- `detail_card`, `detail_origin`, kontext řady/epizod;
- pozice jednotlivých kategorií, hledání a stránkování;
- fokus akce/karty a nový grid offset.

Snapshot nesmí obsahovat logger, poskytovatele, GUI control, lock, thread,
session ani monitor. Nezapisuje se do Window Properties, souborů ani logu.
Karty zůstávají existujícími immutable hodnotami; nový okenní objekt dostane
nového poskytovatele a nový koordinátor.

Playback-return koordinátor je deterministický stavový automat:

- `PlayMedia` je dosud povolen pouze pro owned `action=play` URL;
- aktivace zůstává vlastněná během čekání a přehrávání, nepublikuje se předčasně
  `exited`;
- `onPlayBackStarted` potvrdí skutečný začátek;
- následné `onPlayBackStopped` nebo `onPlayBackEnded` právě jednou obnoví
  snapshot v novém okně;
- `onPlayBackError` a selhání startu neobnovují okno v nekonečné smyčce;
- abort Kodi vždy ukončí čekání a uklidí prostředky;
- manuální zavření obnoveného okna obvyklým způsobem publikuje `exited`;
- znovu se automaticky nespustí médium ani kliknutí.

Čekání běží v on-demand vstupním skriptu, nikoli jako nový service. Injektovaný
monitor/hodiny umožní otestovat start→stop/end, chybu a abort bez reálného
přehrávání a časového závodu.

## TDD a přijímací kritéria

Před implementation změnami vzniknou selhávající testy pro:

1. šest sloupců, neúplnou řadu a pořadí kategorií;
2. PageUp/PageDown, kolečko a clamped range;
3. šipky v krátké poslední řadě a viditelný fokus po automatickém scrollu;
4. hover/click identity po výměně obsahu viditelného slotu;
5. chybějící kategorii, prázdnou kategorii a pozdní asynchronní výsledek;
6. absence horizontálních listů a nového Timeru/layout control;
7. zachování bounded plot geometrie v XML a runtime;
8. snapshot bez poskytovatele/runtime/GUI a obnovení detailu/karty/offsetu;
9. playback start→stop a start→ended, chybu, abort a přesně jeden exit;
10. zakázání replay a zastaralého snapshotu po běžném zavření.

Poté projdou cílené testy, celá Windows sada, nezávislé review a kontroly
archivu. Native/visual akceptace mřížky, kolečka a skutečného ukončení videa
zůstává uživatelským akceptačním krokem v Kodi; samotné mock testy ji
neprohlašují za ověřenou.

Chráněné dokumenty `2026-11-26-netflix-alternative-ui*.md`, instalační ZIPy
ani uživatelské privátní údaje nebudou součástí commitu. README, verze a
instalační dokumentace se upraví až v release commitu po funkčním dokončení.
