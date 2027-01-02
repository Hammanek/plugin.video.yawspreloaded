# Náprava auditních nálezů k nule — návrh

## Cíl a přijatý postup

Uživatel explicitně žádá opravit výsledky avizovaného audit commitu `1f50cb2` a opakovat audit do nuly actionable nálezů, bez dalších rozhodovacích koleček. Cílem není vydání nové verze ani relabelování problémů. Každá z dvaceti položek dostane minimální opravu v jejím vlastním boundary a doložený regresní důkaz.

Zvolena je varianta **lokální opravy + existující primitivy + TDD**. Zamítnuta je varianta nového frameworku pro databázi, autentizaci, konkurenci nebo UI; zvýšila by regresní plochu bez odstranění konkrétního selhání. Zamítnuto je také odložení nálezu jako záměru bez důkazu, že uživatelova podmínka platí.

## Rozdělení odpovědnosti

1. **Webshare a síťové hranice:** #1–3, #10–12. Free response nesmí poslat `wst` přes cizí origin, token se maže jen když nebyl mezitím nahrazen, error-link nevede na úspěšný playback, retry čeká nejvýše stávajících 30 sekund a deklarovaná délka/XML vstup se respektuje před zápisem nebo materializací.
2. **Service a download recovery:** #4–5, #16–17. Typové neúspěchy metadata nesmí být úspěšné terminály, již publikovaný receipt zůstane úspěšný po close/abort, reálná no-clobber implementace má test svého boundary a OS lease dostane skutečný meziprocesový důkaz prostřednictvím disposable fixtures.
3. **Lokální state a vlastnictví:** #6–7, #20. Nezávislé válce local-library/history nesmí ztrácet stáří ani nové položky. Free buffer dostane cross-process lease s releasem a obnovitelností po exitu procesu; vlastnický marker a cleanup se musí řídit stejným bezpečným pořadím jako dosud.
4. **Nocturne UI a odchozí práce:** #13–14, #18–19. Neclaimed waiterless interaktivní práce se může ukončit před HTTP; aktivní HTTP a background prefetch se nepřeruší. Queue se nepřekládá původní stránkou. Výjimka playback starteru zůstane v bezpečném exit logu a návrat obnoví `_detail_source_key`.
5. **Lokální žánry:** #15. Mapy se použijí opakovaně v rozsahu jednoho otevření knihovny, bez globálního TTL nebo nové cache vrstvy.
6. **Publikace:** #8–9. Trusted verifier patří `main`, release je pouze `source_root`. `:` ve zdrojové i archive cestě je neplatný stejně jako ve stávajícím repository generatoru.

## Závazné hranice

- Zachovat veřejné kontrakty/současná data, Kodi 21.2, Python 3.8+, jeden TMDB writer, local identity/providers, přehrávání, stáří cache a existující chybové hlášení kromě samotných oprav.
- Nepřidávat závislost, nové UI volby, server, datové schema ani release/tag/push bez samostatného dokončení cílového stavu a integračního rozhodnutí. Verze `addon.xml` se v této fázi nemění.
- Tajemství nesmí být v nových logovacích textech, testovacích artefaktech, URL ani reportu. Testy používají pouze syntetické hodnoty odpovědi, dočasné složky, blokované síťové doubles a autorizované child procesy; žádné skutečné API/Kodi profilové změny.
- RLock chrání vlákna, ne procesy. Očekávaná konkurence je jeden uživatel s až dvěma UI workery a více procesy nad jedním profilem. To zahrnuje local-library i search-history dokumenty: celý load/mutate/save cyklus je sdíleným profile-lockem chráněn a každý vlastník po jeho získání znovu načte aktuální stav. A lock nemá uvádět nekonečné HTTP do GUI threadu; práce probíhá v existujících worker/cleanup vláknech.
- Builder check rozhodnutí: OS-held lease se musí zotavit i po tvrdém exitu vlastníka (`os._exit` v kontrolovaném test child procesu), nikoli jen po běžném `finally`. Vlastnictví nesmí záviset na PID/TTL textu. Dostupný je existující Windows/POSIX file-lock adaptér; skutečné odolnosti v různých SMB/network profiles není bez důkazu nutné tvrdit. Pokud lock nelze použít, cleanup přeskočí a zápis ohlásí selhání, nikdy se nesmlčí možnost otevřené konkurence.
- Jakákoli změna selektivně neguje nové nebo očekávané chování = nový blokující nález. `shortcut:` VFS rename není předmětem této sady, ale není ospravedlněním nové konkurenční chyby.

## Testovací a auditní kontrakt

Každá nová větev dostane RED s očekávaným konkrétním file/test výstupem před implementací. Pro #16 může nová charakterizace no-clobber boundary projít hned; to je legitimní test stávající správné vlastnosti, ne předstíraná RED evidence.

- #1: cross-origin request nemá `wst`, same-origin HTTPS redirect zůstane funkční.
- #2: gated late rejection neodstraní replacement, další login nad replacement nepokazí účet.
- #3: free/direct `?error=denied` nevede k `ResolvedPlayback` ani player handoffu.
- #4: po domain retry dostane interaktivní opakování nový job a HTTP request; metoda bez chyby zůstane normální.
- #5: close hned po promotion nedostane `cancelled` s existujícím destination.
- #6: dva vlastníci nemohou přepsat novější dokument starším.
- #7: vlastník chrání buffer v jiné instanci/procesu; po release může cleanup proběhnout.
- #8: workflow nemůže importovat verifier ze starého tagu.
- #9: source a ZIP `:stream` jsou odmítnuty před vytvořením assetu.
- #10: numeric/date retry čas je shora omezen; #11: extra byte se nezapisuje; #12: declared i chunked oversize se zavřou.
- #13: unclaimed waiterless request je spolehlivě ukončen bez HTTP; claimed work se nezlehčuje; #14: počet HTTP volání po queue mutaci neobsahuje další search.
- #15: žánry používají omezený počet čtení s nezměněnými kartami a chybovým fallbackem.
- #16: konkurenční destination je nezměněn a part removed; #17: cross-process lease a identity exclusion jsou skutečně navzájem exkluzivní.
- #18: exit log je bez cesty/tokenu a bez restore loop; #19: Back obnoví source klíč a kategorii na Shows i Watchlist.
- #20: remember/remove independent stores nedovolí stale last-writer overwrite.

Všechny tasky procházejí spec/quality review. Povinná finální kontrola je úplný unittest, release verifier, Git diff check a nezávislá opakování audit scope mapovaných oblastí proti finálnímu commitu. Nula znamená **zero actionable findings**, nikoli tvrzení o dosažení běžně neověřitelného čístého runtime všech externích služeb.
