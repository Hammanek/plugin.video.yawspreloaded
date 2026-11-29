# Nocturne — DOM font a záporný tracking titulku

> **Ukončený experiment:** aktuální rozhodnutí uživatele je použít jeden přirozený nativní label a odstranit všechny glyph/GDI/SFNT metriky i vkládané unicode mezery. Aktuální stav je v `docs/verification/2026-11-27-nocturne-natural-labels.md`; tento dokument zachovává historii experimentu, nikoli současný implementační kontrakt.

**Stav:** uživatel výslovně zvolil iteraci `Použít DOM font a tracking`. Aktuálním úkolem je ověřit nativní glyph metriky a dorovnat titulek na oblast inkoustu referenčního DOM návrhu, nikoli pouze snížit globální MAE.

## Cíl a důkaz

- V izolovaném Kodi 21.2 / Estuary použít skutečné font metriky `width="auto"`, nikoli odhadované přírůstky mezi písmeny.
- Ověřit záporný letter-spacing ekvivalentu DOM `h2 font-weight:700; font-size:38px; letter-spacing:-1.33px` včetně jeho působení na skutečný DOM inkoust **285 px**.
- Nepovolí se deformace písma `aspect<1`, bitmapy vydávané za skutečné texty, odstranění textové dostupnosti či zásah do ostatních ovládacích prvků a routů.
- Zachovat už opravené geometrické korekce: `title y=207`, kicker `y=186`, titulky řad `385/544`, meta/1. řádek plotu, `linespacing=1.136`, padding tlačítek, světlé odkazy s kontrastním stínem, artwork a populární/fokus logiku.
- Pokračovat pouze po ověření kladných, použitelných a deterministických nativních glyph šířek.

## Zjištěná fakta z aktuálního spike

- Browser původní předlohy a explicitní Segoe UI mají **MAE=0,0**; Arial se liší. Nepořizovat ani distribuovat Inter jen na základě CSS fallback deklarace.
- `nocturne-dom-font` a `nocturne-dom-tracking` prošly 23/23; nejsou automaticky produkcí.
- Thin-space kicker má inkoust **250 px** na šířku oproti **250 px** referenčního inkoustu (odchylka nativního zaokrouhlení v pravém okraji 1 px).
- Bold titulek má inkoust **278 px**, inkoust reference **285 px**, a **40/39 px** na výšku vs. **43 px** v referenci. Vertikální posun je asi 2 px. Jeho aktuální naïve negativní tracking by ho neměl automaticky zvětšovat; výpočet musí vycházet ze skutečných glyph pozic a cílové oblasti, ne z pozlátka CSS deklarace.

## Povolený přístup

Kombinovat existující fontset scope s odchylkou vybranou uživatelem (DOM metriky), měřením skutečných šířek jednotlivých nativních textových kontrolů a pokud možno samostatnými textovými kontroly pro pozici písmen. Všechny varianty lze ověřit v dočasném izolovaném harnessu bez úpravy produkce.

Tracking titulku musí zohlednit: celkový DOM cíl 285 px, pořadí písmen, mezery, náhradní fallback pro chybějící fontset, délku/skutečný text karty a validní kontex t WindowXML. Jakýkoli délkový limit musí mít zachovaný původní textový fallback, nikoli skryté oříznutí obsahu. Native fokus na jinou kartu musí text přepočítat.

## Omezení

- Žádné reálné účty, produkční Kodi profil ani produkční síťové endpointy. Jen loopback podklady.
- Žádné TTF bajty od Microsoftu v doplňku. Žádná instalace OS fontů bez samostatného povolení.
- Bez commitu, merge, push, tagu, release a instalátoru.
- Nové nativní A/B snímky a per-region MAE jsou povinné. Testy funkčnosti samy o sobě nejsou pixelový důkaz.

## Akceptace

1. Doložené nativní glyph šířky `T`, `i`, praktické diakritiky `é` a use-case celého textu, bez nulových/chybných hodnot, nebo zdokumentovaná technická blokace.
2. Ověřená negativní tracking logika s jednotkovými testy přechodů, mezer, úniku při delších textech, prázdného vstupu a schovaných nepoužitých kontrolů.
3. Nové 1920×1080 A/B snímky a měření po oblastech s výsledkem rozložení **285 px** (tolerance pouze jednotného nativního zaokrouhlení) a identifikací zbývajících rastrových odchylek.
4. Font se aktivuje a obnovuje stejně jošce jako dříve, všechny původní funkcion i tou komponentu zůstávají zachované a kompletní regresní sada prochází.

## Pozdější aktuální revize podle skutečných glyph mezer

Následná uživatelská kontrola odhalila, že GDI celopixelové advances nedávají správné vnitřní mezery při shodné koncové šířce. Aktuální pozice proto používají nehintované advances z omezeného lokálního SFNT readeru a přímý DOM `letter-spacing` **−1,33 px v gridu**; GDI zůstává shaping kontrolou a bezpečným fallbackem. Široká mezera `s` → `t` klesla z 8 px na 2 px (DOM 1 px). Celý hero blok byl na další uživatelskou žádost posunut o 4 grid px = 6 obrazových px nahoru. Aktuální implementace a měření jsou v `docs/verification/2026-11-27-nocturne-fractional-letter-spacing.md`. Historické měření níže není aktuální fontový kontrakt.

## Rozhodnutí po nativní validaci

WindowXML umožnil u statického XML získat skutečné `width="auto"` metriky prefixů, ale `setLabel()` při dynamické aktualizaci textu vrací `width=1` a nepřepočítá již synchronně ani po layout pass. Proto finální zdroj metrik používá lokální Windows GDI `GetTextExtentPoint32W` s krátko živými vlastními handles; neprovádí se globální instalace fontů nebo TTF dekódování.

Titulek používá **Segoe UI Bold 55**. Cílový advance je **192** v gridu 1280×720 (naměřená šířka inkoustu **285 px**). Tracking se odvozuje od prefixového native advance písmene a cílové oblasti; pro referenční název je záporný (`−1,266667` grid units/písmeno), mimo zaokrouhlení řídící GUI kontroly na celý grid. Fallback originálního celého textu se používá při chybějících fontech/metrikách, chybných datech, prázdném vstupu, krátké šířce a více než 64 písmenech. Glyphy jsou registrované jako `visible=true` protože počáteční `visible=false` jim bránilo v aktivní registraci WindowXML, ale před každým renderem a fallbackem se nepoužité/skrývané druhy skryjí.
