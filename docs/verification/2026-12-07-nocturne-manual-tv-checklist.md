# Nocturne 2.3.3 — manuální fyzická TV/remote akceptace

Tento checklist je určen **uživateli s cílovou televizí a fyzickým dálkovým ovladačem**. Všechna výsledková pole začínají nezaškrtnutá. Agent fyzickou TV ani dálkový ovladač neobsahoval a žádný níže uvedený výsledek nepozoroval. Softwarová Kodi akceptace, unit testy, fixture nebo screenshot tyto kroky nenahrazují.

## Identifikace zkoušky

- Zařízení/TV: ______________________________
- Fyzický dálkový ovladač a způsob připojení: ______________________________
- Kodi build a skin: ______________________________
- Verze/SHA-256 instalovaného ZIP: ______________________________
- Datum a tester: ______________________________
- Instalace provedena běžným **Doplňky → Instalovat ze souboru zip**: [ ]
- Před zkouškou je doplněk spuštěn bez dočasných diagnostických hooků, fixture, testovacích služeb nebo debug nastavení: [ ]
- Původní profil/nastavení jsou zálohovány a Kodi po každém bloku lze běžně zavřít: [ ]

**Bezpečnost:** použijte běžné čtení katalogu a jeden bezpečný dostupný soubor. Neprovádějte mazání historie, Watchlist/fronta/watched/download mutace ani účetní změny jen pro vyplnění checklistu. Běžné přehrání může mimo popsané akce zapsat standardní playback historii; skutečný stav účtu se bez samostatné kontroly neodhaduje.

## 1. Šipky, OK a Back

- [ ] Jedno stisknutí šipky pokaždé posune fokus právě o jeden očekávaný krok; nevzniká dvojkrok.
- [ ] Horní menu lze projít oběma směry: Domů, Filmy, Seriály, Můj seznam, Hledat, Fronta, Historie, Nastavení.
- [ ] Fokus je po každém kroku celý viditelný, není skrytý mimo obrazovku a odpovídá zvýrazněné kartě/řádku.
- [ ] Jedno OK na filmu otevře právě jedno Webshare hledání, bez mezikroku a bez druhého dotazu.
- [ ] Jedno OK na seriálu projde postupně sezóna → epizoda → soubory; OK se nepropaguje do nechtěného přehrání.
- [ ] Jedno OK na souboru spustí právě jedno přehrání; samotný první vstup není spolknut ani neprovede dvě akce.
- [ ] Back se vrací po vrstvách soubory → epizody → sezóny → původní výběr, bez cyklu a nového zbytečného hledání.
- [ ] Back z utility Search se vrátí do původního hledání; nevznikne smyčka Search ↔ utility.
- [ ] Fronta a Historie se jedním OK otevřou právě jednou a nezačnou přehrávat první položku.
- [ ] Po opakovaném rychlém střídání směrů a OK zůstane fokus použitelný a neaktivuje se jiný objekt, než je viditelně vybraný.

Pozorované odchylky (obrazovka, control/popisek, přesná sekvence): ______________________________

## 2. Opakování a podržení tlačítek

- [ ] Krátké rychlé opakování šipky nahoru/dolů nepřeskakuje neviditelně dvě položky najednou.
- [ ] Podržení šipky nahoru/dolú opakuje pohyb plynule a po uvolnění se pohyb zastaví na viditelné položce.
- [ ] Podržení šipky vlevo/vpravo v horním menu nezpůsobí dvojkrok po uvolnění.
- [ ] Podržení OK na filmu/souboru nevyvolá dvojí hledání nebo dvojí přehrání.
- [ ] Krátké druhé OK po uvolnění prvního OK provede pouze novou zámýšlenou akci, nikoli zpožděné echo předchozí akce.
- [ ] Podržený Back neuzavře více vrstev, než odpovídá skutečně doručeným opakováním, a neuzamkne následný vstup.
- [ ] Rychlá změna směru během načítání zachová novější uživatelský cíl; pozdní dokončení fokus neukradne.

