# Lokální filmová knihovna na SMB

**Stav:** návrh čeká na schválení uživatelem; produktový kód zatím není implementován.
**Zvolený přístup:** vlastní procházení SMB přes Kodi VFS, bez externí SMB závislosti.
**Rozsah první verze:** filmy v Nocturne rozhraní, jedna nakonfigurovaná síťová složka.

## Záměr a uživatelská hodnota

Uživatel zadá v samostatné sekci nastavení síťovou cestu, jméno a heslo. V horním
Nocturne menu poté otevře **Lokální knihovnu** a uvidí vlastní filmové soubory jako
běžné filmové karty s názvem, plakátem, rokem, hodnocením, žánry a popisem z TMDB.
Stisknutí **Přehrát** spustí konkrétní lokální soubor přímo přes SMB, nikoli hledání
na Webshare.

Původní požadavek se týká filmů. Seriály nejsou součástí schvalovaného rozsahu první
verze; jejich případné přidání bude samostatný návrh.

## Cíle

1. Přidat viditelnou položku **Lokální knihovna** do horní navigace Nocturne.
2. Přidat samostatnou kategorii nastavení s cestou, uživatelským jménem a skrytým heslem.
3. Rekurzivně projít jednu SMB složku přes `xbmcvfs`, bez přidání Python SMB balíčku.
4. Rozpoznat film z názvu souboru a doplnit veřejná metadata z TMDB.
5. Znovu použít stávající `Card`/`Rail`, mřížku, detail, žánrová data, jazyk a řazení.
6. Přehrát lokální soubor přímo a zachovat stávající návrat do stejné obrazovky po přehrání.
7. Zachovat nerozpoznané soubory ve výpisu jako přehratelné karty bez TMDB metadat.
8. Neukládat a neprotokolovat SMB heslo ani autentizovanou URL.

## Ne-cíle a meze

- Žádné seriály, řady ani epizody.
- Žádná integrace s centrální Kodi knihovnou, scrapery, NFO, JSON-RPC ani MyVideos DB.
- Žádné další síťové protokoly ani více zdrojů v první verzi.
- Žádné nahrávání, mazání, přejmenování ani organizace souborů.
- Žádné ruční párování filmu, slučování více verzí ani výběr kvality. Každý videosoubor
  je samostatná karta, tedy i případné duplicity jednoho filmu.
- Žádná nová služba, pravidelný scheduler ani SMB knihovna třetí strany.
- Lokální film nemá Webshare akce **Hledat původní název**, **Stáhnout** ani watchlist.
  Matche s TMDB ID může nadále nabídnout existující trailer.
- Nastavení typu `hidden` skrývá heslo na obrazovce, ale nešifruje uloženou hodnotu v Kodi.

## Zvážené přístupy

### 1. Vlastní scan přes Kodi VFS — zvoleno

Doplněk sám projde `smb://` zdroj, parsuje názvy a volá TMDB. Přesně odpovídá požadavku
na vlastní nastavení zdroje a nevyžaduje předchozí scraprování Kodi knihovny. Využije
SMB podporu cílového Kodi a je napřenositelný bez nové binární závislosti.

### 2. Čtení centrální Kodi knihovny — zamítnuto

Metadata by už mohla být správně scraprovaná, ale uživatel by musel zvlášť přidat zdroj
do Kodi, nastavit scraper a počkat na scan. Vlastní pole pro cestu a heslo v doplňku by
byla zavádějící a nemusela odpovídat zdroji centrální knihovny.

### 3. Samostatný Python SMB klient — zamítnuto

Přidává distribuční a platformní složitost, zatímco `xbmcvfs.listdir()` a Kodi přehrávač
již potřebnou funkcionalitu poskytují.

## Nastavení a identita zdroje

Nová kategorie **Lokální knihovna** obsahuje pouze:

- síťovou cestu;
- uživatelské jméno;
- heslo s `option="hidden"`.

Cesta akceptuje `smb://server/share[/directory]` a Windows UNC
`\\server\share[\directory]`, který se normalizuje na SMB URL. Lokální disková cesta se
jako SMB zdroj nepřijme. Prázdné jméno i heslo znamenají anonymní přístup.

Při sestavení autentizované URL se jméno a heslo zakódují jako URL userinfo; nesmí dojít
ke zdvojenému kódování ani k porušení oddělovačů host/share/path. Heslo nikdy není
součástí plugin URL, ID karty, cache klíče, chybové zprávy, logu ani prezentačního snapshotu.

Identita cache zdroje vychází z normalizované **neautentizované** cesty. Změna cesty oddělí
staré záznamy od nových. Změna jména nebo hesla nemění identitu filmů, ale okamžitě se
použije pro další scan a přehrání.

## Scan souborů

