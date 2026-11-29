# Nocturne — náprava UX a vizuálního auditu

Datum: **2026-11-28**. Platí pro aktuální pracovní strom, nikoli pro existující instalační vydání `v2.1.0`.

## Výsledek

Dokončeny jsou nápravy UX-01 až UX-10 a dodatečný požadavek na konzistentní bílý focus. Nezměnila se základní `WindowXML` architektura ani synchronní provider callbacks. Nebyla přidána služba, GUI worker, nový transport, reálný účet ani cloudová mutace.

- Chyby nabízejí skutečné **Zkusit znovu** a viditelný fokus; původní query, stránkování a operace zůstávají zachované.
- Back obnovuje sémantickou řadu/kartu i dostupné CTA podle uloženého `focus_id`. Číslo slotu se přepočítá podle aktuálního rozložení, nikoli podle pevného předpokladu.
- Prázdná Fronta a Historie jsou display-only a zaměřují na `2001`. Prázdný Webshare má funkční primární **Nové hledání** (`1005`), alternativní akci v railu a beze změny dokáže zrušit dialog.
- TMDB načtení sezón a epizod probíhá před posunem prezentace. Chyba zůstane ve stejném kontextu a Retry je vázáno na identitu původní operace. Změna fokusu nepřenáší chybu na jinou sezónu; neznámá operace nevytvoří mrtvé Retry.
- Fronta používá ověřené `media_id` z reálné kolekce. Detail nepřidává další membership dotaz. Potvrzená mutace aktualizuje přepínač Přidat/Odebrat, selhání reloadu zachová poslední ověřený stav a Settings ho invaliduje. Zastaralá kolekce po změně identity se vůbec neinstaluje do railu.
- Primární tlačítka fronty používají **30483 = Přidat do fronty** a **30484 = Odebrat z fronty**, v češtině, slovenštině i angličtině. Krátké notifikace zůstávají **Přidáno do fronty** / **Odebráno z fronty**, bez nechtěného zlomu textu.
- Názvy katalogů používají společnou kanonickou mapu. Hero používá dostupné `fanart → thumb → poster`; chybějící artwork se nevymýšlí. Seriálové CTA a oddělená play ikona odpovídají skutečné akci.
- Při opakovaném identickém navigačním stavu se nepřepisují všechna tlačítka znovu. Změna sekce nebo lokalizovaných textů je stále povinně překreslena.

## Focus podle dodatečného požadavku

- Textová navigace má **bílý focus text** (`FFF6F6F7`), přehlednou aktivní sekci a klidné existující pozadí místo červeného rámečku.
- Primární i sekundární CTA používají při fokusu existující bílou Nocturne výplň `primary-action.png` s tmavým textem `FF101014`; bez fokusu zůstává sekundární šedá varianta.
- Karty 194×120 a jejich vnitřní obrys `B8F6F6F7` se nezměnily. Nepřibyl nový rámeček, bitmapový duplikát ani změna geometrie.
- Obě Nocturne XML jsou validní a v jejich `texturefocus` není žádná reference `focus.png`. Samotný globální asset nebyl smazán; Classic a ostatní systémová okna se touto akcí nemění.

Finální ukázky: [bílý textový fokus v prázdné Frontě](nocturne-audit-remediation/03-states/queue-empty.png), [bílé CTA Odebrat z fronty s tmavým textem](nocturne-audit-remediation/02-webshare/file-queue-updated.png), [karta Interstellar](nocturne-audit-remediation/04-home/nocturne-interstellar.png).

## Ověření

| Oblast | Skutečný výsledek | Důkaz |
| --- | --- | --- |
| Kompletní unittest | **878 testů, OK (3 přeskočené)** | `unittest-final.log`; samostatný loader také sesbírá 878 testů |
| Hlavní matice | **63/63 PASS** | [PNG a manifest](nocturne-audit-remediation/01-main/result.json) |
| Webshare / kolekce / Settings | **88/88 PASS** | [PNG a manifest](nocturne-audit-remediation/02-webshare/result.json) |
| Loading / error / retry / prázdné stavy | **82/82 PASS** | [PNG a manifest](nocturne-audit-remediation/03-states/result.json) |
| Home focus | **29/29 PASS** — původních 26 kontrol + 3 čtení skutečné pozice | [PNG a manifest](nocturne-audit-remediation/04-home/result.json) |
| TMDB chyba a retry | **43/43 PASS** | [PNG a manifest](nocturne-audit-remediation/05-tmdb/result.json) |

