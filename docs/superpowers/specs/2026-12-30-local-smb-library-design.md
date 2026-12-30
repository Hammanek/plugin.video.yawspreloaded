# Lokální filmová a seriálová knihovna na SMB

**Stav:** schváleno k přípravě implementačního plánu; původní filmovou variantu uživatel schválil a následně výslovně rozšířil o automatickou podporu seriálů.
**Zvolený přístup:** vlastní procházení SMB přes Kodi VFS, bez externí SMB závislosti.
**Testovací SMB zdroj:** `\\MINIPC\Elements\Filmy` (obsahuje také seriály); jméno a heslo se zadávají pouze v nastavení doplňku.

## Záměr a uživatelská hodnota

Uživatel zadá v samostatné sekci nastavení síťovou cestu, jméno a heslo. V horním
Nocturne menu poté otevře **Lokální knihovnu** a uvidí vlastní filmy a seriály jako běžné
karty s metadaty z TMDB.

- Primární akce filmu spustí konkrétní SMB soubor přímo, nikoli hledání na Webshare.
- Seriál otevře řady, řada epizody a epizoda spustí konkrétní SMB soubor.
- Obsah bez spolehlivého TMDB matchu zůstane dostupný s obecnými kartami a původními názvy.
- Po přehrání se použije stávající návrat do původní obrazovky a pozice.

## Cíle

1. Přidat **Lokální knihovnu** do horní navigace Nocturne.
2. Přidat samostatnou kategorii nastavení s cestou, uživatelským jménem a skrytým heslem.
3. Rekurzivně projít jednu SMB složku přes `xbmcvfs`, bez přidání Python SMB balíčku.
4. Automaticky oddělit filmy od epizod podle názvů souborů a rodičovských složek.
5. Doplnit filmy, seriály, řady a epizody veřejnými metadaty z TMDB.
6. Znovu použít stávající `Card`/`Rail`, mřížku, detail, žánrová data, jazyk a řazení.
7. Přehrávat přímo přes SMB a zachovat stávající owned playback i návrat prezentace.
8. Zachovat nerozpoznané filmy, seriály a epizody jako přehratelné obecné karty.
9. Neukládat a neprotokolovat SMB heslo ani autentizovanou URL.

## Ne-cíle a meze

- Žádná integrace s centrální Kodi knihovnou, scrapery, NFO, JSON-RPC ani MyVideos DB.
- Žádné další síťové protokoly ani více zdrojů v první verzi.
- Žádné nahrávání, mazání, přejmenování ani organizace souborů.
- Žádné ruční párování, slučování více verzí ani výběr kvality. Každý videosoubor je
  samostatná filmová/epizodová karta, a proto mohou vzniknout duplicity.
- Multi-episode soubor reprezentuje jednu rozpoznanou epizodu; první verze jej nerozděluje.
- Epizoda bez rozpoznatelného čísla řady a epizody se nezařadí automaticky do seriálu.
- Lokální obsah nemá Webshare akce hledání, stahování, fronty ani watchlistu. Trailery se v
  první lokální verzi nepřidávají, aby lokální identita souboru nebyla zaměněna s TMDB ID.
- Žádná nová služba, pravidelný scheduler ani SMB knihovna třetí strany.
- Nastavení typu `hidden` skrývá heslo na obrazovce, ale nešifruje uloženou hodnotu v Kodi.

## Zvážené přístupy

### 1. Vlastní scan přes Kodi VFS — zvoleno

Doplněk sám projde `smb://` zdroj, parsuje názvy a volá TMDB. Přesně odpovídá požadavku
na vlastní nastavení zdroje a nevyžaduje předchozí scraprování Kodi knihovny. Využije SMB
podporu cílového Kodi a je přenositelný bez nové binární závislosti. Filmy i seriály sdílí
jeden scan, cache a způsob přehrávání, proto jejich implementace zůstává v jednom plánu.

### 2. Čtení centrální Kodi knihovny — zamítnuto

Metadata by už mohla být scraprovaná, ale uživatel by musel zvlášť přidat zdroj do Kodi,
nastavit scraper a počkat na scan. Vlastní pole pro cestu a heslo v doplňku by byla zavádějící
a nemusela odpovídat zdroji centrální knihovny.

### 3. Samostatný Python SMB klient — zamítnuto

