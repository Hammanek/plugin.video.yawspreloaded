"""Typed TMDB service/cache adapters for detached Netflix rails.

The provider never performs parent TMDB HTTP or snapshot/cache mutations.
"""

import hashlib

try:
    from urllib.parse import urlencode
except ImportError:  # pragma: no cover
    from urllib import urlencode

from yawsp_app import tmdb_service_protocol as protocol
from yawsp_app.discovery_ui import CATALOG_SOURCES, _normalize_service_record
from yawsp_app.netflix_data import (
    Card,
    Rail,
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


_IMAGE_URL = "https://image.tmdb.org/t/p/"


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
        string_id = 30421
        if category != "movies":
            string_id = 30422
        return self.runtime.localized(string_id)

    def _discovery_label(self, source):
        prefix_id = 30442
        media_label_id = 30421
        if not source.startswith("popular"):
            prefix_id = 30443
        if not source.endswith("movies"):
            media_label_id = 30422
        prefix = self.runtime.localized(prefix_id)
        media_label = self.runtime.localized(media_label_id)
        return "{0} {1}".format(prefix, media_label)

    def _fail_configuration(self, key, title):
        if not self.runtime.get_setting("tmdb_api_key").strip():
            return Rail(key, title, status="configuration", error=self.runtime.localized(30400))
        return None

    def load_discovery(self, source):
        if source not in CATALOG_SOURCES:
            raise KeyError(source)
        title = self._discovery_label(source)
        configuration = self._fail_configuration(source, title)
        if configuration is not None:
            return configuration
        cached = self._discovery_cache.get(source)
        if cached is not None and cached.status != "error":
            return cached
        try:
            value = self.background.run_operation(
                protocol.catalog_request(source, self.language())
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

    def _sort(self, category, values):
        media, _ = self._category(category)
        results = list(values)
        if media == "movie" and self.runtime.get_setting("tmdb_hide_unreleased") == "true":
            today = self.runtime.today().isoformat()
            results = [
                value for value in results
                if not value.get("release_date") or value["release_date"] <= today
            ]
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

    def _cards(self, category, values):
        media, _ = self._category(category)
        language = self.language()
        genre_map = self.genres.get_cached(media, language) if values else {}
        genre_refresh = bool(values) and genre_map is None
        genre_map = genre_map or {}
        cards = []
        for value in values:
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
        return tuple(cards), genre_refresh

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
        media_ids = [value["id"] for value in values]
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

    def _watchlist_rail(self, category, values, status="content", error="", warm=None, generation=0, refresh_due=False, genre_refresh=False, preview_limit=None):
        values = self._sort(category, values)
        if preview_limit is not None:
            values = values[:preview_limit]
        cards, needs_genres = self._cards(category, values)
        self._metadata(category, values)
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
            preview_limit=20,
            warm=True,
            generation=refresh_state.generation,
            refresh_due=refresh_state.refresh_due,
        )
        return rail

    def open_watchlist(self, category, manual_refresh=False):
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
            value = self.background.run_watchlist(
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
        if committed is None or committed.revision != value["revision"]:
            raise TMDBError("TMDB watched revision did not commit")
        return self.open_watchlist(category)

    def open_seasons(self, show_id, category="shows"):
        self._require_personal_configuration()
        self._category(category)
        value = self.background.run_operation(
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
        self._require_personal_configuration()
        value = self.background.run_operation(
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

    def _log(self, message):
        logger = getattr(self.runtime, "logger", None)
        if logger is not None:
            logger.exception(message)
