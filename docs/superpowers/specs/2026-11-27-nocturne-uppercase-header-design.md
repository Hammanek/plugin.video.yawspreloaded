# Nocturne — uppercase header

Datum: 2026-11-27. Uživatel schválil tuto malou úpravu odpovědí „Ok“.

## Záměr

V hlavičce Nocturne se má zobrazovat **YAWSP** místo `YAWsP`. Aktivní Nocturne fontset zůstává během otevřeného okna aktivní; `Arial` je pouze ověření obnovení předchozího uživatelského nastavení po zavření okna a nemění se.

## Rozsah

- Změnit statický label hlavičky v `resources/skins/default/720p/NetflixFontsetHome.xml` i v `resources/skins/default/720p/NetflixHome.xml`, aby aktivní i fallback prezentace byly konzistentní.
- Zachovat font, geometrii hlavičky, navigaci, ID doplňku `plugin.video.yawspreloaded`, oficiální název `YAWsP Reloaded` a původní ikonu.
- Přidat regresní test obou layoutů a ověřit výsledný nativní snímek v izolovaném Kodi 21.2 s loopback daty.

## Posouzené přístupy

1. **Změna dvou statických nativních labelů — schváleno.** Je nejjednodušší, deterministická a funguje bez dalšího runtime kódu v aktivním i Noto fallback layoutu.
2. Runtime `upper()` při vykreslení — zbytečná dynamická logika a riziko odchylek mezi layouty.
3. Změna globálního názvu doplňku — nad rámec požadavku; porušila by zachování původní veřejké identity.

## Akceptace

Oba Nocturne XML layouty obsahují přesný viditelný label `YAWSP`, ostatní prvky hlavičky a původní metadata/ikona zůstávají zachované, relevantní i úplná regresní sada prochází a nový izolovaný snímek potvrzuje výsledek. Bez commitu, merge, push, tagu, release nebo instalátoru.