Přidává distribuční a platformní složitost, zatímco `xbmcvfs.listdir()` a Kodi přehrávač
již potřebnou funkcionalitu poskytují.

## Nastavení a identita zdroje

Nová kategorie **Lokální knihovna** obsahuje pouze síťovou cestu, uživatelské jméno a heslo
s `option="hidden"`.

Cesta akceptuje `smb://server/share[/directory]` a Windows UNC
`\\server\share[\directory]`, který se normalizuje na SMB URL. Lokální disková cesta se jako
SMB zdroj nepřijme. Prázdné jméno i heslo znamenají anonymní přístup.

Při sestavení autentizované URL se jméno a heslo zakódují jako URL userinfo; nesmí dojít ke
zdvojenému kódování ani k porušení oddělovačů host/share/path. Heslo nikdy není součástí plugin
URL, ID karty, cache klíče, chybové zprávy, logu ani prezentačního snapshotu.

Identita cache zdroje vychází z normalizované **neautentizované** cesty a TMDB jazyka. Změna
cesty oddělí staré záznamy od nových. Změna jména nebo hesla nemění identitu obsahu, ale
okamžitě se použije pro další scan a přehrání.

## Scan souborů

- Čtení adresářů provádí výhradně `xbmcvfs.listdir()`, ne `os.listdir()`.
- Procházení je rekurzivní, deterministicky seřazené a ukončitelné stávajícím Kodi abortem.
- Normalizované navštívené adresáře se evidují, aby se cesta nezacyklila.
- Zpracují se běžné video přípony `.mkv`, `.mp4`, `.avi`, `.m4v`, `.mov`, `.wmv`, `.mpg`,
  `.mpeg`, `.ts`, `.m2ts` a `.webm` bez ohledu na velikost písmen.
- Ostatní soubory a DVD/Blu-ray adresářové struktury se ignorují.
- Relativní cesta od kořene je stabilní identita souboru. Cache a karta žádné heslo neobsahují.
- Při každém otevření se znovu načte adresářová struktura, aby nové a smazané soubory byly vidět.
- Prázdný výsledek `listdir()` sám není důkaz prázdné složky. Scanner může doplnit VFS sondy
  `exists()`/`stat()`; pokud ani ty nerozeznají skutečně prázdnou složku od síťové nebo
  autentizační chyby, zobrazí se SMB chyba s retry, nikoli falešně prázdná knihovna.
- Při selhání jedné části stromu zůstanou dostupné filmy a seriály viditelné a rail oznámí
  neúplný scan s retry. Nepřečtené větve se nereconcilují jako smazané: jejich dřívější relativní
  cesty a TMDB cache záznamy se zachovají.

Scan a všechny síťové TMDB dotazy běží ve stávajícím Nocturne pracovním toku na pozadí.
GUI se neblokuje; pozdní výsledek podléhá stávajícím lifetime/source/intent generacím a po
opuštění obrazovky nebo změně nastavení se neuplatní.

## Rozpoznání filmů a epizod

Parser pracuje s relativní cestou a preferuje explicitní epizodový token v názvu souboru,
potom v nejbližších vhodných rodičovských složkách. Rozpozná alespoň `S01E02`, `s01e02` a
`1x02`, včetně variant s tečkami, podtržítky, pomlčkami a mezerami. Řada 0 je platná pro
speciály. Pokud token chybí, jde o filmového kandidáta.

U epizody se název seriálu získá z textu před epizodovým tokenem nebo z vhodné rodičovské
složky; složka `Season 01`/`S01` sama není název seriálu. U filmu se při obecném názvu souboru
použije vhodná rodičovská složka. Parser dále:

- odstraní video příponu a uvolní tečky/podtržítka/pomlčky;
- najde pravděpodobný rok a odřízne běžné release příznaky (`1080p`, `2160p`, `BluRay`,
  `WEB-DL`, `x264`, `HEVC` a další deterministická pravidla);
- zachová čísla a rok, který skutečně patří do názvu, pokud není samostatným release rokem;
- pracuje s diakritikou a prázdnými/generickými názvy bez výjimky.

Příklady:

```text
Filmy/Oppenheimer (2023).mkv
Seriály/Shogun/Season 01/Shogun.S01E02.1080p.mkv
Dark/1x02 - Lies.mkv
Specials/Show.S00E01.mkv
```

Výsledek parseru je reprodukovatelný a pokrytý testy pro chybějící rok, generický soubor,
parent fallback, speciály, neplatná čísla, více tokenů a názvy s technickými příznaky.

