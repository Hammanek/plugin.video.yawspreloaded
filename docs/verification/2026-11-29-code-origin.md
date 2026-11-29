# Měření původu kódu — 2026-11-29

Tento záznam doplňuje uživatelské README. Jde o reprodukovatelnou řádkovou metriku, ne o právní posouzení autorství, provenience každého řádku ani tvrzení o podílu stejných souborů.

## Upstream

- Autor a původní zdroj: `cache`, oznámení `https://www.xbmc-kodi.cz/prispevek-yet-another-webshare-plugin`.
- Odkazovaný původní repozitář: `https://github.com/cache-sk/plugin.video.yawsp`. Při měření již vracel GitHub `Repository not found`.
- Veřejné zrcadlo historie použité pro měření: `https://github.com/Tigi-avio/plugin.video.yawsp`.
- Změřený commit: `f1892bb4c646c548f6a4cb686a4ed4bb86acbb0f` (`0.2.0 - nexus compatibility`, 2022-12-06).
- První commit dochované historie: `c8c63a9fea5fe28b0a81308d432efe4d17015ec5` ze dne 2020-05-12.

## Řádková shoda vůči původnímu YAWsP

Porovnání zahrnuje produkční `*.py` a `*.xml` rekurzivně v kořenech obou stromů, bez `.git`, `tests` a `docs`. Nezahrnuje README, LICENSE, testy, dokumentaci, obrázky ani fonty.

Pro každý soubor se rozdělí text UTF-8 na řádky, odstraní se okolní whitespace a vynechají se prázdné řádky a řádky začínající `#`, `<!--` nebo `#:`. V textu se předem nahradí `plugin.video.yawspreloaded` za `plugin.video.yawsp`. Následně se použije multiset přesných shod: každý aktuální řádek se započte nejvýše tolikrát, kolikrát dosud nevyužitá identická hodnota zbyla v původním zdroji. Umístění ani pořadí řádků nehraje roli.

Změřené hodnoty:

| Hodnota | Výsledek |
| --- | ---: |
| Původní Python/XML soubory | 5 |
| Aktuální Python/XML soubory | 41 |
| Původní neprázdné nekomentářové řádky | 803 |
| Aktuální neprázdné nekomentářové řádky | 12 964 |
| Multiset shodných aktuálních řádků | 249 |
| `249 / 12964 × 100` | **1,92 %** |

Metrika zachovává identické řádky přesunuté mezi soubory. Nepozná přepsanou shodnou logiku, ale ani nerozlišuje závěr původní funkce od běžné obecné syntaxe, například opakovaného `return` nebo `else:`. Proto se v prezentaci jedná o **orientační shodu řádků**, nikoli o autoritativní podíl původního autorství. Komentáře a prázdné řádky se v tomto režimu jako kód nezapočítávají. Nejde o univerzální standard počítání zdrojových řádků.

## Druhé, jiné srovnání: předchozí Hammanek/main

Toto porovnání se netýká původního `cache-sk` autora ani výpočtu 1,92 %. Použitý společný základ je:

`ddc19eeb32e2ff297c3c9377a7feee86076822d4`

Nad staged stromem této publikace a tímto základem byl před commitem použit:

```text
git diff --cached --numstat <base> -- *.py *.xml :(exclude)tests
```

Z výstupu byly sečteny přidané a odebrané řádky produkčního Pythonu/XML, včetně metadata XML. Složky `tests` a `docs`, obrázky, README a LICENSE byly vyloučeny.

S jmenovatelem se však pracuje ve **stejném filtrovaném režimu jako u prvního srovnání**: strip okolního whitespace, vynechání prázdných řádků a řádků začínajících `#`, `<!--` nebo `#:`. Skutečných fyzických Python/XML řádků je 15 019, ale těmito fyzickými řádky se zde **nepočítá**.

Jmenovatel je **12 964 aktuálních neprázdných nekomentářových řádků**. Od něj se odečte **4 887 všech přidaných řádků hlášených `git diff --numstat`**, tedy číslo, které samo zahrnuje i případné přidané prázdné řádky a komentáře. Jde proto o **kombinovaný orientační odhad**, ne o přesné mapování zachovaných fyzických řádků nebo autorství.

| Hodnota | Výsledek |
| --- | ---: |
| Aktuální neprázdné nekomentářové Python/XML řádky | 12 964 |
| Přidané podle `git diff --numstat` | 4 887 |
| Odebrané podle `git diff --numstat` | 188 |
| `12964 - 4887` odhadově zbývajících filtrovaných řádků | 8 077 |
| `8077 / 12964 × 100` | **62,30 %** |

Proto README odděluje podíl řádkové shody s původním YAWsP od tohoto orientačního podílu zachování oproti dřívějšímu veřejnému `Hammanek/main`. Skutečný počet fyzických řádků 15 019 je uveden pouze pro odlišení metrik a není použit ve výpočtu 62,30 %.

## Screenshot README

`docs/screenshots/nocturne-home.png` je beze změny bytů zkopírovaný z nativního finálního Nocturne běhu `repeat-audit/selected-frame-watchlist/acceptance-20261129-010/01-selected-frame-home.png`. Běh použil reálný katalog a provider data z izolovaného Kodi 21.2, nikoli profile fixtures nebo syntetické karty. Aktivních 54 runtime souborů tohoto běhu bylo bytově ověřeno proti zdrojům použitým pro tuto publikaci. Nativní report prokazuje zachovaný rámeček druhé skutečné karty při fokusu CTA, oba lokalizované nadpisy a otevření úplných kolekcí se 67 filmy a 32 seriály přes obě tlačítka „zobrazit vše“.

PNG je 1920 × 1080, jeho SHA-256 je:

`60a5276156749f88ff5c46ace9fe093badb6024cf00f41a3593aa0476ba54a55`

Snímek neobsahuje přihlašovací údaje, tokeny ani streamovací URL. Není označen jako nově pořízený snímek z hlavního Store profilu: tam bylo nasazení pouze bytově ověřeno, zatímco automatizovaný launcher skončil v hostitelské fázi písma před dokončeným UI snímkem a dočasný helper byl odstraněn.
