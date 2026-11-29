# Nocturne Dynamic Hero Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Zobrazit celý popis hero bloku bez překrytí CTA nebo řad a posunout obsah podle skutečné nativní výšky textboxu.

**Architecture:** Oba XML layouty použijí nativní Kodi automatickou výšku textboxu s minimem dvou řádků. `NativeNetflixWindow` po zpracování textu jednorázově probudí kontrol `59999`, na GUI vlákně přečte výšku `1004`, spočte přírůstek od původního minima a jednotně přepočítá CTA, řady i rámeček fokusu.

**Tech Stack:** Python 3.8+, Kodi 21 `xbmcgui.WindowXML`, XML skin layout, `threading.Timer`, `unittest`.

**Spec:** `docs/superpowers/specs/2026-11-29-nocturne-dynamic-hero-design.md`

## Global Constraints

- Krátký popis zachovává dosavadní geometrii: minimum `45` v `default` a `41` v `nocturne`; CTA začíná na `y=329`.
- Nepoužívat odhad zalomení z počtu znaků, zkracování textu ani limit počtu řádků.
- Pracovní vlákno smí vykonat jen existující primitivní `Control.SetFocus(59999)`; čtení a změny controlů probíhají výhradně na GUI vlákně.
- Neměnit dva chráněné dokumenty `2026-11-26-netflix-alternative-ui*.md`, `userdata`, účty ani profily.

## Review Focus

- Návrat z dlouhého na prázdný/krátký popis musí vynulovat posun; test v Tasku 1 přepíná obě výšky a kontroluje původní souřadnice.
- Všechny CTA, ikona `1013`, nadpisy, „zobrazit vše“, karty i čtyři části rámečku sdílejí jeden offset; parametrizovaný test v Tasku 1 kontroluje úplný inventář.
- Zpožděný timer po novějším textu nebo zavření nesmí probudit starou geometrii; test v Tasku 2 používá generaci a stornování timeru.
- Desetinná nativní výška se zaokrouhlí nahoru pomocí `math.ceil`, aby poslední ink pixel nepřekryl navazující prvek; test v Tasku 1 používá neceločíselnou výšku.
- Opakovaná notifikace se stejnou výškou nemá znovu sestavovat obsah řad; test v Tasku 1 hlídá `reset` a `addItems` při idempotentním reflow.

---

### Task 1: Nativní automatická výška a jednotný reflow

