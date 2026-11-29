# Nocturne Uppercase Header Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Zobrazovat v hlavičce obou Nocturne layoutů přesný text `YAWSP` bez dalších změn identity, fontu nebo navigace.

**Architecture:** Jde o deterministickou změnu dvou statických WindowXML labelů; nepřidává se runtime logika. Aktivní fontset i Noto fallback použijí stejnou prezentaci loga.

**Tech Stack:** Kodi 21.2 WindowXML, Python 3 `unittest`, izolovaný Windows/Kodi A/B harness.

**Spec:** `docs/superpowers/specs/2026-11-27-nocturne-uppercase-header-design.md`

## Global Constraints

- Změnit pouze `YAWsP` → `YAWSP` v hlavičce obou Nocturne layoutů.
- Zachovat font a geometrii hlavičky, navigaci, addon ID `plugin.video.yawspreloaded`, název `YAWsP Reloaded` a původní ikonu.
- Ověřovat pouze v izolovaném Kodi s loopback daty, ne v hlavním profilu ani s reálnými účty.
- Bez commitu, merge, push, tagu, release nebo instalátoru.

## Review Focus

- Aktivní Segoe UI layout i Noto fallback musí používat stejné uppercase logo — vlastní XML aserce v Tasku 1.
- Širší uppercase text nesmí změnit geometrii hlavičky ani navigaci — existující kontroly pozic v Tasku 1 a nativní snímek v Tasku 2.
- Globální identita doplňku nemá být přepsána — existující `test_original_branding_and_icon_are_preserved` v Tasku 2.

---

### Task 1: Uppercase nativní hlavička

**Files:**
- Modify: `resources/skins/default/720p/NetflixFontsetHome.xml`
- Modify: `resources/skins/default/720p/NetflixHome.xml`
- Test: `tests/test_nocturne_fontset_home.py`
- Test: `tests/test_netflix_window.py`

**Interfaces:**
- Consumes: existující segmentace XML kontrol hlavičky v testech.
- Produces: přesný statický label `YAWSP` v obou layoutech; žádné nové Python API.

- [x] Upravit existující testy výběru brand kontroly tak, aby vyžadovaly `YAWSP` v aktivním i fallback XML; nechat beze změny kontrolní pozici/font kontroly.
- [x] Spustit `python -m unittest tests.test_nocturne_fontset_home tests.test_netflix_window -v` a ověřit FAIL právě kvůli dosavadnímu `YAWsP`.
- [x] Změnit pouze text brand labelu na `YAWSP` v obou uvedených XML.
- [x] Zopakovat stejný příkaz; očekávání PASS.

### Task 2: Regresní a nativní vizuální ověření

**Files:**
- Evidence: existující izolovaný harness mimo repozitář a nový run v jeho `runs/` adresáři; žádný nový produkční soubor.

**Interfaces:**
- Consumes: dva upravené layouty z Tasku 1.
- Produces: nový nativní snímek a průchod celé regresní sady; nevzniká release.

- [x] Spustit `python -m unittest discover -v` a doložit nulu selhání.
- [x] Spustit existující sekvenci `python <isolated-harness>/run_task4.py nocturne-uppercase-header nocturne`; vyžadovat všechny kontroly PASS a aktivní `Nocturne` během okna. Po zavření se má obnovit pouze přesná původní hodnota testovacího profilu.
- [x] Prohlédnout `nocturne-six-visible.png` a ověřit čitelné `YAWSP`, nezměněnou hlavičku/navigaci a zachovaný hero titulek.
- [x] Spustit `python scripts/verify_release.py` a `git diff --check`; ponechat vše necommitnuté.