- Čtení adresářů provádí výhradně `xbmcvfs.listdir()`, ne `os.listdir()`.
- Procházení je rekurzivní, deterministicky seřazené a ukončitelné stávajícím Kodi abortem.
- Normalizované navštívené adresáře se evidují, aby se cesta nezacyklila.
- Zpracují se běžné video přípony `.mkv`, `.mp4`, `.avi`, `.m4v`, `.mov`, `.wmv`, `.mpg`,
  `.mpeg`, `.ts`, `.m2ts` a `.webm` bez ohledu na velikost písmen.
- Ostatní soubory a DVD/Blu-ray adresářové struktury se v první verzi ignorují.
- Relativní cesta od kořene je stabilní identita souboru. Cache a karta žádné heslo neobsahují.
- Při každém otevření se znovu načte adresářová struktura, aby nové a smazané soubory byly
  vidět. TMDB se nedotazuje znovu pro soubor, jehož rozpoznávací podmínky se nezměnily.
- Prázdný výsledek `listdir()` sám není důkaz prázdné složky. Scanner může doplnit VFS sondy
  `exists()`/`stat()`; pokud ani ty nerozeznají skutečně prázdnou složku od síťové nebo
  autentizační chyby, zobrazí se SMB chyba s retry, nikoli falešně prázdná knihovna.
- Při selhání jedné části stromu zůstanou dostupné filmy viditelné a rail oznámí neúplný scan
  s možností retry. Nepřečtené větve se nereconcilují jako smazané: jejich dřívější relativní
  cesty a TMDB cache záznamy se zachovají. Zjevně prázdná nebo úspěšně přečtená část stromu se
  reconciluje běžným způsobem.

Scan běží ve stávajícím Nocturne pracovním toku na pozadí. GUI se neblokuje; pozdní výsledek
podléhá stávajícím lifetime/source/intent generacím a po opuštění obrazovky se neuplatní.

## Rozpoznání názvu a TMDB

Parser z názvu souboru odstraní příponu, oddělí tečky/podtržítka/pomlčky, najde pravděpodobný
rok a odřízne běžné release příznaky (`1080p`, `2160p`, `BluRay`, `WEB-DL`, `x264`, `HEVC`
a další deterministická pravidla). Podporuje například:

```text
Oppenheimer (2023).mkv
Oppenheimer.2023.1080p.BluRay.x264.mkv
Dune Part Two (2024)/Dune Part Two (2024).mkv
```

Pokud je název souboru zjevně obecný, použije se vhodný název rodičovské složky. Rekurzivní
struktura samotná neurčuje film roku; výsledek parseru musí být reprodukovatelný a testovaný
pro názvy s diakritikou, čísly, rokem v názvu, bez roku a s release příznaky.

Veřejný TMDB klient použije `/3/search/movie` s aktuálním jazykem doplňku, názvem a pokud je
znám, také rokem. Osobní TMDB session ani watchlist účet nejsou potřeba; stačí stávající API key.
Výběr kandidáta je deterministický:

1. porovná normalizovaný `title` a `original_title` s rozpoznaným názvem;
2. se známým rokem upřednostní kandidáta se stejným rokem;
3. přijme pouze jednoznačný nebo přesný titulkový match v pořadí relevance TMDB;
4. nepřiřadí libovolný podobný film, když přesný titulkový match neexistuje.

Bez přesné shody zůstane soubor **Nerozpoznáno**, s původním názvem a stávajícím prázdným
plakátem, ale plně přehratelný. Dočasná HTTP/chybová odpověď TMDB není totéž co negativní
match a nesmí se trvale uložit jako „film neexistuje“.

Bez TMDB API key se knihovna stále projde a všechny soubory zůstanou přehratelné s fallback
kartami; chybějící klíč neblokuje SMB ani přehrání. Pro matchnuté filmy se použijí stávající
žánrové repository a jazykové mapování, nikoli nový vlastní seznam žánrů.

## Cache

Jeden atomicky ukládaný JSON dokument v addon profilu obsahuje verzi schématu, neautentizovanou
identitu zdroje, relativní cesty, parsovaný název/rok a výsledek TMDB nebo potvrzený negativní
match. Použije se stávající `AtomicJsonCache`; nevzniká databáze.

- Klíč TMDB výsledku zahrnuje normalizovaný název, rok a jazyk.
- Chybné HTTP, timeout, abort a nedostupnost SMB se neukládají jako negativní match.
- Cache neobsahuje heslo, jméno účtu, autentizovanou URL ani Webshare token.
- Cache zrychluje opakované otevření, ale nenahrazuje čerstvý SMB scan a neslibuje offline knihovnu.
- Chybu zápisu cache ohlásí stávající logger bez citlivých cest; samotné přehrání tím nemůže být zablokováno.

## Nocturne navigace a karty