**Files:**
- Modify: `resources/skins/default/720p/NetflixHome.xml:27`
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml:27`
- Modify: `yawsp_app/nocturne_action_layout.py`
- Modify: `yawsp_app/netflix_window.py:765-852,980-1110,1602-1614`
- Test: `tests/test_nocturne_fontset_home.py`
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: `Control.getHeight()` z textboxu `1004`, dosavadní `_action_presentation()`, `_render_rail_controls()` a `_update_focus_frame(control_id)`.
- Produces: `action_layout.plot_offset(layout_family: str, measured_height: float) -> int`; `NativeNetflixWindow._apply_hero_layout() -> bool`, která nastaví internní `_hero_layout_offset`, přepočítá CTA/řady/fokus a vrátí, zda se offset změnil.

- [ ] **Step 1: Write failing XML and geometry tests**

V `test_nocturne_fontset_home.py` nahradit dosavadní test pevných dvou řádků kontrolou `<height min="41">auto</height>` pro fontset a `<height min="45">auto</height>` pro klasický layout. Původní `posy` (`278`/`282`) a CTA (`329`) v XML zůstanou výchozí hodnotou.

V `test_netflix_window.py` přidat test: nastavit skutečnou mock výšku `1004` na `82.25`, zavolat `_apply_hero_layout()` a ověřit offset `42` pro minimum `41` (u výchozího klasického okna použít odpovídající minimum `45`). Kontrolovat `1013` na `342 + offset`, CTA na `329 + offset`, první nadpis/more/list na `385/385/416 + offset`, druhé na `544/544/576 + offset` a fokusové rámečky na odpovídajících y + offset. Při opakovaném volání nesmí dojít k `reset` ani `addItems`; po návratu výšky na minimum musí být vše na původních souřadnicích.

- [ ] **Step 2: Run focused tests to verify RED**

Run: `python -B -m unittest tests.test_nocturne_fontset_home tests.test_netflix_window.NetflixWindowTests -v`
Expected: FAIL pro chybějící XML auto-height a `_apply_hero_layout`.

- [ ] **Step 3: Implement native auto-height and pure offset**

V XML použít přesně `<height min="45">auto</height>` a `<height min="41">auto</height>`. Do `nocturne_action_layout.py` doplnit mapu minimálních výšek a `plot_offset`, která vrací `max(0, math.ceil(measured_height) - minimum)`.

- [ ] **Step 4: Implement one shared vertical offset in the window**

Inicializovat `_hero_layout_offset = 0`. `_action_presentation()` použije `ACTION_Y + _hero_layout_offset`; jeho dosavadní signatura už obsahuje pozice, takže změna offsetu invaliduje CTA zápisy. `_render_rail_controls()` a `_update_focus_frame()` přičtou stejný offset k dosavadním y souřadnicím. Ikona `1013` se posune v `_update_action_buttons()` spolu s CTA při zachování x a visibility.

`_apply_hero_layout()` přečte `1004.getHeight()`, spočte nový offset, při shodě vrátí `False`; jinak uloží offset, zavolá `_update_action_buttons()`, `_render_rail_controls()`, `_update_focus_frame(self.getFocusId())` a vrátí `True`. Dedikované layout `onFocus(59998)` zavolá tuto metodu; operační `onFocus(59999)` ponechá výhradně drain operací.

- [ ] **Step 5: Run focused tests to verify GREEN**

Run: `python -B -m unittest tests.test_nocturne_fontset_home tests.test_netflix_window.NetflixWindowTests -v`
Expected: PASS; původní pozice při mock minimu zůstávají nezměněné.

---

### Task 2: Odložené nativní měření, životní cyklus a úplná validace

**Files:**
- Modify: `yawsp_app/netflix_window.py:105-180,1084-1110,1562-1614`
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: Task 1 `_apply_hero_layout()`, existující `notification_dispatcher` a nový testovací `layout_notification_dispatcher` s runtime fallbackem na `xbmc.executebuiltin`.
- Produces: `NativeNetflixWindow._schedule_hero_layout() -> None` a `_cancel_hero_layout() -> None`; po nativním layoutu probudí pouze dedikované `59998`, kde proběhne reflow z Tasku 1.

- [ ] **Step 1: Write failing scheduling and stale-event tests**

Mocknout `threading.Timer` použitý v `netflix_window`. Po změně `setText` ověřit jediný odložený wakeup s textem `Control.SetFocus(59998)`. Zachytit callback a teprve po něm nastavit mock výšku textboxu, čímž test simuluje nativní zpracování mezi `setText` a notifikací. Novější text musí starý timer zneplatnit generací; `close()` a `close_resources()` musí timer stornovat a callback po zavření nesmí volat dispatcher. Dispatcher v testu nesmí číst ani měnit controly, pouze spustit syntetické `onFocus(59998)` na GUI testovacím vlákně. Operační testovací sady použijí oddělený no-op layout dispatcher, aby časování layoutu neměnilo jejich čekání na outcome.

- [ ] **Step 2: Run scheduling test to verify RED**

Run: `python -B -m unittest tests.test_netflix_window.PresentationInvalidationTests -v`
Expected: FAIL pro dosud chybějící plánování reflow.

- [ ] **Step 3: Implement generation-fenced deferred wakeup**

Po změně hero dokumentu a `1004.setText(plot)` zavolat `_schedule_hero_layout()`. Metoda zruší předchozí lokální timer, zvýší generaci a vytvoří daemon `threading.Timer(0.05, callback)`. Callback pod zámkem zkontroluje generaci a `closed`; mimo zámek zavolá pouze layout dispatcher `Control.SetFocus(59998)` bez kontextu controlů. Nový job nahradí starý, takže se nehromadí notifikace při rychlém procházení karet.

`_cancel_hero_layout()` zvýší generaci, stornuje a odpojí uložený timer. Volat ji při startu uzavírání v `close()` a `close_resources()` před zrušením prezentačního stavu; nevolat `join` na GUI vlákně.

- [ ] **Step 4: Run focused and full verification**

Run: `python -B -m unittest tests.test_netflix_window.NetflixWindowTests tests.test_nocturne_operation_coordinator -v`
Expected: PASS, včetně existujícího drain/focus chování `59999`.

Run: `$env:PYTHONPATH=(Get-Location).Path; python -B -m unittest discover -s tests`
Expected: všechny testy PASS (dosavadní baseline `1033` plus nové regresní testy; pouze známé platformní skipy).

Run: `python -m compileall -q yawsp_app tests`
Expected: exit `0`.

- [ ] **Step 5: Inspect diff and commit only this approved change**

Ověřit `git diff --check`, povolený seznam změněných souborů a absence změn chráněných dokumentů. Commit: `fix(nocturne): reflow hero below native plot height`. Nativní vykreslení následně ověří uživatel v Kodi na PC; bez toho hlásit pouze automatizované důkazy.
