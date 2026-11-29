# Dynamická výška Nocturne hero bloku

## Záměr
Odstranit překrývání delšího popisu tlačítky v `NetflixHome.xml` i `NetflixFontsetHome.xml`. Popis má použít skutečné zalomení a metriku fontu v Kodi, nikoli odhad z počtu znaků.

## Schválený přístup
Uživatel zvolil plně dynamický hero blok. Textbox popisu se roztáhne podle obsahu; tlačítka, ikona primární akce i řady pod ním se posunou o stejný přírůstek výšky.

## Návrh
- Výchozí prostor pro dva řádky a souřadnice krátkého popisu zůstanou beze změny.
- Nativní textbox bude mít minimální výšku dvou řádků a automatickou výšku pro delší text. Nebude se zkracovat ani omezovat počet řádků.
- Po nativním layoutu se přečte skutečná výška textboxu. Kladný rozdíl od výchozí výšky posune CTA a obsah pod nimi; návrat ke kratšímu popisu vrátí původní souřadnice.
- Posun se použije jednotně pro všechna CTA včetně ikony `1013`, nadpisy, tlačítka „zobrazit vše“, karty a rámeček fokusu obou viditelných řad. Šířky a relativní rozestupy se nemění.
- Zpožděné nativní přepočtení bude bezpečně zařazeno na GUI větev stávající notifikační cestou. Pozdní událost po aktualizaci obsahu nebo zavření okna nesmí aplikovat zastaralou geometrii.

## Alternativy
- Pevně vyhrazené tři řádky s oříznutím/posouváním delšího textu: jednodušší, ale nezobrazí celý popis; uživatel ji nezvolil.
- Odhad zalomení z počtu znaků: nemusí odpovídat proportionalitě fontu, mezerám a jazykům; nepoužije se.

## Ověření
Regresní testy pokryjí výchozí geometrii, krátký a víceřádkový popis, přechod zpět ke krátkému textu, všechny posouvané prvky a ignorování zastaralé notifikace. Poté proběhne kompletní testovací sada. Skutečné vykreslení v Kodi na PC je potřeba ověřit vizuálně; samotné mock testy netvrdí nativní vizuální potvrzení.

## Finální oprava po nativní diagnostice — schválená omezená varianta
Původní implementace ukázala v reálném Kodi `plot_height=438`, tedy celý zbývající viewport (`720−282`), a první reflow `393` posunul řadu mimo obrazovku. Python wrapper navíc drží počáteční hodnotu `getHeight()`, takže neposkytuje spolehlivou dynamickou geometrii po pozdějším textu. Uživatel proto následně schválil omezenou variantu:

- nativní textbox má minimum dva a maximum tři řádky (`45/68` Default, `41/62` Nocturne) a `autoscroll` pro delší popis;
- CTA, ikona, nadpisy, odkazy, karty i fokusový rámeček mají po dalším uživatelském posunu nahoru o 17 layout pixelů statickou rezervaci `+6` v Default a `+4` v Nocturne. Plot, metadata a titulek se posunou o stejných 17 pixelů. Druhá řada končí na `y=702` v Default a `y=700` v Nocturne, takže pod ní zbývá 18/20 layout pixelů;
- Timer, `59998`, runtime měření `getHeight()` i generační a fokusové kompenzace této cesty jsou odstraněny; operační `59999` zůstává beze změny;
- nativní diagnostika a indexové logy potvrdily shodu `getSelectedPosition()` s controllerem. Rámeček používá `Container(<id>).Column`, tedy skutečný viditelný slot v horizontálně posunutém listu, nikoli absolutní index položky;
- nativní vizuální ověření geometrie se nepromítá do tvrzení o funglování na konkrétním PC bez dalšího uživatelského podkladu.
