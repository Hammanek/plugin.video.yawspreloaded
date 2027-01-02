"""Typed TMDB service/cache adapters for detached Netflix rails.

The provider never performs parent TMDB HTTP or snapshot/cache mutations.
"""

from dataclasses import replace
import hashlib
import math
import os
import threading

import requests

try:
    from urllib.parse import urlencode, urljoin, urlsplit
except ImportError:  # pragma: no cover
    from urllib import urlencode
    from urlparse import urljoin, urlsplit

from yawsp_app import tmdb_service_protocol as protocol
from yawsp_app.discovery_ui import CATALOG_SOURCES, _normalize_service_record
from yawsp_app.runtime import PlaybackResult
from yawsp_app.nocturne_actions import ResolvedPlayback
from yawsp_app.free_playback import FreePlaybackCancelled, FreePlaybackUnsupported
from yawsp_app.local_scanner import LocalSourceError
from yawsp_app.netflix_data import (
    CATALOG_LABEL_IDS,
    WATCHLIST_LABEL_IDS,
    Card,
    Rail,
    webshare_card,
    card_from_discovery,
    card_from_watchlist,
    episode_card,
    episode_search,
    largest_search,
)
from yawsp_app.tmdb import (
    GenreRepository,
    TMDBError,
    WATCHLIST_PREFETCH_LIMIT,
)
from yawsp_app.tmdb_ui import map_episodes_response, map_seasons_response
from yawsp_app.search import czech_sort_key
from yawsp_app.watchlist_snapshot import SnapshotScope
from yawsp_app.webshare import WebshareError, _has_error_query
from yawsp_app.webshare_operations import BROWSING_SENTINEL, SearchResult


_IMAGE_URL = "https://image.tmdb.org/t/p/"
_WATCHLIST_PREVIEW_MEDIA_LIMIT = 23
_NOCTURNE_METADATA_PREFETCH_LIMIT = 24


def _optional_bitrate(value):
    try:
        bitrate = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    return bitrate if math.isfinite(bitrate) and bitrate > 0 else None


class _FreePlaybackLease:
    """Transfer one idempotent cleanup responsibility with a private result."""

    def __init__(self, buffer):
        self._buffer = buffer
        self._condition = threading.Condition()
        self._closed = False

    def close(self):
        with self._condition:
            if self._closed:
                return
            self._closed = True
        self._buffer.release()