## TMDB párování a hierarchie

Veřejný TMDB klient použije `/3/search/movie` pro film a `/3/search/tv` pro seriál s aktuálním
jazykem, názvem a pokud je znám, také rokem. Osobní TMDB session ani watchlist účet nejsou
potřeba; stačí stávající API key. Výběr kandidáta je deterministický:

1. porovná normalizovaný lokalizovaný a původní název s rozpoznaným názvem;
2. se známým rokem upřednostní kandidáta se stejným prvním rokem;
3. přijme pouze jednoznačný nebo přesný titulkový match v pořadí relevance TMDB;
4. nepřiřadí libovolný podobný obsah, když přesný titulkový match neexistuje.

Bez přesné shody zůstane obsah **Nerozpoznáno** a plně přehratelný. Dočasná HTTP/chybová
odpověď TMDB není totéž co negativní match a nesmí se uložit jako „obsah neexistuje“.
Bez TMDB API key se knihovna stále projde a všechny položky zůstanou dostupné s fallback kartami.

Rozpoznané epizody stejného seriálu seskupí TMDB ID. Nerozpoznané epizody seskupí normalizovaný
název seriálu a rok v rámci zdroje. Hierarchie je:

- **Lokální filmy:** jedna karta na soubor;
- **Lokální seriály:** jedna karta na seriál;
- **řady:** seřazené číselně, včetně řady 0;
- **epizody:** seřazené číselně, duplicitní verze zůstávají samostatnými kartami.

Při otevření rozpoznaného seriálu se použije `/3/tv/{id}` pro dostupná metadata řad a při otevření
řady `/3/tv/{id}/season/{season}` pro názvy, popisy a obrázky epizod. Počet a přítomnost řad a
epizod určuje vždy lokální scan; TMDB nesmí přidat epizodu, která na SMB neexistuje. Chybějící
TMDB detail nahradí generický název (`S01E02`) a dostupný artwork seriálu. Pro rozpoznané filmy a
seriály se použijí stávající žánrové repository a jazykové mapování.

## Cache

Jeden atomicky ukládaný JSON dokument v addon profilu obsahuje verzi schématu, neautentizovanou
identitu zdroje, relativní cesty, parsované hodnoty a výsledek TMDB nebo potvrzený negativní
match. Detail seriálu/řady se ukládá podle TMDB ID, čísla řady a jazyka. Použije se stávající
`AtomicJsonCache`; nevzniká databáze.

- Klíč výsledku zahrnuje normalizovaný název, rok, typ obsahu a jazyk.
- Chybné HTTP, timeout, abort a nedostupnost SMB se neukládají jako negativní match.
- Cache neobsahuje heslo, jméno účtu, autentizovanou URL ani Webshare token.
- Cache zrychluje opakované otevření, ale nenahrazuje čerstvý SMB scan a neslibuje offline knihovnu.
- Nové soubory se doplní; smazané soubory se odstraní jen z úspěšně přečtených větví.
- Chybu zápisu cache ohlásí stávající logger bez citlivých cest; přehrání tím nemůže být zablokováno.

## Nocturne navigace a karty

Horní navigace získá novou položku **Lokální knihovna** v hlavní skupině. Stávající ID a význam
položek Home/Filmy/Seriály/Watchlist/Hledat se nepřečíslují; nové ID se doplní do obou skin XML,
navigace, mapování aktivní obrazovky i kalibrovaného rozmístění. Lokalizované texty se přidají do
češtiny, slovenštiny a angličtiny. Rozložení zůstane bez kolizí v `NetflixHome.xml` i
`NetflixFontsetHome.xml` a se všemi podporovanými délkami překladu.

Obrazovka obsahuje rail **Lokální filmy** a pokud existuje aspoň jedna epizoda také rail
**Lokální seriály**. Filmy a seriály se řadí stávajícím českým řazením podle zobrazeného názvu.
Lokální `Card.media_id` je stabilní opaque identita vázaná na zdroj a relativní cestu nebo skupinu,
nikoli zaměnitelná s TMDB ID. TMDB identifikátor zůstane uvnitř cache/provideru pro lazy metadata.

Stavy obrazovky:

- bez cesty: konfigurační výzva k otevření nastavení;
- načítání: stávající loading rail;
- prázdný zdroj: srozumitelný prázdný stav;
- kořenová SMB chyba/odmítnuté přihlášení: bezpečná chybová zpráva bez hesla a funkční retry;
- SMB chyba v části stromu: dostupné karty, viditelné upozornění na neúplný scan a retry;
- částečná TMDB chyba: dostupné karty a fallbacky zůstanou přehratelné.

Primární klik na film otevře stávající detail s akcí **Přehrát**. Klik na seriál otevře lokální
řady, nikoli stávající Webshare/TMDB watchlist tok. Klik na řadu otevře lokální epizody a epizoda
má opět přímé přehrání. Detail lokálního obsahu skryje Webshare i trailer akce a použije pouze
primární lokální navigaci/přehrání a dostupný Back.

## Přehrání a návrat

Při aktivaci provider z opaque lokální identity obnoví relativní cestu, ověří hash aktivního
zdroje a bezpečnou relativní cestu pod kořenem a teprve tehdy sestaví autentizovanou SMB URL.
Vytvoří `xbmcgui.ListItem` s touto cestou a předá jej stávajícímu owned playback mechanismu.
Nesmí akceptovat libovolnou cestu z plugin query, GUI labelu nebo jiného zdroje.

Přehrání probíhá přímo přes Kodi bez Webshare tokenu a free-playback bufferu. Chybné heslo,
odpojený NAS nebo mezitím smazaný soubor vrátí čitelnou chybu a nespustí Webshare fallback.
K návratu po stop/end se použije stávající prezentační snapshot včetně lokální obrazovky, detailu,
řady, epizody, karty, fokusu a scrollu. Snapshot obsahuje pouze neautentizované opaque identity.

## Testy a ověření

Implementace bude vedena test-first. Nové nebo upravené testy pokryjí:

1. normalizaci SMB/UNC a URL kódování jména/hesla včetně `@`, `:`, `/`, mezer a diakritiky;
2. zákaz citlivých údajů v cache, kartách, plugin URL, snapshotu a aplikačních logech;
3. rekurzivní VFS scan, přípony, deterministické pořadí, deduplikaci adresářů, abort,
   nejednoznačný `listdir()`, neúplný scan a zákaz reconciliace nepřečtené větve jako smazání;
4. parser filmů i epizod, parent fallback, speciály a odmítnutí nejednoznačných čísel;
5. správné `/search/movie` a `/search/tv` párování a odmítnutí nepřesné shody;
6. seskupení seriálů/řad/epizod, duplicitní verze a nepřidání remote-only epizody;
7. oddělení negativního matchu od chyby, chování bez API key a lazy TMDB season detail;
8. cache hit/miss, změnu zdroje/jazyka, nové/smazané soubory a poškozený cache dokument;
9. novou horní navigaci v obou skin XML, lokalizace, aktivní stav, layout a retry;
10. lokální detail filmu/seriálu/řady/epizody, skrytí Webshare akcí a funkční Back;
11. direct SMB playback bez Webshare, odmítnutí cizí identity a návrat po stop/end;
12. zrušení/pozdní dokončení scanu nebo detailu po změně obrazovky či nastavení.

Nejprve projdou cílené testy, potom celá autorizovaná Windows sada. Native akceptace v živém Kodi
21.2 použije `scripts/kodi_live_harness.py` a zdroj `\\MINIPC\Elements\Filmy`. Uživatel zadá jméno
a heslo v samostatné sekci nastavení; nebudou součástí repozitáře, skriptů ani logů. Ověří se
scan smíšeného zdroje, filmy, seriály→řady→epizody, nerozpoznaný fallback, neúplný scan pokud jej
lze bezpečně navodit, chybné heslo, přehrání a návrat. Bez použitelného přihlášení se konkrétní
neověřené živé chování výslovně uvede; mock testy nejsou důkazem SMB interoperability.

Při přípravné release verzi se podle projektového checklistu aktualizují README, funkce,
instalační text a badge přesně podle `addon.xml`. Návrh sám nezakládá tag ani release.

## Co zůstává na implementátorovi

Konkrétní názvy interních funkcí/datových struktur, přesné rozmístění nového navigačního tlačítka,
zařazení operací do existující koordinace a jednotlivé release tokeny parseru zvolí implementační
plán podle stávajících konvencí. Tyto volby nesmí změnit uživatelské chování, bezpečnostní
hranice ani schválený rozsah.