Poznamenejte skutečné chování a četnost opakování, nepředpokládejte univerzální časování `250 ms`: ______________________________

## 3. CTA, načítání, prázdné stavy a obnova

- [ ] Všechna viditelná primární tlačítka/CTA lze dosáhnout šipkami a aktivovat jedním OK.
- [ ] **zobrazit vše ›** otevře správnou původní řadu a po dokončení obnoví původní kartu, fokus a pozici.
- [ ] Při opačném dokončení dvou načítaných řad zůstane novější top-nav/CTA fokus a správný hero.
- [ ] Během loading jsou karty/CTA inertní; OK nespustí duplicitní dotaz, mutaci nebo přehrání.
- [ ] **Zkusit znovu** po chybě obnoví právě chybnou řadu se stejným dotazem/stránkou/řazením, jedním OK.
- [ ] Search error ponechá Frontu, Historii a Nastavení dostupné; tyto utility fungují nezávisle.
- [ ] Přechod Nastavení → Back při pending readu obnoví potřebná čtení a nezůstane trvalý loading.
- [ ] Návrat z Nastavení po úspěšném dokončení zbytečně nenačítá nezávislé hotové řady znovu.
- [ ] Stabilní prázdná řada se šipkami přeskočí oběma směry; fokus neskočí na inertní status a OK nic neaktivuje.
- [ ] Částečně zaplněná poslední řada má zachované sloupce a každý fokus odpovídá správné kartě.
- [ ] Po zavření a novém spuštění Nocturne vznikne pouze jedno okno/vlastník a vstup funguje normálně.

Pozorované odchylky: ______________________________

## 4. Posouvání obsahu

- [ ] PageUp/PageDown (pokud je ovladač/mapování nabízí) změní viditelnou pozici a následné OK aktivuje právě aktuální objekt.
- [ ] Opakované PageDown/PageUp projde začátek i konec obsahu bez ztráty fokusu nebo stale-slot aktivace.
- [ ] Posuv obsahu kolečkem/příslušnou funkcí zařízení odpovídá směru a následný fokus je stále viditelný.
- [ ] Skutečný drag viditelného scrollbaru změní offset souvisle s tažením; nejde o pohyb vyvolaný PageDown.
- [ ] **První samostatný klik do trough scrollbaru** změní pozici očekávaným směrem; nejprve se nepoužije stará pozice z předchozího dragu.
- [ ] Následný druhý trough klik a další drag fungují nezávisle a neaktivují kartu/médium místo scrollbaru.
- [ ] Po každém drag/trough/wheel/Page kroku odpovídá zvýrazněný slot stejnému objektu, který se po OK otevře.
- [ ] Záznam rozlišuje první a opakovaný trough klik; jeden úspěch se nepoužívá jako důkaz ostatních.

Pozorované offsety/pozice a přesná první sekvence drag → trough: ______________________________

## 5. Fonty, čitelnost a rendering na cílové TV

- [ ] Domů: nadpisy, CTA, popisky a fokus jsou na běžné pozorovací vzdálenosti čitelné.
- [ ] Filmy/Seriály/mřížka: dlouhý název se ořezává bez překryvu sousední karty a fokus je zřetelný.
- [ ] Chybějící název public/testované položky zobrazí lokalizovaný fallback, ne prázdné nečitelné tlačítko.
- [ ] Dlouhý souborový název lze na fokusovaném řádku číst posouváním; velikost souboru zůstává vpravo.
- [ ] Detail má čitelný popis, nejvýš třiřádkový omezený textbox nepřekrývá tlačítka a delší text lze posouvat.
- [ ] Hero/CTA fallback u položky bez plného hero obsahu je viditelný a fokusovatelný.
- [ ] Malé i velké písmo/zoom/TV overscan nezpůsobí useknutí CTA, fokusu ani důležitých statusů.
- [ ] Po otočení/případné změně rozlišení nebo windowed/fullscreen režimu zůstane scrollbar a obsah použitelný; výsledek popište zvlášť pro každou konfiguraci.
- [ ] Použitý font/layout je skutečně zaznamenán: ______________________________

