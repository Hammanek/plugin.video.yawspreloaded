# Nocturne Extra Hero Gap Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Zvětšit mezeru mezi hero obsahem a `Můj watchlist` dalším posunem o 6 obrazových px nahoru, beze změny přirozených textů a navigace.

**Architecture:** Opakuje se stejná vyzkoušená změna souřadnic v obou statických layoutech. Dynamický Trailer použije shodnou Y hodnotu; karty, nadpisy řad a focus frame se nezmění.

**Tech Stack:** Kodi 21.2 WindowXML, Python 3 `unittest`, izolovaný Kodi PrintWindow.

**Spec:** `docs/superpowers/specs/2026-11-27-nocturne-extra-hero-gap-design.md`

## Global Constraints

- Další posun přesně 4 grid px = 6 obrazových px nahoru, celkem 12 px proti původní poloze.
- Zachovat přirozené nativní texty, `YAWSP`, Nocturne scope, fonty, obsah, karty a ovládání.
- Bez commitu, merge, push, tagu, release nebo instalátoru.

## Review Focus

- Fallback i aktivní layout musí používat shodný posun; statická kontrola v Tasku 1.
- Dynamická pozice Traileru nesmí zůstat na staré Y; runtime kontrola v Tasku 1.
- Přirozený text a Nocturne scope nesmí regresovat; ponechané testy v Tasku 2.
- Vstupy mezi řadami a fontová obnova při zavření musí pokračovat; nativní matice v Tasku 2.

---

### Task 1: Dodatečná mezera hero bloku

**Files:**
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `yawsp_app/netflix_window.py:365-367`
- Modify: `tests/test_nocturne_fontset_home.py:59-74,103-111`
- Modify: `tests/test_nocturne_natural_text.py`
- Modify: `tests/test_netflix_window.py:415-463`

**Interfaces:**
- Consumes: stávající statické hero ID a dynamickou `_update_action_buttons()`.
- Produces: pouze souřadnice Y; žádné nové API.

- [x] Upravit existující testy tak, aby kicker vyžadoval `178`, aktivní/fallback titulek `196/199`, metadata `262/263`, plot `287/291`, akce `338`, ikonu `351`; `1009` má v runtime `position=(187,338)`.
- [x] Spustit `python -m unittest tests.test_nocturne_natural_text tests.test_nocturne_fontset_home tests.test_netflix_window -v` a potvrdit FAIL proti starým hodnotám.
- [x] Posunout všechny odpovídající statické prvky o 4 grid px a dynamický Trailer z `342` na `338`.
- [x] Zopakovat stejný příkaz; očekávání PASS.

### Task 2: Celkové a vizuální ověření

**Files:**
- Evidence: nový izolovaný harness run a aktualizovaný verification report.

- [x] Spustit `python -m unittest discover -v` a doložit nulu selhání.
- [x] Spustit `python <isolated-harness>/run_task4.py nocturne-extra-hero-gap nocturne`; vyžadovat všechny kontroly PASS, přirozený label, `Nocturne` během okna a obnovení původního fontu až po zavření.
- [x] Prohlédnout nový snímek a porovnat větší mezeru proti `nocturne-natural-title-step-probe`.
- [x] Spustit `python scripts/verify_release.py` a `git diff --check`; zachovat práci necommitnutou.
