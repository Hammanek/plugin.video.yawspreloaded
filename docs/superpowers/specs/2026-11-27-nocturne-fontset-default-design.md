# Nocturne — schválený design fontsetu a výchozího režimu

**Stav:** uživatelsky schválená vizuální varianta a postup A — fontset jen během Nocturne. Uživatel současně změnil výchozí režim z Classic na Nocturne.

**Veřejná značka:** **YAWsP Reloaded** s původní ikonou `resources/icon.png`; experimentální rebrand TWS byl uživatelem zrušen. Interní addon ID `plugin.video.yawspreloaded` se neodvíjí od značky a zůstává zachované pro existující routy a záložky.

## Cíl

Nocturne jako výchozí prezentace použije schválený izolovaný náhled **Segoe UI Semibold 52 s přirozeným aspect=1** — bez umělého zužení (`0.765`) a bez velikosti 70. Zachová stávající data, landscape karty, fractional pitch i všechny funkce/routery doplňku.

## Schválené principy

- **Nocturne je nový default (`ui_mode=1`).** Classic není odstraněn; zůstává dostupný přes explicitní volbu a stávající kompatibilní routy/bookmarky. Nové přihlášení používá Nocturne.
- Při otevření Nocturne se použije `lookandfeel.font=Nocturne` s aliasy a velikostmi z ověřeného náhledu.
- Při ukončení modalního okna, zpětném přechodu, plugin akci nebo výjimce se obnoví původní hodnota fontu uživatele — ne slepě `Default`.
- `resources/skins/default/720p/NetflixFontsetHome.xml` používá schválené Nocturne aliasy a podobu titulku, zatímco `NetflixHome.xml` zůstává funkčním Noto fallbackem. Ostatní layouty se nemění kreativně redesignovat.
- V Estuary se do `Font.xml` doplní samostatný, verzovaný/idempotentní blok. Cizí bloky a ostatní uživatelské úpravy se nepřepisují. Zápis musí být atomický a obnovitelný.
- Na Windows se použijí instalované systémové TTF: `C:/Windows/Fonts/{segoeui,segoeuib,seguisb}.ttf`. Nebalí se do add-onu a nedistribuují se jeho bajty. Pokud systémové fonty chybí nebo platforma není `nt`, aliasy se neaktivují; zůstává stávající font, bez poškození funkce.
- Souběžné spuštění je omezeno existujícím lifecycle zámkem. Main profil se pro ověření nepoužije, pouze izolovaná Kodi 21.2 instance s loopback daty.

## Alternativy

- **Trvalý Nocturne font vstup** odmítnut: změnil by vzhled i Classic mimo vlastní režim.
- **Add-on font aliasy bez úpravy skinu** odmítnuty: Kodi 21.2 `Font.xml` načítá aliasy aktivního skinu; `kodi.resource.font` pouze poskytuje soubory. Není to cesta pro vlastní názvy bez globálního kontextu.
- **Umělá komprese titulku** odmítnuta uživatelem: nový tvar fontu nesmí být vyšší a užší.

## Akceptace

1. Nový profil vychozený do Nocturne, nikoli Classic.
2. Titulek má přirozené proporc e jako schválený náhled, bez užšího natažení; cílové rozměry odpovídají náhledu, nejen bbox shodě.
3. Po přechodu/výjimce/výstupu je nastavení fontu obnoveno na předchozí hodnotu, původní XML ostatních fontsetů zůstává zachováno.
4. Druhá aktivace nevytvoří duplikovanou definici fontsetů.
5. Nepodporovaná platforma nebo chybějící TTF nepřepíše `Font.xml` ani aktivní font a nebrání spuštění Nocturne.
6. Kompletní offline sada, současný český/slovenský/anglický locale test a `verify_release.py` projdou. Aktuální změny nejsou merge ani release.

## Rozsah dodání

Implementace, regresní/unit testy, izolované nativní ověření aktivace a obnovení fontu, screenshot schváleného tvaru, aktualizace verifikační dokumentace a změna README pro nový default. Bez merge, push, tagu a vydání.