Pozorované překryvy, nečitelnost, rozdíly rozlišení/DPI: ______________________________

## 6. Reálný provider playback — bez fixture

Pro tento blok nepoužívejte `LOCAL_MEDIA_FIXTURE`, náhradní URL, testovací stream ani volání privátních callbacků. Pokud se video skutečně nespustí, označte přesný blocker a Stop/Ended neprohlašujte za ověřené.

- [ ] Obyčejný soubor z existujícího Webshare výsledku se po jednom OK skutečně začne přehrávat.
- [ ] Je vidět skutečné video, slyšitelný obraz/zvuk podle obsahu a postupuje přehrávaný čas; samotný `Started` dialog není dostatečný důkaz.
- [ ] Během přehrávání není vytvořeno druhé Nocturne modální okno a médium se nespustí dvakrát.
- [ ] Jeden viditelný **Stop** zastaví médium a obnoví přesně původní obrazovku, souborový řádek a svislou pozici.
- [ ] První šipka a Back po Stop fungují na obnoveném původním řádku; není potřeba druhé hledání.
- [ ] Po Stop se médium samo znovu nespustí a nevznikne nový modal/worker, který by blokoval vstup.
- [ ] Obnovení po Stop fungují i pro původní kartu/detail, pokud byl playback zahájen z této cesty.

### Natural Ended — samostatný výsledek

- [ ] Při skutečně hrajícím provider videu byla bezpečně použita běžná viditelná seek kontrola Kodi a posun byl skutečně proveden.
- [ ] Přehrání skončilo přirozeně **bez Stop/Alt+F4**; nebyl vyvolán umělý `Ended`, useknut stream ani použit local fixture.
- [ ] Po natural Ended se obnovila přesně původní obrazovka, objekt/řádek, fokus a svislá pozice.
- [ ] První šipka a Back po Ended fungují a nedochází k replay, novému hledání nebo druhému modalu.
- [ ] Skutečné délka/pozice před a po seek byly zapsány bez sdílení názvu, tokenu nebo adresy streamu: ______________________________

Pokud real playback nenastartoval nebo seek nebyl možný, zaznamenejte BLOCKED/INCONCLUSIVE a ponechte dependent pole nezaškrtnutá: ______________________________

## 7. Chyby a zotavení

- [ ] Chyba resolveru/linku ponechá původní souborový seznam otevřený, zobrazí bezpečnou zprávu a neprovede autoplay jiného řádku.
- [ ] Po chybě lze jednou zopakovat zámýšlenou operaci; nevzniknou dva souběžné pokusy ani zpožděná aktivace jiného výběru.
- [ ] Nedostupná síť/provider během načítání vede k použitelnému error/retry stavu, ne k nekonečnému loadingu.
- [ ] Rychlé Back nebo zavření během chyby/načítání neobnoví později již zavřené okno a nespustí médium.
- [ ] Po každém bloku lze Kodi běžně uzavřít; při dalším startu nezůstane testovací obsluha, worker, fixture ani dialog.
- [ ] Po skončení testu jsou obnoveny původní addon runtime, profil a `advancedsettings.xml`; výsledek porovnání: ______________________________

## 8. Závěr uživatele

- [ ] Všechna nezaškrtnutá pole a rozdíly byla přepsána do samostatného seznamu zbývajících limitů.
- [ ] Žádný software/unit/fixture výsledek nebyl použit k označení neprovedeného fyzického kroku za úspěšný.
- [ ] Výsledky obsahují přesné zařízení, Kodi/skin, ZIP identitu a reprodukční sekvenci každé odchylky.
- [ ] Byly zachovány pouze veřejné/redigované screenshoty a číselné stavy; žádné tokeny, účty, dotazy nebo privátní stream URL.

Celkový uživatelský verdikt a zbývající limity: ______________________________