Celkem je tedy **305 nativních kontrol** a **[58 PNG](nocturne-audit-remediation/index.md)**. Všechny mají 1920×1080 a pocházejí z izolovaného **Kodi 21.2 / Windows / Estuary**. Obraz je zachycen skutečnými pixely klienta pomocí Win32 `PrintWindow` (`PW_CLIENTONLY|PW_RENDERFULLCONTENT`), ne maketou DOMu. Font scope se po ukončení obnovuje na předchozí písmo.

Kontrolované scénáře zahrnují lazy veřejné katalogy, Home a druhou řadu, TV detail, sezónu, epizodu, Back, watchlist a označení zhlédnutého, Webshare stránkování a Back, prázdné výsledky, novou klávesnici a její zrušení, opakované selhání a obnovu Webshare/Fronty/Historie, odebrání všech vytvořených položek, skutečné membership toggles, úplné notifikace a otevření i návrat ze Settings.

### Provider a navigační regresse ověřené unit testy

- `_presentation_history` ukládá fokus spolu s existujícím query/offset stavem, bez změny Back kontraktu controlleru.
- `_refresh_queue_membership` používá epochu i při retry kolekce; neúspěšný reload nezahodí známý stav.
- `_tmdb_operation` odlišuje sezóny a epizody a obsahuje jejich argumenty. Selhání před `push_screen` nemůže vytvořit další navigační krok.
- Native API používá `ControlButton.setLabel(textColor=..., focusedColor=...)`; nepoužívá se neexistující `ControlButton.setTextColor`.
- Nezávislé čtecí review nemá ve finálním stavu zjištěný nález. Dříve nalezené membership, operation-scope, CTA a stale-epoch mezní stavy byly reprodukovány samostatnými RED/GREEN testy a znovu ověřeny.

## Release a packaging

`addon.xml` nadále uvádí `2.1.0`. README badge, verze a instalační odkazy se neměnily. **Nebyl proveden commit, merge, push, tag, GitHub release ani vytvoření trvalého release archivu.**

Standardní `verify_release()` blokuje release, protože některé Nocturne runtime soubory nejsou `HEAD`-tracked a zadání vylučuje commit. To je správná ochranná vlastnost release verifieru, ne fabrikované release schválení.

Pro pouhý audit working tree byly stejnými validačními funkcemi ověřeny jména, regulární soubory, CRC i byte-exact obsah **52 explicitně vybraných runtime souborů**. Dočasný validační ZIP měl SHA-256:

`0cc5eac296c0c1c66fd05e4d9db586c7047b708974836df443fba6d97a5e2b3f`

Archiv vznikl pouze v privátním dočasném adresáři a byl potvrzeně odstraněn. Nejsou to instalační ani release bajty. `git diff --check` také nehlásil whitespace chybu (pouze známé EOL náležitosti working copy).

## Diagnostika a meze

Předchozí diagnostické běhy zůstávají v `C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-task4\runs`. Nejsou použity jako akceptační důkazy. Obsahují kolize při paralelním vytváření sdíleného profilu, nesprávná očekávání layout slotů a lokalizací, zastaralé předpoklady o `selected_media`/`detail_type`, timing u loading→content→error a dvojný Select u Settings; další pathlib-by-widget input timeouts bylo nahrazeno explicitním native SetFocus příkazem s povinným `selected` readbackem. Uzavřená matice výše je pouze z konečných PASS běhů.

Pro TMDB scénář je selhání sezón a epizod je synteticky vyvoláno **na provider callback hranici**. Samotné HTTP 503 může správně získat warm snapshot a proto nemusí vést k chybovému UI. Po jedné syntetické `TMDBError` se další aktivace volá skutečnou provider operací s původními argumenty. Produkční kód obsahuje tuto větev běžně; syntetická injekce slouží jen k jejímu deterministickému ověření.

**Neověřeno:** reálné účty, produkční cloudové mutace, skutečné přehrání filmu/traileru a dokončené stahování. Ověřeny jsou pouze handoffy do existujících rutin. Neověřována jsou jiná zařízení, Kodi verze, skiny, ARM, Linux, vzdálená VFS ani hotová podpora reálného vzdáleného účtu.

Historická **44 PNG zůstávají zachována** v [původním indexu](nocturne-subpages-png/index.md) a nejsou přepisována.
