# Nocturne dokončení podstránek Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Dokončit stávající Nocturne podstránky, jejich akce, fokus, kontextová metadata a prázdné/chybové/loading stavy a ověřit je na reálném izolovaném Kodi.

**Architecture:** Zachovat jeden WindowXML kontroler, sdílené layouty a existující synchronní provider API. Vizuální stavy se odvozují od aktuální `Rail`/`Card`; hierarchické obrazovky udržují vlastní kartu TV detailu; fyzické akce se skrývají, řadí a fokusují jedním společným mechanismem. Nativní harness instrumentuje pouze ověřovací kopii, nikdy produkční profil ani produkční služby.

**Tech Stack:** Python 3 `unittest`, Kodi 21.2 `WindowXML`, Estuary, Windows, existující loopback fixtures, JSON-RPC a PrintWindow PNG.

**Spec:** `docs/superpowers/specs/2026-11-27-nocturne-subpage-completion-design.md`

## Global Constraints

- Kicker `1012` je neviditelný a prázdný; nezobrazovat ani neodvozovat průběh sledování.
- Zachovat `YAWsP Reloaded`, `YAWSP` pouze v Nocturne hlavičce, původní ikonu, ID `plugin.video.yawspreloaded` a Nocturne jako výchozí režim; explicitní Classic/bookmarky zůstávají kompatibilní.
- Zachovat přirozené nativní textové labely, aktuální scoped `Nocturne` font, posun hero, čtyřdílný fokus 190×2 / 2×120 na kartě 194×120 a `B8F6F6F7`.
- Zachovat přesné životní cykly a restore předchozího fontu při zavření i výjimce.
- Žádný nový async worker, nová provider služba, produkční profil, vzdálená služba či reálná mutace. Pouze izolované Kodi a syntetická data.
- Žádný commit, merge, push, tag, release, installer ani produkční archiv. Aktualizovat README uživatelskou dokumentaci změn, ale nedeclarovat ani nevytvářet release.
- Baseline je 757 testů OK (3 skipped) v 79,614 s. Předchozí Home native 26/26 musí projít znovu nezměněný.

## Review Focus

- Číslo epizody versus počet epizod sezóny; sezóna má `1. sezóna • 5 epizod`, nikoli `S01E05` — Task 4 test.
- Nulová/záporná/zaokrouhlovaná délka a skloňování počtu epizod v cílových jazycích — Task 4 tabulkové testy a lokalizace.
- Skrytí právě fokusovaného akčního prvku a prázdný seznam; fokus musí skončit na dosažitelném prvku bez volání neviditelné akce — Task 2 a Task 5.
- Více pásem/stránek, error/loading přechod, zachování query/offset při opakovaném kliknutí či Backu — Task 3 a Task 5.
- Dlouhé lokalizované CTA, text souboru bez artworku a nepřekrývající se pozicované akce v `1005..1011` — Task 2 a native kontrola Task 6.

---

### Task 1: Zrušit kicker a učinit „zobrazit vše“ podmíněným

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Test: `tests/test_netflix_window.py`, `tests/test_nocturne_fontset_home.py`, `tests/test_nocturne_natural_text.py`

**Interfaces:**
- Produces: `_show_more_for_rail(rail) -> bool`; ID `1012` zůstává v XML, ale je `visible=false` a prázdné.

- [ ] **Step 1:** Přepiš starý test očekávající „POKRAČOVAT VE SLEDOVÁNÍ“ na assert prázdného a skrytého `1012`; přidej v obou XML kontrolu `visible=false`, původných fontů/pozic a žádného zobrazeného textu.
- [ ] **Step 2:** Přidej test, který v `search`, `files`, `queue`, `history`, `seasons`, `episodes` nalezne neprázdnou řadu a ověří `530x.visible is False`. Stejný test nechává link viditelný u `watchlist_*` a čtyř `_SOURCES` jen pokud obsahuje karty a řada je zobrazená.
- [ ] **Step 3:** Spusť `python -m unittest tests.test_netflix_window.NativeWindowTests.test_home_has_six_rails_and_lazy_only_first_public_category tests.test_nocturne_fontset_home.PairedFontsetLayoutTests -v`; očekávej FAIL úmyslně změněného očekávání a stále viditelného More venku podporovaných rout.
- [ ] **Step 4:** Skryj a vyprázdni kicker v `onInit` a XML. V `_render_rail_controls` zaveď výše uvedený predikát a použij `visible and bool(rail.cards) and self._show_more_for_rail(rail)`; handler `530x` se nemění.
- [ ] **Step 5:** Spusť stejné testy plus `python -m unittest tests.test_netflix_webshare -v`; očekávej PASS. Ověř, že starý localization ID `30460` zůstal kompatibilní mimo tento label.

