# Revize životního cyklu Netflix-like režimu — krátký návrh

**Datum:** 2026-11-26

**Stav:** uživatel schválil 2026-11-26; throwaway Gate 0 prošel, produkční implementace se řídí aktualizovaným plánem

**Nadřazený návrh:** `2026-11-26-netflix-alternative-ui-design.md`

## Záměr

Zachovat schválený Netflix-like režim, ale nahradit prokazatelně nefunkční pravidlo „po Back se root nesmí znovu invoked“ pravidlem „žádná root invocation po opuštění GUI nesmí vytvořit další GUI“. Všechny ostatní cíle, obrazovky, datové hranice, nastavení a akceptační testy nadřazeného návrhu zůstávají v platnosti.

Uživatel po výslovném oznámení původního Gate 0 FAIL souhlasil s revizí architektury a stop podmínky. Konkrétní stavový model níže byl nejprve ověřen pouze jako throwaway spike; jeho zapsání do produkce vyžaduje schválení této revize a aktualizovaný plán.

## Zvážené přístupy

1. **Nezměněný post-completion `RunScript`:** reálný Kodi po Back znovu invoked root a otevřel další GUI; zamítnuto.
2. **`Action(Back)` po zavření nebo statický cacheovaný root:** v obou izolovaných bězích vznikly po Back dva rooty i dvě vlastní okna; zamítnuto.
3. **Procesně omezený stavový automat a potlačení reentry GUI:** zvoleno po skutečném Gate 0 PASS. Připouští nevyhnutelnou opakovanou root invocation Kodi, ale kontroluje, zda smí vzniknout nová window session.

## Rozhodnutý model

V `xbmcgui.Window(10000)` je pouze procesní lifecycle property bez účtu, obsahu, tokenů, session, URL nebo uživatelských dat:

```text
žádný stav → pending → running → exited → spotřebováno / žádný stav
```

- **Žádný stav:** root zapíše `pending`, jednou dokončí directory a v `post_complete` použije již ověřený `RunScript` s absolutní lokální cestou a explicitní `Addon("plugin.video.yawspreloaded")`.
- **Pending:** další root nesmí spustit druhý script. Má bezpečné časově omezené zotavení, aby nikdy nespustivší script natrvalo nezablokoval režim; přesná krátká TTL se pokryje testy. Přechod na `running` oznámí script před vytvořením `WindowXML` a `finally` vždy zapíše `exited`, včetně chyby konstruktoru.
- **Running:** další root nevytvoří druhé Python okno. Po dokončení potlačené directory obnoví `ActivateWindow(13000)` na stále existující nativní `WindowXML` instanci. Nepoužije se ke konstrukci nového window objektu ani ke spuštění scriptu.
- **Exited:** první následná root reentry stav spotřebuje, zobrazí neakční lokalizovaný native state „Netflix-like režim byl ukončen“ a nepustí `post_complete` launcher. Další Back může odejít obvyklým Kodi způsobem; nový explicitní vstup po spotřebování stavu otevře nový režim.
- **Handoff:** stále existuje nejvýše jeden. Po handoffu i obou Back cestách se `exited` spotřebuje bez automatického nového GUI.
- Property se nesdílí s native service, neukládá se do profilu a zaniká restartem Kodi. Neobnovuje metadata ani neřeší TMDB work.

## Cíle a anti-goals

Cílem je jedna aktivní Netflix window session, žádná smyčka po Back, obnovení fokusu po externí duplicitní aktivaci a korektní uvolnění procesu. Root invocation samotná není důkazem chyby; důkazem je pouze její GUI účinek.

Není cílem obejít dokumentované Kodi chování tajným singleton servicem, zavádět nový thread, potlačovat chyby přehrávání nebo povolit souběh dvou script oken. InfoWall produkčně ne nahrazuje tento cíl.

## Prokázaný throwaway Gate 0

Příkaz:

```powershell
python C:\Users\jkrat\AppData\Local\Temp\opencode\kodi-netflix-gate0\run_state_gate.py state-03
```

Výstup:

```text
verdict: PASS
failed: []
window_count: 3
modal_entry_count: 3
modal_exit_count: 3
request_count: 0
return_code: 0
forced_cleanup: false
```

Matice zahrnovala živou duplicitní root během `running` a obnovení původního okna 13000 bez nového objektu, dva nezávislé Back cykly a jeden canonical handoff. Všechny kontroly v `runs\state-03\summary.json` jsou PASS. Podrobnosti včetně původních neúspěchů jsou v `docs/verification/2026-11-26-netflix-lifecycle-revision-gate0.md`.

## Zbývající povinné podmínky před/při produkci

1. Aktualizovat plán Task 0/1 tak, aby testoval stavový přístroj, pending TTL a restore bez nové instance, ne aby tvrdil nepřítomnost root invocation.
2. TDD pro všechny stavy, chybějící/neočekávané hodnoty property, duplicate close, chybu konstruktoru a vypršení pending. Plugin completion zůstane jeden na invocation.
3. Izolovaná akceptace na přesné produkční implementaci: pending startup race, running duplicate, Back, handoff, playback return a shutdown. Pokud tato konkrétní kontrola rozbije původní PASS nebo vznikne nová smyčka, produkce se neschválí za hotovou.
4. Žádný další GUI lifecycle redesign bez nového uživatelského rozhodnutí. Datové/UI úkoly 1–8 se řídí původním návrhem a přesnými kontrolami, nikoli pouze unit doubles.
5. Žádná změna původního cíle 100% ověření, main profilu, release, tag, merge nebo push bez samostatného povolení.