Horní navigace získá novou položku **Lokální knihovna** v hlavní skupině u stávajících kategorií.
Stávající ID a význam položek Home/Filmy/Seriály/Watchlist/Hledat se nepřečíslují; nové ID se
doplní do obou skin XML, navigace, mapování aktivní obrazovky i kalibrovaného rozmístění.
Lokalizované texty se přidají do češtiny, slovenštiny a angličtiny. Rozložení musí zůstat bez
kolizí v `NetflixHome.xml` i `NetflixFontsetHome.xml` a se všemi podporovanými délkami překladu.

Obrazovka obsahuje jeden rail **Lokální filmy**, seřazený stávajícím českým řazením podle
zobrazeného názvu. Matche použijí stávající `Card` s TMDB metadaty a stabilní lokální identitou
pro přehrání. Nerozpoznané karty mají čitelně odlišený stav, nikoli smyšlený rok/hodnocení.

Stavy obrazovky:

- bez cesty: konfigurační výzva k otevření nastavení;
- načítání: stávající loading rail;
- prázdný zdroj: srozumitelný prázdný stav;
- SMB chyba/odmítnuté přihlášení v kořeni: bezpečná chybová zpráva bez hesla a funkční retry;
- SMB chyba v části stromu: dostupné karty, viditelné upozornění na neúplný scan a funkční retry;
- částečná TMDB chyba: dostupné karty zůstanou, nerozpoznané/mock fallback karty jsou stále přehratelné.

Primární klik na lokální film otevře stávající detail. Jeho primární akce je **Přehrát** a lokální
identita se předává provideru, nikoli Webshare routeru. Pro lokální původ se skryjí Webshare
sekundární download/search/watchlist akce. Trailer zůstane dostupný jen pro platné TMDB ID.

## Přehrání a návrat

Při aktivaci provider z opaque lokální identity najde relativní cestu z právě načteného scanu,
ověří, že stále patří pod aktivní zdroj, a teprve tehdy sestaví autentizovanou SMB URL.
Vytvoří `xbmcgui.ListItem` s touto cestou a předá jej stávajícímu owned playback mechanismu.
Nesmí akceptovat libovolnou cestu z plugin query nebo GUI labelu.

Přehrání probíhá přímo přes Kodi bez Webshare tokenu a bez free-playback bufferu. Chybné heslo,
odpojený NAS nebo mezitím smazaný soubor vrátí čitelnou chybu a nespustí Webshare fallback.
K návratu po stop/end se použije stávající prezentační snapshot, včetně lokální obrazovky/detaillu,
karty, fokusu a scrollu; snapshot obsahuje pouze opaque lokální identitu.

## Testy a ověření

Implementace bude vedena test-first. Nové nebo upravené testy pokryjí zejména:

1. normalizaci SMB/UNC a URL kódování jména/hesla včetně `@`, `:`, `/`, mezer a diakritiky;
2. zákaz citlivých údajů v cache, kartách, plugin URL, snapshotu a aplikačních logech;
3. rekurzivní VFS scan, přípony, deterministické pořadí, deduplikaci adresářů a abort;
   navíc nejednoznačný `listdir()`, neúplný scan a zákaz reconciliace nepřečtené větve jako smazání;
4. parser typických i hraničních názvů a volbu parent fallbacku;
5. výběr správného TMDB kandidáta podle názvu/roku a odmítnutí nepřesné shody;
6. oddělení negativního matchu od dočasné TMDB chyby a chování bez API key;
7. cache hit/miss, změnu zdroje/jazyka, nové/smazané soubory a poškozený cache dokument;
8. novou horní navigaci v obou skin XML, lokalizace, aktivní stav, kolizní layout a retry;
9. detail lokálního filmu, skrytí Webshare akcí, trailer pouze s TMDB ID a fallback kartu;
10. direct SMB playback bez Webshare, odmítnutí cizí identity a návrat po stop/end;
11. zrušení/pozdní dokončení scanu po změně obrazovky nebo nastavení.

Nejprve projdou cílené testy, potom celá autorizovaná Windows sada. Native akceptace v živém
Kodi 21.2 použije `scripts/kodi_live_harness.py` a skutečný testovací SMB zdroj: ověří se scan,
skryté heslo, vzhled karet, chybné heslo, přehrání a návrat. Bez takového zdroje se živé SMB
chování výslovně uvede jako neověřené; mock testy samy nestačí jako důkaz SMB interoperability.

Při přípravné release verzi se podle projektového checklistu aktualizují README, funkce,
instalační text a badge přesně podle `addon.xml`. Návrh sám nezakládá tag ani release.

## Co zůstává na implementátorovi

Konkrétní názvy interních funkcí/datových struktur, přesné rozmístění nového navigačního tlačítka
v kalibrovaném layoutu, způsob zařazení lokální operace do existující koordinace a jednotlivé
release tokeny parseru zvolí implementátor podle stávajících konvencí. Tyto volby nesmí změnit
výše uvedené uživatelské chování, bezpečnostní hranice ani rozsah první verze.