### Task 2: Jednotné akce, pořadí, TV CTA a živý fokus

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Modify: `resources/settings.xml` pouze pokud obsahuje stejná nová localization ID; jinak žádná změna
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`, `tests/test_resources.py`

**Interfaces:**
- Produces: `_layout_action_buttons(visible_ids) -> None`, `_focus_after_actions(previous_focus) -> None`; `_visible_actions` je setříděný seznam skutečně zobrazených control ID s pořadím `1005,1006,1007,1008,1009,1010,1011`.

- [ ] **Step 1:** Přidej lokalizované „Show seasons“ do všech tří jazyků na nové volné ID (30465) a do testovacího `Addon`; přidej kontrolu lokalizačního ID do stávajících resources testů.
- [ ] **Step 2:** Napiš test TV detailu: primární CTA je „Zobrazit sezóny“, otevírá stejný flow seasons jako předtím; movie/file/episode CTA se nemění. Aktualizuj přímý assert XML primárního labelu na proměnlivý runtime text, nikoli falešné staré TV UI.
- [ ] **Step 3:** Napiš tabulkový test kombinací home, movie detail, TV detail, watchlist, file detail, fronta, historie a paging. Pro každý ověř, že `_visible_actions` postupně roste, X začíná 32 a další X = předchozí X + pevná XML šířka (`149,174,174,174,63.453,150,140`) + 6, a že šířky/pozice se neliší mezi oběma layouty. Každé viditelné tlačítko má Left/Right z devizního pořadí a `onup/ondown` cíle zůstávají dosažitelné.
- [ ] **Step 4:** Red/step: spusť cílené tři testy, zachyť staré pozice a starý TV CTA jako selhání.
- [ ] **Step 5:** V `_update_action_buttons` sestav všechny visibility booleany najednou; popisky urči stejně jako dosud, ale TV primární použij 30465. `_layout_action_buttons` spočítá pozice pro viditelné akce s desetinným `float` výpočtem bez převodu přes fontovou metriku. Skrytým akcím nepřiřazuj do pořadí.
- [ ] **Step 6:** Pro nově skrytý `previous_focus` v `1005..1011` zavolej `_focus_after_actions`: první viditelnou akci, jinak první dosažitelný `5001..5006`, jinak `2001`. Nespouštěj ho, když se akce neskryla nebo byl fokus už na listu. Ověř rekurzivně, že `setFocusId` nezpůsobí nové načtení stejneho railu.
- [ ] **Step 7:** Spusť `python -m unittest tests.test_netflix_window tests.test_netflix_webshare tests.test_nocturne_fontset_home tests.test_nocturne_natural_text tests.test_resources -v`; potom celý `python -m unittest discover -v`. Zachovej starý klik handler mapping a žádné automatické přehrání.

### Task 3: Loading placeholder a retry pro Webshare kolekce a výsledky

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Produces: `_show_loading(index) -> None` a jednovstupní `_retry_webshare_rail(rail) -> Rail`. Nemanipuluje se s backend generacemi kromě existující `_discovery_retries` pro public rails.

- [ ] **Step 1:** Přidej novou hodnotu „Loading…“ na 30466 (stávající 30448 „Spouštím…“ neměň). Test provideru si v callbacku přečte `controller.rails[0].status` a text první položky `5001`, čímž doloží stav `loading` + „Načítám…“ před voláním a finální content/error po něm. U provider failure musí náhrada skončit jako error, ne jako trvalý loading.
- [ ] **Step 2:** Přidej test files: první pokus selže s lokalizovanou chybou 30402; druhý klik na viditelný rail zopakuje stejné `query`, offset, category a sort. Offset se nemá resetovat ani pustit jiný query. Přidej parametrizované queue/history testy retry s `files` prázdnými a zaplněnými; žádná reálná mutace.
- [ ] **Step 3:** Ověř, že public/watchlist retry zůstalo jen jedno volání a používá stávající generaci, a že chybný výsledek během retry nemá viditelné tlačítko More. Spusť až RED.
- [ ] **Step 4:** Před cold public načtením a každým retry zavolej `_show_loading`, který nahradí příslušnou řadu stejným klíčem/titlem, `Rail(status="loading")` a okamžitě `_render_rail_controls()`. Neprováděj dotaz dvakrát ani nespouštěj vlákno. Handlery exception obal stávající lokalizovaným error fallbackem.
- [ ] **Step 5:** Retry `files` použije stejné provider argumenty a aktualizuje pouze odpovídající rail/paging po úspěchu; zachová původní previous/next při neúspěchu. Retry `queue/history` použije `webshare_collection(self.screen)`; nezavírej okno a neztrácej history stack. Nemanual refresh prázdného watchlistu zdvojovat s obecném retry.
- [ ] **Step 6:** Spusť cílené testy a pak celý discover. Native akceptaci mid-request repaint omez skutečností synchronního GUI callbacku; eviduj callback stav, nikoli falešný transient screenshot.

### Task 4: Skutečná metadata episod a sezón, kontextové prázdno

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Modify: `resources/language/resource.language.cs_cz/strings.po`
- Modify: `resources/language/resource.language.en_gb/strings.po`
- Modify: `resources/language/resource.language.sk_sk/strings.po`
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`, `tests/test_resources.py`

