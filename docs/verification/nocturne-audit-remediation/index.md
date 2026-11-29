# Nocturne — PNG důkazy nápravy auditu

Tato složka obsahuje **58 nativních PNG v rozlišení 1920×1080**. Snímky vznikly v izolovaném Kodi **21.2 / Windows / Estuary** nad syntetickým loopback fixture, bez reálného účtu nebo hlavního profilu. Zdrojem obrazu je opravdový klient okna zachycený Win32 `PrintWindow` (`PW_CLIENTONLY|PW_RENDERFULLCONTENT`).

Provedení a meze jsou popsány ve [výsledné zprávě](../2026-11-28-nocturne-audit-remediation.md). Původních 44 auditovaných PNG je zachováno v [separátním historickém indexu](../nocturne-subpages-png/index.md).

## 01 — Hlavní navigace a detaily

[Manifest 63/63](01-main/result.json)

- [Home](01-main/home.png)
- [Filmy](01-main/movies.png)
- [Nejlépe hodnocené filmy — lazy](01-main/top-rated-movies-lazy.png)
- [Seriály](01-main/shows.png)
- [Detail seriálu](01-main/tv-detail.png)
- [Sezóny](01-main/seasons.png)
- [Epizody](01-main/episodes.png)
- [Seriály po Back](01-main/shows-after-back.png)
- [Můj seznam — filmy](01-main/watchlist-movies.png)
- [Můj seznam — seriály](01-main/watchlist-shows.png)
- [Detail filmu v seznamu](01-main/watchlist-movie-detail.png)
- [Po označení zhlédnutého](01-main/after-watched.png)

## 02 — Webshare, Fronta, Historie a Settings

[Manifest 88/88](02-webshare/result.json)

- [Hledání a utility](02-webshare/search-utilities.png)
- [Výsledky Webshare](02-webshare/webshare-files.png)
- [Druhá stránka](02-webshare/webshare-files-page-2.png)
- [Obnovená první stránka po Back](02-webshare/webshare-files-page-1-again.png)
- [Detail souboru](02-webshare/file-detail.png)
- [Nativní informace o souboru](02-webshare/file-info-dialog.png)
- [Detail souboru po Info](02-webshare/file-detail-after-info.png)
- [Po zařazení do fronty — bílý fokus a kompletní toast](02-webshare/file-queue-updated.png)
- [Žádné výsledky a primární Nové hledání](02-webshare/webshare-visible-empty.png)
- [Naplněná Fronta](02-webshare/queue-populated.png)
- [Detail položky Fronty](02-webshare/queue-detail.png)
- [Další soubor Fronty po prvním odebrání](02-webshare/queue-next-detail-0.png)
- [Odebrání poslední položky Fronty](02-webshare/queue-after-remove.png)
- [Prázdná Fronta a bílý textový fokus](02-webshare/queue-empty.png)
- [Prázdná Fronta — Nové hledání](02-webshare/queue-empty-new-search.png)
- [Naplněná Historie](02-webshare/history-populated.png)
- [Detail Historie](02-webshare/history-detail.png)
- [Prázdná Historie](02-webshare/history-empty.png)
- [Prázdná Historie — Nové hledání](02-webshare/history-empty-new-search.png)
- [Nativní nastavení](02-webshare/settings-native-dialog.png)

## 03 — Loading, error, retry a prázdné stavy

[Manifest 82/82](03-states/result.json)

- [Chyba Fronty](03-states/queue-error.png)
- [Fronta při dalším selhání retry](03-states/queue-retry-error.png)
- [Fronta po úspěšném retry](03-states/queue-after-retry.png)
- [Detail souboru po retry — ověřené Odebrat z fronty](03-states/queue-retry-detail.png)
- [Odebrání položky z Fronty](03-states/queue-after-remove.png)
- [Prázdná Fronta bez pseudo-karty](03-states/queue-empty.png)
- [Nové hledání z prázdné Fronty](03-states/queue-empty-new-search.png)
- [Chyba Historie](03-states/history-error.png)
- [Historie při dalším selhání retry](03-states/history-retry-error.png)
- [Prázdná Historie bez pseudo-karty](03-states/history-empty.png)
- [Nové hledání z prázdné Historie](03-states/history-empty-new-search.png)
- [Nejlépe hodnocené — načítání](03-states/top-rated-loading.png)
- [Nejlépe hodnocené — chyba a fokus Retry](03-states/top-rated-error.png)
- [Nejlépe hodnocené po úspěšném retry](03-states/top-rated-after-retry.png)
- [Chyba Webshare](03-states/webshare-error.png)
- [Webshare při dalším selhání retry](03-states/webshare-retry-error.png)
- [Webshare po úspěšném retry](03-states/webshare-after-retry.png)

## 04 — Home fokus

[Manifest 29/29](04-home/result.json)

- [Home — obě naplněné řady](04-home/nocturne-six-visible.png)
- [Druhá karta](04-home/nocturne-second-card-focus.png)
- [Druhá řada](04-home/nocturne-second-rail-focus.png)
- [Interstellar](04-home/nocturne-interstellar.png)

## 05 — TMDB chyba a retry

[Manifest 43/43](05-tmdb/result.json)

- [Původní detail seriálu](05-tmdb/tmdb-tv-detail.png)
- [Chyba načtení sezón](05-tmdb/tmdb-season-error.png)
- [Sezóny po úspěšném retry](05-tmdb/tmdb-season-retry-success.png)
- [Chyba epizod se zachovanou sezónou](05-tmdb/tmdb-episodes-error.png)
- [Epizody po úspěšném retry](05-tmdb/tmdb-episodes-retry-success.png)
