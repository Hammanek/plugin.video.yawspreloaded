# Nocturne — dodatečná mezera nad Můj watchlist

Datum: 2026-11-27. Uživatel výslovně požádal o další zvětšení mezery nad `Můj watchlist` v jednoduché implementační formě.

## Záměr a rozsah

Současný textový výsledek ponechat beze změny: jeden nativní label v Nocturne fontu, žádný tracking, `YAWSP`, přirozenou šířku textu. Zvětšit pouze mezeru mezi spodní částí hero obsahu a prvním nadpisem řady.

## Volba

Navrhuji dalších **4 grid px = 6 obrazových px nahoru** pro všechny prvky hero bloku, které se už posouvaly. Současný posun 6 px se tak stane **12 px proti původní poloze**. Tato malá iterace navazuje na právě vizuálně schválený stav a nedělá velký skok bez nového důkazu.

Alternativa posunout samotné řady/nadpisy dolů by změnila schválenou geometrii karet a fokusu, proto se nepoužije. Větší zdvojnásobení na 24 px by mohlo vytvořit novou nevyváženost, proto není součástí této žádosti.

## Ověření

- Kicker, titulek, metadata, popis, všechna akční tlačítka a ikona přehrání se posunou o další 4 grid px v aktivním i fallback XML.
- Dynamická Y pozice Traileru se posune se stejnou hodnotou; nadpisy, karty a focus frame řad se nemění.
- Nejprve regresní test musí selhat proti starým souřadnicím, potom projít. Následně úplná sada a nový izolovaný PrintWindow 1920×1080.
- Nový snímek musí ukázat větší mezeru bez změny přirozeného textu, Nocturne fontu, navigace a obsahu.

Bez commitu, merge, push, tagu, release nebo instalátoru.