**Interfaces:**
- Produces: `_card_metadata(card) -> list[str]`. `card.season/episode/duration` se používají pouze podle hodnot a typu `card.media`.

- [ ] **Step 1:** Přidej 30467 `S{0:02d}E{1:02d}`, 30468 `{0} min`, 30469 `{0} min`, slovensky cs/sk…, a samostatné 30470/30471/30472 pro 1 epizodu / 2–4 epizody / 5+ epizod podle cs/sk pravidel; en použije singular/other. CS: `1 epizoda`, `2–4 epizody`, `5+ epizod`; SK: `1 epizóda`, `2–4 epizódy`, `5+ epizód`. Sezóna jako název stávající localized 30410, metadata se nesmí vyrábět z `episode_count` jako E-number.
- [ ] **Step 2:** Test epizody S01E04, runtime 1440 sekund => `S01E04 • 2024 • 8,4 • 24 min`; genre není zařazeno jako vymyšlené data. Doba 0/záporná chybí; 1490 sekund => 25 minut; 90 sekund => 2 minuty pomocí Python round? Použij explicitně celočíselné `(seconds + 30) // 60`, aby výsledek pro kladné sekundy byl deterministický (90 => 2), hodnotu neskracovat. Runtime chybí neu něpozitivní typu bez vyhození UI.
- [ ] **Step 3:** Test sezóny má název `Sezóna 1` a metadata `5 epizod` (plus žádný rating 0.0 ani rok 0), podle cs/sk plural testu 1/2/5; prázdná queue/history zobrazí konkrétní 30473 `Fronta je prázdná` / 30474 `Historie je prázdná`; files zachová 30440.
- [ ] **Step 4:** Až RED implementuj lokální `_card_metadata`; zachovej rok/rating/genres u běžných titulů a formát desetinné čárky, pro episode se vynechá genre, protože nemá v `Card`. Výstup sestav v `_update_hero` do stávajícího `1003`, neměň titul/art/fonty. Pro season aktuální CTA stále otevírá epizody, nikoli „Find on Webshare“ podruhé.
- [ ] **Step 5:** Error předčí prázdno, loading error i prázdno: `rail.error or loading text or context empty text`. Prázdná kolekce nedostane karty/obrys ani nečinný view-all.
- [ ] **Step 6:** Zaznamenej lokalizační záznamy a spusť cílené metadata/resource/webshare testy, pak celý discover; žádné test-fixture změny data, která by změnily backend kontrakt.

### Task 5: Hierarchie detail/sezóny/epizody a fokus po operacích

**Files:**
- Modify: `yawsp_app/netflix_window.py`
- Test: `tests/test_netflix_window.py`, `tests/test_netflix_webshare.py`

**Interfaces:**
- Produces: `_screen_detail_card(screen) -> Card|None` a `_restore_back(destination)`; detaily/schůzky používají stávající controller stack.

- [ ] **Step 1:** Přidej test exaktní cesty: shows → TV detail → seasons → episodes → Back seasons → Back TV detail (stejná `detail_card` a původní origin) → Back shows. Ověř, že Back do TV detailu nevyvolá další `open_seasons`, a v listu zůstane zvolená sezóna po prvním Backu.
- [ ] **Step 2:** Přidej test primárního fokusu po zhlédnutí z `1007`: pokud nový detail nemá watched, má focus přejít na první viditelnou akci a Kodi ji skutečně zobrazit; pokud zůstane, neměnit focus. Po queue/history removal na poslední kartě se context refreshne a fokus je na list s empty state nebo první akcí výsledku; Back nevolá skryté `2006/2007`.
- [ ] **Step 3:** Do ověření přidej re-render po `info`, `download`, trailer a queue, plus check closed=False a absence náhodného playbacku. Zamezit dvojímu načtení vlivem `setFocusId` na rail.
- [ ] **Step 4:** Ověř RED: současný Back ze sezón vrací shows, `detail_card=None` při obecném backu a hidden CTA může držet focus.
- [ ] **Step 5:** V `_show_seasons` u detailu nejprve `controller.push_screen("detail", ())`, pak nastavení screen/rail; kartu detailu ponechaj. `_screen_detail_card` vrací card pouze pro `detail` nebo podporované seasons/episodes kontexty. `_restore_back` obnovuje `controller.screen`, rails a jejich focus, v detailu label a origin; do původní categories znovu nezavádí starý detail card.
- [ ] **Step 6:** Po mutacích zachovej stávající nearest-card selection a zavolej `_focus_after_actions(previous_focus)` jen když je potřeba. Po prázdné refresh kolekci nepřehrávat ani nechodit na skryté navigace. Zachovej idempotentní close.
- [ ] **Step 7:** Spusť targeted tvůrčí/regresní testy a celý discover. Teprve potom spusť předchozí final Home native 26/26 pro kontrolu absence regrese vizuálu.

