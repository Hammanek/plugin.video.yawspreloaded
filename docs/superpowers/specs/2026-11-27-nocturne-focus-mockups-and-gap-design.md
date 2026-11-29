# Nocturne — focus návrhy a malé další odsazení

Datum: 2026-11-27.

## Záměr a rozsah

Uživatel chce posunout hero blok ještě maličko výš a vidět tři PNG návrhy lepšího ohraničení aktuálně vybrané karty. Současný červený obrys přesahuje kartu a působí nevhodně.

## Posun

Použije se další **2 grid px = 3 obrazové px nahoru** pro všechny prvky, které se posouvaly v předchozím kroku. Celkové odsazení je tedy 15 px nad původním stavem. Karty, jejich rozměry a focus/ne grafika se nemění v produkci pouze na základě mockupů.

## Tři varianty focus indikátoru

Všechny jsou ve skutečném 1920×1080 obrazu Nocturne, zachovávají stejné rozložení a nepřesahují hranici karty. Fokus zůstává zřejmý i bez vnějšího rámečku.

1. **Vnitřní tenký obrys** — doporučeno jako nejjednodušší: jemná červená linka uvnitř samotné karty bez vnějšího offsetu.
2. **Spodní akcent** — červený spodní pruh uvnitř karty, doplněný tichým neutrálním obrysem pro rozeznatelnost i na různých obrázcích.
3. **Rohové značky** — čtyři krátké červené segmenty ve vnitrech rohů, bez plného obdélníkového rámečku.

## Přístupy a omezení

- Mockupy se vytvoří jako kompozice skutečného nativního screenshotu a jemných vektorových tvarů; nebudou generovány vymyšlené texty, změněné fonty ani umělá data.
- Tři odpovídající PNG jsou návrhy k výběru, **ne** tiché nasazení jedné varianty do produkce.
- Zachovat přirozené native texty, Nocturne scope, původní identitu a původní navigaci.
- Značková červená může zůstat, ale každý fokus musí být jasně viditelný a nesmí působit jako chybné oříznutí karty.
- Po vykreslení se musí ručně prohlédnout skutečná PNG a ověřit, že existují právě tři výstupy se správným formátem a rozlišením.

Bez commitu, merge, push, tagu, release nebo instalátoru.
