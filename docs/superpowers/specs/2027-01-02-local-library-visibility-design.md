# Podmíněná viditelnost Lokální knihovny

## Schválený cíl

V Nocturne 2.5.8 se položka **Lokální knihovna** zobrazí pouze tehdy, když je v `local_path` uložena cesta obsahující jiný než prázdný znak. Prázdná nebo whitespace-only hodnota položku skryje. Nové vyplnění nebo vymazání cesty se projeví po zavření nastavení bez restartu Kodi.

## Zvolené řešení

- Přečíst `local_path` ze stejného `addon.getSetting`, který používá existující `_open_settings`, překontrolovat po jeho ukončení.
- Upravit pouze `_update_navigation`: přidat stav viditelnosti 2009 do existujícího navigačního podpisu, nastavit `setVisible` a zachovat ostatní položky i jejich layout.
- Dynamické cíle v `nocturne_remote_router` ponechat; čtou `isVisible()` a skrytou položku přeskočí.
- Pokud po zavření nastavení není cesta a aktuální obrazovka patří do `_LOCAL_SCREENS`, přejít přes existující `_show_home()` a zrušit staré lokální ready. Jinak pouze překreslit navigaci a zachovat stávající obnovování readů.
- V testovacím Addon nastavit běžnou lokální cestu, aby stávající testy funkčnosti knihovny zůstaly relevantní; nové testy přepíší hodnotu pro blank/scénáře nastavení.

## Hranice a rizika

- Nenastavovat novou volbu; nevalidovat SMB propojení, neupravovat XML, ovládání klasického režimu, cache ani credentials.
- Neplatná, ale neprázdná cesta položku neskrývá; případnou chybu dál řeší stávající obrazovka knihovny.
- Po vyjímce v otevírání nastavení se musí osvěžit viditelnost v `finally`; žádný soukromý údaj se nezapisuje do logů ani testovacích fixtures.
- Zachovat `screen`, focus a ostatní utility při nezměněných/neblank `local_path`.

## Ověření a vydání

RED→GREEN testy blank/whitespace, uložení cesty, vymazání v aktuální knihovně včetně focusu a vynechání skryté položky v arrow routing. Ověřit také zavření nastavení mimo lokální obrazovky. Nezávislé review, full unittest a live Kodi 21.2 ověří skutečný tok. Teprve po zeleném review se vydá 2.5.8 přes stávající release a Pages workflow; veřejné 2.5.7 a starší assety zůstanou neměnné.
