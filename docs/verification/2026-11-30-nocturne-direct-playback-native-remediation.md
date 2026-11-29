# Nocturne direct playback: native remediation evidence

**Datum:** 2026-11-30  
**Prostředí:** reálný Microsoft Store profil Kodi 21.2, existující uživatelská nastavení a Webshare účet  
**Rozsah:** file detail → Play → Stop → původní file list

## Root causes

1. Vnořené `PlayMedia(plugin://plugin.video.yawspreloaded/…action=play…)` spustilo druhý plugin request během on-demand Nocturne skriptu. Kodi 21.2 opakovaně ukončilo proces s `Logic error due to two concurrent busydialogs` (`0xc0000409`). Nahrazení stejného plugin URL za `Player.play(plugin://…)` nebylo spolehlivou opravou.
2. Playback callbacky byly definované na `xbmc.Monitor`, ačkoli `onPlayBackStarted/Stopped/Ended/Error` patří podle Kodi API na `xbmc.Player`. Ani přechod na správný typ nestačil, pokud přehrání spouštěl jiný obecný Player objekt.
3. Reálný adaptér čekal v `threading.Condition.wait()`. Kodi ale pending Python callbacky doručuje z `Monitor.waitForAbort()` přes `MakePendingCalls()`; start i stop zůstaly nedoručené až do timeoutu.
4. Nativní `onClick(file)` může předcházet `onAction(SELECT)`. `setFocusId(1005)` během tohoto callbacku ještě nezměnil čtený fokus a Kodi následně vrátil grid focus, takže druhý Enter znovu aktivoval kartu místo CTA.

## Production boundary

- Nocturne vyřeší vybraný soubor jednou přes existující Webshare `file_link`.
- Úspěšný `PlaybackResult` drží `ListItem` s původním mimetype a stream hlavičkami pouze v paměti; nevzniká nový soubor, Window Property ani log s tokenem.
- `netflix_home` použije jediný konkrétní `xbmc.Player` pro `play(path, item)` i playback callbacky; pro tento stream se nespouští druhý plugin request ani `PlayMedia`.
- Nativní callback waiting používá `Monitor.waitForAbort(0.1)` mimo condition lock. Nekontroluje opakovaně stav přehrávače ani síť, nevytváří Timer, service nebo worker. Injektované deterministické fakes zachovávají condition fallback.
- File detail po `setFocusId(1005)` zařadí runtime builtin `SetFocus(1005)`; CTA fokus při offsetu nula zbytečně znovu nerenderuje grid.

## Ověření

### Automatické

- Samostatné RED regrese nejprve selhaly na nesprávném nativním callback typu, chybějícím resolved handoffu, odděleném Player objektu, blokovaném callback pumpu a nestabilním CTA fokusu.
- Finální celá sada: **1159 testů OK, 3 očekávané platformní skipy** (`python -B -m unittest discover -s tests`).

### Reálné Kodi

- Dohledané nativní fokus události po deferred handoffu: `1005 → 5600 → 1005`; poté CTA Enter skutečně spustil stream.
- Přehrání reálného Webshare videa proběhlo bez pádu procesu a bez opakovaného vstupu během startu.
- Log obsáhl `onPlayBackStarted` i následný `onPlayBackStopped` po jediném Stop.
- Po Stop se obnovil původní seznam souborů s rámem na původní `980.20MB` položce, nikoli obecný seznam doplňků. Kontrolní snímek se uchovává mimo repozitář jako `57-native-pump-stop-restored.png`.

## Dosud neprokázáno

- Natural end celého videa a obnova po něm.
- Finální čistá instalace bez diagnostických markerů a kompletní zbývající checklist: přímý file-row Enter → CTA Enter, Back a odebrání uloženého dotazu, Filmy/Seriály discovery, extrémně dlouhý filename scroll, kombinace kolečka/PageUp/PageDown/šipek a reálný Retry.

Tento dokument neprohlašuje celkovou nativní akceptaci za dokončenou. Push, tag a GitHub release nebyly provedeny.