### Task 6: Aktuální nativní podstránková matice

**Files:**
- Create outside runtime: `C:/Users/jkrat/AppData/Local/Temp/opencode/kodi-netflix-task4/run_nocturne_subpages.py`
- Modify outside runtime, jen pokud je nutné: `C:/Users/jkrat/AppData/Local/Temp/opencode/kodi-netflix-task4/test_sendclick.py` a `probe_netflix.py` ke zjištění skutečných labels/visibility/focus
- Create: `docs/verification/2026-11-27-nocturne-subpages.md`
- Modify: `README.md` s uživatelskými funkcemi a omezením ověřeného prostředí; žádné verzování/releasové tvrzení

**Interfaces:**
- Consumes: stávající loopback `valid_trailer_fixture`, izolované Kopie Kodi/Task1 harness a produkční kód + testové instrumentační wrappers.

- [ ] **Step 1:** Přidej syntetický scénář do kopie harnessu (ne production), který nastartuje Kodi 21.2 Estuary 1920×1080, čeká na nové eventy a jde jen přes viditelné top-nav/cards/actions. Native PNG vydávej po ustálení a zaznamenej focus, `screen`, text, visible controls a offsety; nepoužívej pouze staré wait queries, které mohou vrátit důkaz z předchozí stránky.
- [ ] **Step 2:** Ověř Home → Movies/Shows → lazy rail, watchlist obě kategorie, Search → query → files (obsah/empty/error/paging) → file detail; Webshare jsou loopback bez reálných accountů či mutací.
- [ ] **Step 3:** Ověř TV CTA → seasons → episodes S01E04 a runtime; Back episodes→seasons→detail→shows po fyzickém vstupu. Přidej PNG a assert konkrétního labelu/detailu, ne jen timestampů.
- [ ] **Step 4:** Ověř Search utility karty → queue/history/settings, prázdné i populated data, fokus a návrat. Pro settings dolož zavření nativního settings dialogu a návrat do stejného Nocturne. Proveď syntetickou mutaci a watched/queue/history refresh, kontrolou konkrétního skutečného focus control.
- [ ] **Step 5:** V loading testu zaznamenej provider callback stav/pořadí a po dokončení error/success+retry screenshot; nepředstavuj final PNG za mid-request screenshot. Až event loop umožní skutečný transient loading, dokazuj odděleně; limit explicitně zaznamenej.
- [ ] **Step 6:** Spusť původní `nocturne-final-layout-verified`, porovnej 26/26, font restore 3 hodnoty, native zápis absence exception a PNG všech scénářů. Pokud selže harness, neoznačuji acceptance bez opaku důkazu.
- [ ] **Step 7:** Ulož evidence seznam fakticky provedených PNG/kontrol, hash zdrojů a případných harness instrumentací, chybové stavy a neprokázané věci. README popisuje skutečné chování a aktuální scope; neodkazovat na starou 271/271 jako aktuální PASS.

### Task 7: Nezávislé review, celkové brány a závěr

**Files:**
- Modify: `docs/verification/2026-11-27-nocturne-subpages.md` pouze podle naměřeného výsledku
- Modify: `README.md` v případě zjištěných rozporů dokumentace
- Neprovádět změny v nezávislé read-only fázi před schválením nápravy

- [ ] **Step 1:** Spusť `git diff --check` a parse všech XML/PO změn bez dalších modifikací; spusť finální `python -m unittest discover -v` a zaznamenej aktuální počet, čas, skipy a exit 0.
- [ ] **Step 2:** Ziskej fresh read-only review celkového diffu a matici kritérií: kicker, akce/fokus, back, retry, plural/runtime, identity/font/scope, skutečné native důkazy. Chybějící testy nebo důkazy nevyhlašuj hotovo; oprav jen jednoznačně reprodukovaný problém dalším TDD cyklem.
- [ ] **Step 3:** Sepiš stav ověřeno/limitováno/neověřeno pro každou stránku a runtime. Potvrď, že předchozí font restore a Nocturne tvar zůstaly a že nebyl proveden commit/merge/push/tag/release.
- [ ] **Step 4:** Předej uživateli stručný report s cestou k evidence a výsledky testů; nedeklaruj release ani plnou podporu jiných Kodi/skinů/platforem bez nového důkazu.
