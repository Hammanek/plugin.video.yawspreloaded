# Nocturne — obrys vybrané karty a názvy watchlist kolekcí

**Stav:** schváleno uživatelem „Ok A“ dne 2026-11-29.

## Záměr a proč

Na snímku s vybraným Amatérem nebyl vidět bílý vnitřní obrys jeho karty. Současný `_update_focus_frame` zobrazuje obrys pouze v okamžiku nativního fokusu řady; přechod fokusu na CTA/navigaci jej skryje, i když se hero titul nemění. Uživatel chce, aby obrys označoval skutečně vybraný titul v hero. Zároveň chce česká označení **Moje filmy** a **Moje seriály**, přičemž horní **Můj seznam** zůstane beze změny.

## Schválený přístup (A)

- Při fokusu karty zachovat existující přesnou vnitřní geometrii obrysu.
- Při fokusu jiného ovládacího prvku ponechat obrys na kartě, která odpovídá aktuálnímu hero výběru; při změně karty obrys přesunout k ní.
- Obrys se nezobrazí na neskutečných kartách, prázdných kolekcích, retry/utility placeholderech, skryté řadě nebo při absenci vybraného titulu. Nejde jen o ochranu poslední geometrie bez ohledu na stav.
- Primární CTA, navigace, klikání, stav workerů a výběr se nemění; druhé nezávislé vizuální značky se nepřidávají.
- `_watchlist_title` bude používat nové lokalizované ID: cs **Moje filmy / Moje seriály**, sk **Moje filmy / Moje seriály**, en **My movies / My TV shows**. Změní se všechny Nocturne watchlist řady/stránky vzniklé touto metodou. Horní `30459 = Můj seznam`, legacy `30461`, Classic route, rail klíče `watchlist_movies/shows`, media typy a TMDB logika se nemění.

## Alternativy a trade-off

- **Použít jiný screenshot s obrysem:** levné, ale skrývá chování místo opravy; zamítnuto.
- **Bezpodmínečně nechat poslední fokus rámeček/první kartu:** mohlo by orámovat nesouvisející nebo prázdnou řadu; zamítnuto.
- **Oddělit aktivní fokus a vybraný titul dvěma různými grafikami:** vizuálně komplikovanější a není potřeba. Sdílená bílá vnitřní geometrie je stávající záměr; akční tlačítka zůstávají rozpoznatelná vlastním ovládáním.

## Doplněný přístup — úplný seznam a pořadí náhledů

Rozšíření bylo vysvětleno a potvrzeno uživatelem „A pak potvrzuju“ (2026-11-29).

- „zobrazit vše ›“ u obou watchlist řad už vrací `_show_more_for_rail`; otevře kompletní obrazovku watchlistu s filmy a seriály, ne jen prvních 20 preview karet. Ponecháme existující routu a doplníme přímé ověření pro více než 20 položek.
- `fetch_complete_watchlist` už žádá TMDB s `sort_by=created_at.desc`. Domácí preview včetně root pair loadů bude zachovávat toto pořadí předchozího kompletního snapshotu, nebude přehrazovat `created_at` pole do jednotlivých položek.
- Parametr `_watchlist_rail(..., preserve_order=False)` slouží pouze pro preview; implicitní chování plných watchlistů a ostatních volání se nemění. `read_watchlist_preview` a `_bounded_watchlist_rails(preview=True)` předají `preserve_order=True`; limit 20 se použije až po zachování skutečného TMDB pořadí.
- Full „zobrazit vše“ ponechá uživatelské globální řazení. Nejde o odhadování data ze snapshot `created_at`, což je čas vytvoření snapshotu, nikoli položky.

## Rozsah a ověření

Změny pouze v `netflix_window.py`, `netflix_providers.py`, třech `strings.po` a příslušných testech. Uživatelské README aktualizuje formulace bez watchlist názvu řady a nový nativní screenshot stejné sady zdrojů s reálnými daty. Nasazení ověříme proti skutečně vypočtenému manifestu; očekávaná sada zůstává 54 runtime soubory, protože se nemění počet produkčních souborů.

- RED pro obrys: přechod fokusu 5001 → 1005 ponechá Amatér obrys; výběr 2. karty jej přesune. Prázdná/placeholder řada jej nemá.
- RED pro texty: NocturneVR cs/en/sk movie/show watchlist názvy, horní `Můj seznam` beze změny a klíče beze změny.
- Full regresní sada a release verifier musí projít před nasazením/publikací.
- Nativní izolovaný Kodi 21.2 real-provider capture musí prokázat obrys i nové názvy, s běžným důkazem čistého ukončení runtime; hlavní Store profil se bez autorizovaného řešení jeho font limitu nepovažuje za potvrzený.
- Dva uživatelovy necommitnuté plán/spec dokumenty zůstávají mimo commit.
- Dokončení předchozí dokumentační publikace je pozastaveno, dokud nebude tato změna zahrnuta a znovu posouzena. Nový release/tag nevzniká.