class NetflixProviders:
    def __init__(
        self,
        runtime,
        background,
        genre_repository=None,
        repositories=None,
        snapshot_store=None,
        language=None,
        metadata_reader=None,
        webshare=None,
        search_history=None,
        *,
        free_buffer_cache=None,
        local_library=None,
    ):
        self.runtime = runtime
        self.background = background
        self.genres = genre_repository or GenreRepository()
        self.repositories = repositories or {}
        self.snapshot_store = snapshot_store or background.snapshot_store
        self.language = language or (lambda: "en-US")
        self.metadata_reader = metadata_reader or self._read_repositories
        self._discovery_cache = {}
        self.last_metadata = {"trailers": {}, "shows": {}, "missing_trailers": [], "missing_shows": []}
        self.webshare = webshare
        self.search_history = search_history
        self.free_buffer_cache = free_buffer_cache
        self.local_library = local_library

    def _url(self, _runtime=None, **params):
        return "{0}?{1}".format(self.runtime.base_url, urlencode(params))

    def _binding(self):
        session = self.runtime.get_setting("tmdb_access_token").strip()
        return "v1:" + hashlib.sha256(session.encode("utf-8")).hexdigest()

    def _category(self, category):
        if category not in ("movies", "shows"):
            raise ValueError("unknown watchlist category")
        return (
            "movie" if category == "movies" else "tv",
            "movies" if category == "movies" else "tv",
        )

    def _watchlist_title(self, category):
        return self.runtime.localized(WATCHLIST_LABEL_IDS[category])

    def _discovery_label(self, source):
        return self.runtime.localized(CATALOG_LABEL_IDS[source])

    def _fail_configuration(self, key, title):
        if not self.runtime.get_setting("tmdb_api_key").strip():
            return Rail(key, title, status="configuration", error=self.runtime.localized(30400))
        return None

    def load_discovery(self, source, retry_generation=0):
        return self._load_discovery(source, retry_generation, self.background.run_operation)

    def nocturne_discovery(self, source, retry_generation, service_read):
        """Reuse normalized discovery mapping with the window-owned reader."""
        return self._load_discovery(source, retry_generation, service_read)

    def _load_discovery(self, source, retry_generation, service_read):
        if source not in CATALOG_SOURCES:
            raise KeyError(source)
        title = self._discovery_label(source)
        configuration = self._fail_configuration(source, title)
        if configuration is not None:
            return configuration
        cached = self._discovery_cache.get(source)
        if cached is not None and cached.status in ("content", "empty"):
            return cached
        try:
            value = service_read(
                protocol.catalog_request(source, self.language(), retry_generation)
            )
            if set(value) != {"rows"} or not isinstance(value["rows"], list):
                raise TMDBError("TMDB discovery service result is malformed")
            records = []
            for item in value["rows"]:
                normalized = _normalize_service_record(self.runtime, self._url, item)
                card = card_from_discovery(normalized)
                if card is not None:
                    records.append(card)
            rail = Rail(source, title, tuple(records), status="content" if records else "empty")
        except (TMDBError, TypeError, ValueError, OverflowError):
            self._log("TMDB Netflix discovery failed")
            rail = Rail(source, title, status="error", error=self.runtime.localized(30402))
        self._discovery_cache[source] = rail
        return rail

    def _scope(self, category):
        media, watchlist_media = self._category(category)
        account = self.runtime.get_setting("tmdb_account_id").strip()
        if not account:
            return None
        return SnapshotScope(account, watchlist_media, self.language())

    def _configuration_watchlist(self, category, title):
        if not self.runtime.get_setting("tmdb_api_key").strip():
            return Rail("watchlist_" + category, title, status="configuration", error=self.runtime.localized(30400))
        if not self.runtime.get_setting("tmdb_access_token").strip():
            return Rail("watchlist_" + category, title, status="configuration", error=self.runtime.localized(30419))
        return None

    def _sort(self, category, values, preserve_order=False):
        media, _ = self._category(category)
        results = list(values)
        if media == "movie" and self.runtime.get_setting("tmdb_hide_unreleased") == "true":
            today = self.runtime.today().isoformat()
            results = [
                value for value in results
                if not value.get("release_date") or value["release_date"] <= today
            ]
        if preserve_order:
            return results
        try:
            mode = int(self.runtime.get_setting("tmdb_sort") or 0)
        except (TypeError, ValueError):
            mode = 0
        if mode == 0:
            results.sort(key=lambda value: czech_sort_key(value.get("title") or value.get("name") or ""))
        elif mode == 2:
            results.sort(key=lambda value: float(value.get("vote_average") or 0), reverse=True)
        elif mode == 3:
            results.sort(
                key=lambda value: value.get("release_date") or value.get("first_air_date") or "",
                reverse=True,
            )
        return results

    def _cards(self, category, values, preview_limit=None):
        media, _ = self._category(category)
        language = self.language()
        genre_map = self.genres.get_cached(media, language) if values else {}
        genre_refresh = bool(values) and genre_map is None
        genre_map = genre_map or {}
        cards = []
        valid_values = []
        for value in values:
            if preview_limit is not None and len(cards) >= preview_limit:
                break
            enriched = dict(value)
            enriched["genre_map"] = genre_map
            if media == "movie":
                action = largest_search(
                    self.runtime.base_url,
                    value.get("title") or value.get("original_title") or value.get("name") or "",
                )
                original = largest_search(
                    self.runtime.base_url,
                    value.get("original_title") or value.get("title") or "",
                )
            else:
                action = self._url(
                    action="tmdb_watchlist", show_id=value["id"], category="shows"
                )
                original = largest_search(
                    self.runtime.base_url,
                    value.get("original_name") or value.get("name") or "",
                )
            card = card_from_watchlist(
                enriched, media, action, original, self.runtime.localized(30408)
            )
            if card is not None:
                cards.append(card)
                valid_values.append(value)
        return tuple(cards), tuple(valid_values), genre_refresh

    def _read_repositories(self, media, media_ids):
        from yawsp_app.tmdb_ui import _cached_shows, _cached_trailers

        visible = list(media_ids)[:WATCHLIST_PREFETCH_LIMIT]
        trailers = self.repositories.get("trailers")
        shows = self.repositories.get("shows")
        cached_trailers, missing_trailers = (
            _cached_trailers(trailers, media, visible)
            if trailers is not None
            else ({}, list(visible))
        )
        if media == "tv" and shows is not None:
            cached_shows, missing_shows = _cached_shows(shows, media_ids)
            missing_shows = [item for item in missing_shows if item in set(visible)]
        elif media == "tv":
            cached_shows, missing_shows = {}, list(visible)
        else:
            cached_shows, missing_shows = {}, []
        return cached_trailers, missing_trailers, cached_shows, missing_shows

    def _metadata(self, category, values):
        media, _ = self._category(category)
        media_ids = [value["id"] for value in values][:_NOCTURNE_METADATA_PREFETCH_LIMIT]
        trailers, missing_trailers, shows, missing_shows = self.metadata_reader(media, media_ids)
        self.last_metadata = {
            "trailers": trailers,
            "shows": shows,
            "missing_trailers": list(missing_trailers)[:WATCHLIST_PREFETCH_LIMIT],
            "missing_shows": list(missing_shows)[:WATCHLIST_PREFETCH_LIMIT],
        }
        if self.last_metadata["missing_trailers"] or self.last_metadata["missing_shows"]:
            self.background.submit_metadata(
                media,
                self.last_metadata["missing_trailers"],
                self.last_metadata["missing_shows"],
                missing_known=True,
            )
        return self.last_metadata

    def _watchlist_rail(self, category, values, status="content", error="", warm=None, generation=0, refresh_due=False, genre_refresh=False, preview_limit=None, preserve_order=False):
        values = self._sort(category, values, preserve_order=preserve_order)
        cards, valid_values, needs_genres = self._cards(category, values, preview_limit=preview_limit)
        self._metadata(category, valid_values)
        if preview_limit is not None and cards:
            title = self.runtime.localized(30456)
            cards += (Card(
                media="show_all", media_id=category, title=title,
                original_title=title, year=0, genres=(), rating=0.0,
                plot="", art={}, action="",
            ),)
        if warm:
            scope = self._scope(category)
            self.background.submit_watchlist(
                scope,
                allow_missing_account=False,
                refresh_due=bool(refresh_due or needs_genres or genre_refresh),
                generation=generation,
            )
        return Rail("watchlist_" + category, self._watchlist_title(category), cards, status=status, error=error)

    def read_watchlist_preview(self, category):
        configuration = self._configuration_watchlist(category, self._watchlist_title(category))
        if configuration is not None:
            return configuration
        scope = self._scope(category)
        if scope is None or self.snapshot_store is None:
            return Rail("watchlist_" + category, self._watchlist_title(category), status="cold")
        refresh_state = self.snapshot_store.refresh_state(scope, self.runtime.clock())
        if refresh_state.snapshot is None:
            return Rail("watchlist_" + category, self._watchlist_title(category), status="cold")
        rail = self._watchlist_rail(
            category,
            refresh_state.snapshot.results,
            status="cache",
            preview_limit=_WATCHLIST_PREVIEW_MEDIA_LIMIT,
            warm=True,
            generation=refresh_state.generation,
            refresh_due=refresh_state.refresh_due,
            preserve_order=True,
        )
        return rail

    def _bounded_watchlist_states(self, categories, require_fresh=False):
        """Read concrete scopes once, or defer to the established sequential path."""
        read_states = getattr(self.snapshot_store, "refresh_states", None)
        if self.snapshot_store is None or not callable(read_states):
            return None
        session = self.runtime.get_setting("tmdb_access_token").strip()
        account = self.runtime.get_setting("tmdb_account_id").strip()
        language = self.language()
        if not account:
            # The first real category operation may establish the account for its
            # successor; probing a second scope here would change that contract.
            return None
        scopes = []
        for category in categories:
            scope = self._scope(category)
            if (
                scope is None
                or scope.account_id != account
                or scope.language != language
            ):
                return None
            scopes.append(scope)

        states = read_states(tuple(scopes), self.runtime.clock)
        if not isinstance(states, (tuple, list)) or len(states) != len(scopes):
            return None
        for scope, state in zip(scopes, states):
            snapshot = getattr(state, "snapshot", None)
            if (
                snapshot is None
                or snapshot.scope != scope
                or (require_fresh and state.refresh_due)
            ):
                return None
        if (
            self.runtime.get_setting("tmdb_access_token").strip() != session
            or self.runtime.get_setting("tmdb_account_id").strip() != account
            or self.language() != language
        ):
            return None
        return tuple(zip(categories, states))

    def _bounded_watchlist_rails(self, categories, preview=False):
        states = self._bounded_watchlist_states(categories, require_fresh=not preview)
        if states is None:
            return None

        def rails():
            for category, refresh_state in states:
                yield self._watchlist_rail(
                    category,
                    refresh_state.snapshot.results,
                    status="cache",
                    preview_limit=_WATCHLIST_PREVIEW_MEDIA_LIMIT if preview else None,
                    warm=True,
                    generation=refresh_state.generation,
                    refresh_due=refresh_state.refresh_due,
                    preserve_order=preview,
                )

        # The detached states die with this one-render iterator. Nothing is
        # retained on the provider for a later invocation or mutation operation.
        return rails()

    def read_watchlist_previews(self):
        """Return a lazy movie/show pair when both can share one root read."""
        categories = ("movies", "shows")
        for category in categories:
            if self._configuration_watchlist(category, self._watchlist_title(category)) is not None:
                return None
        return self._bounded_watchlist_rails(categories, preview=True)

    def open_watchlists(self, manual_refresh=False):
        """Use one root only for two fresh cache hits; never for a refresh."""
        if manual_refresh:
            return None
        categories = ("movies", "shows")
        for category in categories:
            if self._configuration_watchlist(category, self._watchlist_title(category)) is not None:
                return None
        return self._bounded_watchlist_rails(categories)

    def open_watchlist(self, category, manual_refresh=False):
        return self._open_watchlist(category, manual_refresh, self.background.run_watchlist)

    def nocturne_open_watchlist(self, category, manual_refresh, service_read):
        """Preserve cold/manual freshness with an already bounded pure reader."""
        return self._open_watchlist(category, manual_refresh, service_read)

    def _open_watchlist(self, category, manual_refresh, service_read):
        configuration = self._configuration_watchlist(category, self._watchlist_title(category))
        if configuration is not None:
            return configuration
        scope = self._scope(category)
        account_missing = scope is None
        operation_session = self.runtime.get_setting("tmdb_access_token").strip()
        operation_language = self.language()
        captured_account = self.runtime.get_setting("tmdb_account_id").strip()

        def require_identity(account=captured_account):
            if self.runtime.get_setting("tmdb_access_token").strip() != operation_session:
                raise TMDBError("TMDB identity changed during watchlist operation")
            if self.language() != operation_language:
                raise TMDBError("TMDB language changed during watchlist operation")
            if self.runtime.get_setting("tmdb_account_id").strip() != account:
                raise TMDBError("TMDB account changed during watchlist operation")

        refresh_state = (
            self.snapshot_store.refresh_state(scope, self.runtime.clock())
            if scope is not None
            else None
        )
        snapshot = refresh_state.snapshot if refresh_state is not None else None
        if snapshot is not None and not manual_refresh:
            require_identity()
            return self._watchlist_rail(
                category,
                snapshot.results,
                status="cache",
                warm=True,
                generation=refresh_state.generation,
                refresh_due=refresh_state.refresh_due,
            )

        if self.snapshot_store is None:
            raise TMDBError("TMDB watchlist snapshot reader is unavailable")
        if account_missing and captured_account:
            raise TMDBError("TMDB account is not configured")
        request_scope = scope or {
            "account_id": "",
            "media": self._category(category)[1],
            "language": operation_language,
            "schema": 1,
        }
        try:
            value = service_read(
                protocol.watchlist_request(
                    request_scope,
                    refresh_state.generation if refresh_state else 0,
                    manual_refresh,
                    account_missing,
                    self._binding(),
                )
            )
            scope = SnapshotScope(**value["scope"])
            require_identity(scope.account_id)
            snapshot = self.snapshot_store.load(scope)
            if snapshot is None or snapshot.revision != value["revision"]:
                raise TMDBError("TMDB watchlist service revision did not commit")
        except TMDBError:
            if not manual_refresh or snapshot is None:
                raise
            require_identity()
            return self._watchlist_rail(
                category, snapshot.results, status="cache", error=self.runtime.localized(30402)
            )
        return self._watchlist_rail(
            category,
            snapshot.results,
            status="content",
            warm=bool(refresh_state and refresh_state.snapshot) and not manual_refresh,
            generation=refresh_state.generation if refresh_state else 0,
            refresh_due=refresh_state.refresh_due if refresh_state else False,
        )

    def _require_personal_configuration(self):
        if not self.runtime.get_setting("tmdb_api_key").strip():
            raise TMDBError("TMDB API key is not configured")
        if not self.runtime.get_setting("tmdb_access_token").strip():
            raise TMDBError("TMDB personal session is not configured")

    def mark_watched(self, media_id, category):
        self._require_personal_configuration()
        scope = self._scope(category)
        if scope is None:
            raise TMDBError("TMDB watched identity is not configured")
        value = self.background.run_operation(
            protocol.watched_request(scope, media_id, self._binding())
        )
        committed = self.snapshot_store.load(SnapshotScope(**value["scope"]))
        if committed is None or committed.revision < value["revision"]:
            raise TMDBError("TMDB watched revision did not commit")
        return self.open_watchlist(category)

    def open_seasons(self, show_id, category="shows"):
        return self._open_seasons(show_id, category, self.background.run_operation)

    def nocturne_open_seasons(self, show_id, service_read):
        return self._open_seasons(show_id, "shows", service_read)

    def _open_seasons(self, show_id, category, service_read):
        self._require_personal_configuration()
        self._category(category)
        value = service_read(
            protocol.seasons_request(show_id, self.language(), self._binding())
        )
        show = map_seasons_response(
            {
                "name": value.get("title"),
                "original_name": value.get("original_title"),
                "seasons": value.get("seasons"),
            }
        )
        title = show["title"] or self.runtime.localized(30408)
        original = show["original_title"] or title
        cards = []
        for season in sorted(show["seasons"], key=lambda item: item.get("season_number", 0)):
            number = season["season_number"]
            poster = season.get("poster_path")
            cards.append(
                Card(
                    media="season",
                    media_id=int(show_id),
                    title=self.runtime.localized(30410).format(number),
                    original_title=original,
                    year=0,
                    genres=(),
                    rating=0.0,
                    plot="",
                    art={"poster": _IMAGE_URL + "w500" + poster} if poster else {},
                    action=self._url(
                        action="tmdb_watchlist",
                        show_id=show_id,
                        season=number,
                        series_title=original,
                        category="shows",
                    ),
                    season=number,
                    episode=season.get("episode_count", 0),
                )
            )
        return tuple(cards)

    def open_episodes(self, show_id, season, series_title):
        return self._open_episodes(show_id, season, series_title, self.background.run_operation)

    def nocturne_open_episodes(self, show_id, season, series_title, service_read):
        return self._open_episodes(show_id, season, series_title, service_read)

    def _open_episodes(self, show_id, season, series_title, service_read):
        self._require_personal_configuration()
        value = service_read(
            protocol.episodes_request(show_id, season, self.language(), self._binding())
        )
        data = map_episodes_response(value)
        cards = []
        for episode in data["episodes"]:
            number = episode["episode_number"]
            action = episode_search(
                self.runtime.base_url, series_title, season, number
            )
            card = episode_card(
                episode,
                show_id,
                season,
                series_title,
                action,
                self.runtime.localized(30408),
            )
            if card is not None:
                cards.append(card)
        return tuple(cards)

    def _webshare_token(self):
        if self.webshare is None:
            raise WebshareError("Webshare operations are not configured")
        token = self.webshare.client.revalidate()
        if not token:
            self.runtime.notify(self.runtime.localized(30101))
            return None
        return token

    def webshare_playback(self, ident, name):
        token = self._webshare_token()
        if not token:
            return PlaybackResult(False, self.runtime.list_item(label=name))
        link = self.webshare.client.get_link(ident, token)
        if not link:
            return PlaybackResult(False, self.runtime.list_item(label=name))
        headers = dict(getattr(self.runtime.session, "headers", {}))
        headers.update({"Cookie": "wst={0}".format(token)})
        path = "{0}|{1}".format(link, urlencode(headers))
        item = self.runtime.list_item(label=name, path=path)
        item.setProperty("mimetype", "application/octet-stream")
        return PlaybackResult(True, item)

    def _free_playback_response(self, link, token):
        """Create a producer-owned HTTP response and its cleanup association."""
        session = requests.Session()
        inherited = dict(getattr(self.runtime.session, "headers", {}))
        session.headers.update({
            key: value for key, value in inherited.items()
            if key.lower() not in ("range", "cookie", "wst")
        })

        def https_origin(url):
            try:
                parsed = urlsplit(url)
                port = parsed.port
            except (TypeError, ValueError):
                return None
            if parsed.scheme.lower() != "https" or not parsed.hostname:
                return None
            return parsed.scheme.lower(), parsed.hostname, 443 if port is None else port

        response = None
        try:
            origin = https_origin(link)
            if origin is None:
                raise WebshareError("Webshare free playback rejected an unsafe URL")
            current_url = link
            for redirect_count in range(requests.models.DEFAULT_REDIRECT_LIMIT + 1):
                response = session.get(
                    current_url,
                    headers={"wst": token},
                    stream=True,
                    timeout=(10, 60),
                    allow_redirects=False,
                )
                location = response.headers.get("Location")
                if response.status_code not in (301, 302, 303, 307, 308) or not location:
                    # FreePlaybackBuffer closes this exact producer session with the response.
                    response.session = session
                    return response
                if redirect_count >= requests.models.DEFAULT_REDIRECT_LIMIT:
                    response.close()
                    response = None
                    raise WebshareError("Webshare free playback exceeded its redirect limit")
                next_url = urljoin(current_url, location)
                if https_origin(next_url) != origin:
                    response.close()
                    response = None
                    raise WebshareError("Webshare free playback rejected an unsafe redirect")
                response.close()
                response = None
                current_url = next_url
        except Exception:
            try:
                if response is not None:
                    response.close()
            finally:
                session.close()
            raise

    def _new_free_playback(self, media_type, link, token, cancel, bitrate_bps=None, progress=None):
        buffer = self.free_buffer_cache.create(
            media_type,
            lambda: self._free_playback_response(link, token),
            bitrate_bps=bitrate_bps,
        )
        try:
            buffer.start()
            return buffer.wait_ready(cancel=cancel, progress=progress), _FreePlaybackLease(buffer)
        except Exception:
            buffer.release()
            raise

    def resolve_webshare_action(self, operation, ident, name=None, *, cancel=None, progress=None):
        """Worker-only typed result; all user notifications belong to the GUI."""
        if self.webshare is None:
            raise WebshareError("Webshare operations are not configured")
        token = self.webshare.client.revalidate()
        if not token:
            return "missing_token", None
        if operation == "play":
            if self.free_buffer_cache is not None and self.webshare.client.is_vip is False:
                try:
                    info = self.webshare.client.get_info(ident, token)
                    trusted_name = info.findtext("name")
                    media_type = os.path.splitext(trusted_name)[1].lstrip(".").lower()
                    link = self.webshare.client.get_link(ident, token, "file_download")
                    if not link or _has_error_query(link):
                        raise WebshareError("Webshare file link returned no playable media")
                    path, lease = self._new_free_playback(
                        media_type, link, token, cancel,
                        bitrate_bps=_optional_bitrate(info.findtext("bitrate")), progress=progress,
                    )
                except FreePlaybackUnsupported:
                    return "unsupported_free_playback", None
                except FreePlaybackCancelled:
                    return "cancelled", None
                except Exception:
                    return "link_failure", None
                return "success", ResolvedPlayback(trusted_name, path, lease)
            link = self.webshare.client.get_link(ident, token)
            if not link or _has_error_query(link):
                return "link_failure", None
            headers = dict(getattr(self.runtime.session, "headers", {}))
            headers.update({"Cookie": "wst={0}".format(token)})
            path = "{0}|{1}".format(link, urlencode(headers))
            return "success", ResolvedPlayback(name, path)
        method = {
            "queue": self.webshare.queue_file,
            "dequeue": self.webshare.dequeue_file,
            "remove_history": self.webshare.remove_history,
        }[operation](token, ident)
        return ("success" if method else "rejected"), None

    def search_menu(self):
        cards = [Card("new_query", 0, self.runtime.localized(30205), "", 0, (), 0.0, "", {}, "")]
        if self.search_history is not None:
            for index, query in enumerate(self.search_history.load()):
                if isinstance(query, str) and query:
                    cards.append(Card("query", index + 1, query, query, 0, (), 0.0, "", {}, ""))
        for media, string_id in (("browse_recent", 30208), ("browse_largest", 30209)):
            cards.append(Card(media, 0, self.runtime.localized(string_id), "", 0, (), 0.0, "", {}, ""))
        return Rail("search", self.runtime.localized(30201), cards)

    def remember_query(self, query):
        if self.search_history is not None:
            return self.search_history.remember(query)
        return True

    def remove_query(self, query):
        if self.search_history is not None:
            return self.search_history.remove(query)
        return True

    def _file_card(self, entry):
        action = self._url(action="play", ident=entry.ident, name=entry.name)
        card = webshare_card(dict(entry.data), action)
        if card is None:
            return None
        return replace(card, original_action=self._url(action="info", ident=entry.ident))

    def webshare_search(self, what, offset=0, category=None, sort=None):
        token = self._webshare_token()
        if token is None:
            raise WebshareError("Webshare authentication is required")
        value = self.webshare.search(token, what, category, sort, 500, offset)
        return SearchResult(
            tuple(card for card in (self._file_card(entry) for entry in value.files) if card is not None),
            value.raw_count, value.previous, value.following,
        )

    def webshare_collection(self, kind):
        token = self._webshare_token()
        if token is None:
            raise WebshareError("Webshare authentication is required")
        method = self.webshare.queue if kind == "queue" else self.webshare.history
        entries = method(token)
        if entries is None:
            raise WebshareError("Webshare request was rejected")
        if kind == "queue":
            title = self.runtime.localized(30202)
        else:
            title = self.runtime.localized(30203)
        return Rail(
            kind, title,
            tuple(card for card in (self._file_card(entry) for entry in entries) if card is not None),
            status="content",
        )

    def webshare_mutation(self, operation, ident):
        token = self._webshare_token()
        if token is None:
            return False
        method = {
            "queue": self.webshare.queue_file,
            "dequeue": self.webshare.dequeue_file,
            "remove_history": self.webshare.remove_history,
        }[operation](token, ident)
        if method:
            if operation == "remove_history":
                self.runtime.notify(self.runtime.localized(30104))
            elif operation == "dequeue":
                self.runtime.notify(self.runtime.localized(30479))
            elif operation == "queue":
                self.runtime.notify(self.runtime.localized(30478))
        else:
            self.runtime.notify(self.runtime.localized(30107))
        return method

    def trailer_action(self, card):
        media = "movie" if card.media == "movie" else "tv"
        return self._url(action="tmdb_trailer", media=media, id=card.media_id)

    def _local_service(self):
        if self.local_library is None:
            raise LocalSourceError("Local library is not configured")
        return self.local_library

    def open_local_library(self, cancel=None):
        service = self._local_service()
        return service.open_library(cancel) if cancel is not None else service.open_library()

    def open_local_seasons(self, show_id, cancel=None):
        service = self._local_service()
        return service.open_seasons(show_id, cancel) if cancel is not None else service.open_seasons(show_id)

    def open_local_episodes(self, show_id, season, cancel=None):
        service = self._local_service()
        return service.open_episodes(show_id, season, cancel) if cancel is not None else service.open_episodes(show_id, season)

    def local_trailer_action(self, card):
        identity = self._local_service().trailer_identity(card.media_id)
        if identity is None:
            return None
        media, media_id = identity
        return self._url(action="tmdb_trailer", media=media, id=media_id)

    def local_playback(self, file_id):
        return self._local_service().playback(file_id)

    def _log(self, message):
        logger = getattr(self.runtime, "logger", None)
        if logger is not None:
            logger.exception(message)
