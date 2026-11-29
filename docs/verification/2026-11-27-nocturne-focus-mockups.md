# Nocturne — tři varianty vnitřního ohraničení vybrané karty

Datum: 2026-11-27.

Toto jsou **vizuální návrhy k výběru**, ne automatické nasazení nového focus stylu. Do produkčního `resources/skins/default/media/card-focus.png` nebylo při jejich vytváření zasaženo.

## Vstup a společné podmínky

Společný podklad je skutečný nativní PrintWindow z izolovaného Kodi 21.2 / Estuary (`nocturne-focus-mockups-and-gap`). Vstupní Nocturne UI zůstává zachované: `YAWSP`, jeden nativní titulek bez vlastního trackingu, přirozený kerning, původní navigace a karty. U všech variant je hlavní průhled první karty omezen na její existující hranici; nové značky nevytvářejí vnější offset.

- **1 — [Vnitřní tenký obrys](2026-11-27-nocturne-focus-mockups/01-inner-outline.png)** (doporučeno). Jemná linka uvnitř karty s tmavým oddělením od fotografie. Nejjednodušší a nejpredikovatelnější varianta.
- **2 — [Spodní akcent](2026-11-27-nocturne-focus-mockups/02-bottom-accent.png)**. Červený dolní pruh a tichý světlý obrys, méně dominantní než plný těžký čtverec.
- **3 — [Rohové značky](2026-11-27-nocturne-focus-mockups/03-corner-brackets.png)**. Čtyři krátké vnitřní segmenty, nejvzdušnější estetika bez plného rámečku.

Zobrazení vybraného stavu není potlačeno. Všechny tři varianty mají tvarový indikátor i barevný akcent a stabilní rozměr karty a textu; nevkládají animaci ani změny layoutu. Kontrast u dynamických obrázků se bude ověřovat až pro zvolenou variantu v reálných snímcích — toto není formální WCAG certifikace.

## Následná schválená implementace

Na základě těchto náhledů uživatel zvolil přírodní bílou bez černého oddělení. Navazující [ověřená implementace bílého vnitřního rámečku](2026-11-27-nocturne-inner-white-focus.md) používá přesnou geometrii karty a průhledný střed assetu. Mockupy výše zůstávají historií alternativ, nikoli seznamem neimplementované volby.

## Další tři neutrální varianty

Na uživatelskou žádost stejného jemného vnitřního obrysu, ale **bez červené**, jsou doplněny nové náhledy:

- **4 — [Přírodní bílá](2026-11-27-nocturne-focus-mockups/04-inner-ivory.png)** `#F6F6F7` — doporučená neutrální varianta, která navazuje na ostatní Nocturne texty.
- **5 — [Modrošedá](2026-11-27-nocturne-focus-mockups/05-inner-slate.png)** `#B8C2D4` — chladnější, potlačená alternativa.
- **6 — [Tlumený teál](2026-11-27-nocturne-focus-mockups/06-inner-teal.png)** `#9BC4BB` — decentní barevný akcent bez červené a vnějšího rámečku.

Každá má stejnou tmavou separaci od fotografie i stejný vnitřní 2px obrys jako doporučená první varianta. Všechny tři nové soubory byly náhledem zobrazeny a programově ověřeny: PNG, 1920×1080, tři odlišné hashe, správná barva vnitřní linky, žádná silně červená nová barva mimo kartu. Použité vzorky vycházejí z aktuální Nocturne plochy a požadavku na neutrální fokus, ne převzetí barev z nepodobných produktů v paletové databázi.

## Zpracování a evidence

Použit byl diskrétní kompoziční skript v povoleném Temp umístění, nikoli nová runtime závislost. Nejprve bylo ze snímku odstraněno staré vnější červené ohraničení; následná vektorová značka se vykresluje pouze dovnitř první karty. Po první vizuální kontrole byl odstraněn i zbytek původního přechodového rámečku a výsledky se znovu zkontrolovaly v ručním náhledu.

Automatická kontrola potvrdila:

- právě **tři různé** navazující PNG soubory;
- každý formát **PNG** a rozměr **1920×1080**;
- odlišný obsah i SHA-256 každé varianty;
- žádné silně červené pixely mimo obdélník první karty.

## Spojené malé odsazení

Na žádost uživatele se hero blok posunul o další **2 grid px = 3 obrazové px nahoru**. Celkové odsazení nad `Můj watchlist` je **15 obrazových px** proti původní poloze. Rovnice platí pro kicker, titulek, metadata, popis, všechna tlačítka, ikonu přehrání a dynamickou pozici Traileru; řady a focus rámec karet se nikam neposunuly.

- Statická runtime regrese: **33/33 OK**.
- Úplná sada: **757 testů, OK (3 skipped), 79,514 s, exit 0**.
- Nativní baseline benchmark: **26/26 PASS**, aktivní Nocturne, původní font obnoven až po zavření, žádná Python exception.
- `verify_release.py` a `git diff --check` prošly.
- `verify_release.py` inventory SHA-256: `61e666a6dcfd42dd1186ed691d41a36c30267fce5a133a269f977b2164ab203f`, runtime_files 49.

Výběr jedné z těchto focus variant zatím nebyl proveden a nevznikl commit, merge, push, tag, release ani instalátor.
