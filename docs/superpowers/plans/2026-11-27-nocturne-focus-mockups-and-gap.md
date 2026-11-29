# Nocturne Focus Mockups and Gap Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Posunout hero o další 3 px nahoru a vytvořit tři vzhledové PNG návrhy vnitřního fokusu bez nasazení jedné varianty do produkce.

**Architecture:** Zachovat existující statické a runtime koordinace v jedné synchronní změně. Tři obrazové návrhy budou kompozicemi posledního skutečného Kodi screenshotu, nikoli nově vymyšleným UI/fontem. Produktivní focus asset zůstává zatím beze změny.

**Tech Stack:** Kodi 21.2 WindowXML, Python 3 `unittest`, Pillow, izolovaný PrintWindow.

**Spec:** `docs/superpowers/specs/2026-11-27-nocturne-focus-mockups-and-gap-design.md`

## Global Constraints

- Další 2 grid px = 3 px nahoru, celkem 15 px proti původnímu stavu.
- Tři PNG návrhy, plné 1920×1080 plátno, stejná reálná Nocturne UI data; žádné vnější značky mimo kartu.
- Bez commitu, merge, push, tagu, release nebo instalátoru.
- Bez nahrazení produktivní fokus grafiky dříve, než uživatel vybere variantu.

## Review Focus

- Aktivní/fallback layout a dynamický Trailer musí mít stejný posun; regresní test v Tasku 1.
- Výběr musí být na první kartě viditelný i bez vnějšího těžkého rámečku; vizuální kontrola v Tasku 2.
- Výstupy musí být právě tři odlišná PNG se správnou dimenzí a skutečnými snímky; kontrola hashů/pixelů v Tasku 2.
- Nocturne a ostatní navigace/texty nesmí regresovat; úplná sada a nativní matice v Tasku 3.

---

### Task 1: Další malý posun hero bloku

**Files:**
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Modify: `yawsp_app/netflix_window.py`
- Modify: `tests/test_nocturne_fontset_home.py`
- Modify: `tests/test_nocturne_natural_text.py`
- Modify: `tests/test_netflix_window.py:415-463`

- [x] Upravit testy: kicker `176`, titulek `194/197`, metadata `260/261`, plot `285/289`, všechny akce `336`, ikona `349` a dynamický Trailer s `position=(187,336)`.
- [x] Spustit `python -m unittest tests.test_nocturne_natural_text tests.test_nocturne_fontset_home tests.test_netflix_window -v` a ověřit RED proti starým hodnotám.
- [x] Posunout přesně tyto statické a runtime prvky o 2 grid px Nahoru.
- [x] Zopakovat stejný příkaz a doložit PASS.

### Task 2: Tři PNG focus návrhy

**Files:**
- Create: `docs/verification/2026-11-27-nocturne-focus-mockups/01-inner-outline.png`
- Create: `docs/verification/2026-11-27-nocturne-focus-mockups/02-bottom-accent.png`
- Create: `docs/verification/2026-11-27-nocturne-focus-mockups/03-corner-brackets.png`
- Create: dočasný kompoziční skript v povoleném Temp adresáři, nikoli runtime kód.

- [x] Porovnat oblast původního vnějšího rámečku se skutečným obdélníkem první karty a připravit stejný snímek bez starého outline.
- [x] Vykreslit tři zadané vnitřní varianty: jemný obrys, spodní akcent a rohové značky; beze změny rozměrů karty a textu.
- [x] Ručně prohlédnout PNG a programově ověřit právě tři řádné soubory s dimenzí 1920×1080, různými hashemy a značkami pouze uvnitř zamýšlené karty.
- [x] Zanechat `resources/skins/default/media/card-focus.png` nedotčený dokud uživatel nevybere řešení.

### Task 3: Regresní a release kontrola

- [x] Spustit `python -m unittest discover -v`, doložit nulu selhání a zachovat skutečný počet testů v přepisu výstupu.
- [x] V izolovaném harnessu vytvořit nový základní nativní snímek a vyžadovat kompletní PASS stávající matice.
- [x] Spustit `python scripts/verify_release.py` a `git diff --check`; zdokumentovat návrhy a ověřený posun bez označení jedné focus varianty jako implementované.
