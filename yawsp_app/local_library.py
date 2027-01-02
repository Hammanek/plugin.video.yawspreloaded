"""Cached TMDB enrichment and immutable cards for the local SMB catalog."""

from contextlib import contextmanager
from dataclasses import dataclass
import hashlib
import math
import os
import posixpath
import threading
import time

from yawsp_app.local_media import normalize_media_title
from yawsp_app.local_scanner import LocalScanAborted, LocalSourceError
from yawsp_app.netflix_data import Card, Rail
from yawsp_app.runtime import PlaybackResult
from yawsp_app.search import czech_sort_key
from yawsp_app.tmdb import TMDBError


_IMAGE_URL = "https://image.tmdb.org/t/p/"
_CACHE_VERSION = 1


@dataclass(frozen=True)
class _LocalShow:
    show_id: str
    title: str
    year: int
    metadata: object
    files: tuple


class LocalLibraryService:
    def __init__(
        self, runtime, tmdb_client, cache, source_loader, language,
        source_scanner, genre_repository=None,
    ):
        self.runtime = runtime
        self.client = tmdb_client
        self.cache = cache
        self.source_loader = source_loader
        self.language = language
        self.source_scanner = source_scanner
        self.genres = genre_repository
        self._signature = None
        self._catalog = None
        self._document = None
        self._source_state = None
        self._playback_files = frozenset()
        self._operation_lock = threading.RLock()

    def _new_document(self):
        return {"version": _CACHE_VERSION, "sources": {}}

    @staticmethod
    def _check_cancel(cancel):
        if cancel is not None and cancel.is_set():
            raise LocalScanAborted("Local library scan was cancelled")

    def _load_state(self, source):
        document = self.cache.load()
        if document.get("version") != _CACHE_VERSION or not isinstance(document.get("sources"), dict):
            document = self._new_document()
        state = document["sources"].get(source.source_id)
        if not isinstance(state, dict):
            state = {}
            document["sources"][source.source_id] = state
        for key in ("files", "matches", "details"):
            if not isinstance(state.get(key), dict):
                state[key] = {}
        return document, state

    def _save(self):
        return self._document is not None and self.cache.save(self._document)

    @contextmanager
    def _storage_lock(self, cancel, deadline=None):
        from yawsp_app.tmdb_service_store import _new_lock, _process_lock

        cache_path = getattr(self.cache, "path", None)
        if not isinstance(cache_path, str) or not cache_path:
            raise LocalSourceError("Local library storage has no local lock path")
        lock_path = os.path.abspath(cache_path) + ".lock"
        try:
            os.makedirs(os.path.dirname(lock_path), exist_ok=True)
        except OSError as error:
            raise LocalSourceError("Local library storage is unavailable") from error
        process_lock = _process_lock(lock_path)
        if deadline is None:
            deadline = time.monotonic() + 30
        while not process_lock.acquire(blocking=False):
            self._check_cancel(cancel)
            if time.monotonic() >= deadline:
                raise LocalSourceError("Local library is busy")
            time.sleep(0.05)
        lock = None
        try:
            try:
                lock = _new_lock(lock_path)
                while not lock.acquire(blocking=False):
                    self._check_cancel(cancel)
                    if time.monotonic() >= deadline:
                        raise LocalSourceError("Local library is busy")
                    time.sleep(0.05)
            except LocalScanAborted:
                raise
            except LocalSourceError:
                raise
            except Exception as error:
                raise LocalSourceError("Local library lock is unavailable") from error
            yield
        finally:
            try:
                if lock is not None:
                    lock.release()
            finally:
                process_lock.release()

    def _genre_map(self, media):
        if self.genres is None:
            return {}
        value = self.genres.get_cached(media, self.language())
        return value if isinstance(value, dict) else {}

    @staticmethod
    def _year(value):
        if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
            return int(value[:4])
        return 0

    @staticmethod
    def _rating(value):
        try:
            result = float(value or 0)
        except (TypeError, ValueError, OverflowError):
            return 0.0
        return result if math.isfinite(result) else 0.0

    @staticmethod
    def _name(metadata, movie=True):
        if not metadata:
            return "", ""
        if movie:
            keys = ("title", "original_title")
        else:
            keys = ("name", "original_name")
        title = metadata.get(keys[0]) if isinstance(metadata.get(keys[0]), str) else ""
        original = metadata.get(keys[1]) if isinstance(metadata.get(keys[1]), str) else ""
        return title.strip() or original.strip(), original.strip() or title.strip()

    @staticmethod
    def _art(metadata, movie=True):
        if not metadata:
            return {}
        poster = metadata.get("poster_path")
        backdrop = metadata.get("backdrop_path")
        values = {
            "poster": _IMAGE_URL + "w500" + poster if isinstance(poster, str) and poster else "",
            "thumb": _IMAGE_URL + "w500" + poster if isinstance(poster, str) and poster else "",
            "fanart": _IMAGE_URL + "w780" + backdrop if isinstance(backdrop, str) and backdrop else "",
        }
        return {key: value for key, value in values.items() if value and not value.endswith(("w500", "w780"))}

    def _choose(self, parsed, results, movie):
        parsed_title = normalize_media_title(parsed.title)
        exact = []
        for value in results:
            if not isinstance(value, dict):
                continue
            title, original = self._name(value, movie=movie)
            if parsed_title and parsed_title in (normalize_media_title(title), normalize_media_title(original)):
                exact.append(value)
        if parsed.year:
            date_key = "release_date" if movie else "first_air_date"
            return next((value for value in exact if self._year(value.get(date_key)) == parsed.year), None)
        return exact[0] if exact else None

    def _resolve(self, parsed, media, state, errors):
        match_type = "movie" if media == "movie" else "tv"
        key = "|".join((self.language(), match_type, normalize_media_title(parsed.title), str(parsed.year)))
        matches = state["matches"]
        if key in matches:
            cached = matches[key]
            return None if cached.get("unmatched") else cached.get("metadata")
        if not self.runtime.get_setting("tmdb_api_key").strip():
            return None
        try:
            path = "/3/search/movie" if media == "movie" else "/3/search/tv"
            params = {"query": parsed.title, "include_adult": "false"}
            if parsed.year:
                params["year" if media == "movie" else "first_air_date_year"] = parsed.year
            response = self.client.get(path, params)
            results = response.get("results", []) if isinstance(response, dict) else []
            metadata = self._choose(parsed, results, media == "movie")
        except (TMDBError, TypeError, ValueError, OverflowError):
            errors.append("tmdb")
            return None
        if metadata is None:
            matches[key] = {"unmatched": True}
            return None
        matches[key] = {"metadata": metadata}
        return metadata

    @staticmethod
    def _record(file):
        parsed = file.parsed
        return {
            "media": parsed.media,
            "title": parsed.title,
            "year": parsed.year,
            "season": parsed.season,
            "episode": parsed.episode,
        }

    def _scan(self, source, cancel=None):
        self._check_cancel(cancel)
        result = (
            self.source_scanner(source, self.runtime.today().year)
            if cancel is None
            else self.source_scanner(source, self.runtime.today().year, cancel)
        )
        self._check_cancel(cancel)
        document, state = self._load_state(source)
        previous_files = dict(state["files"])
        current_paths = set()
        errors = []
        movies = []
        grouped = {}
        resolved_groups = {}

        for file in result.files:
            self._check_cancel(cancel)
            parsed = file.parsed
            if parsed.media not in ("movie", "episode"):
                continue
            current_paths.add(file.relative_path)
            state["files"][file.relative_path] = self._record(file)
            group_key = (
                "movie", file.relative_path
            ) if parsed.media == "movie" else (
                "tv", normalize_media_title(parsed.title), parsed.year
            )
            if group_key not in resolved_groups:
                resolved_groups[group_key] = self._resolve(parsed, parsed.media, state, errors)
            metadata = resolved_groups[group_key]
            if parsed.media == "movie":
                movies.append((file, metadata))
                continue
            if group_key not in grouped:
                grouped[group_key] = ([], parsed)
            grouped[group_key][0].append(file)

        if not result.incomplete:
            state["files"] = {
                path: state["files"][path]
                for path in current_paths
            }
        else:
            complete = set(result.complete_directories)
            for relative_path in previous_files:
                if relative_path not in current_paths and posixpath.dirname(relative_path) in complete:
                    state["files"].pop(relative_path, None)

        shows = {}
        for files, parsed in grouped.values():
            metadata = resolved_groups[(
                "tv", normalize_media_title(parsed.title), parsed.year
            )]
            raw_identity = (
                "tmdb:" + str(metadata["id"])
                if metadata and metadata.get("id") is not None
                else "fallback:" + normalize_media_title(parsed.title) + ":" + str(parsed.year)
            )
            show_id = hashlib.sha256((source.source_id + "|" + raw_identity).encode("utf-8")).hexdigest()
            title, unused_original = self._name(metadata, movie=False)
            year = self._year(metadata.get("first_air_date")) if metadata else parsed.year
            current = _LocalShow(
                show_id,
                title or parsed.title or self.runtime.localized(30501),
                year or parsed.year,
                metadata,
                tuple(files),
            )
            existing = shows.get(show_id)
            if existing is None:
                shows[show_id] = current
                continue
            merged = {
                file.relative_path.casefold(): file
                for file in existing.files + current.files
            }
            shows[show_id] = _LocalShow(
                show_id, existing.title, existing.year or current.year,
                existing.metadata or current.metadata,
                tuple(merged[key] for key in sorted(merged)),
            )
        self._check_cancel(cancel)
        if not self.cache.save(document):
            raise LocalSourceError("Local library state could not be saved")
        self._document = document
        self._source_state = state
        return _Catalog(movies, shows, result.incomplete, "tmdb" in errors)

    def _signature_for(self, source):
        return source.root, source.username, source.password, self.language()

    def open_library(self, cancel=None):
        deadline = time.monotonic() + 30
        try:
            while not self._operation_lock.acquire(blocking=False):
                self._check_cancel(cancel)
                if time.monotonic() >= deadline:
                    raise LocalSourceError("Local library is busy")
                time.sleep(0.05)
        except LocalScanAborted:
            raise
        except LocalSourceError:
            return (Rail("local_movies", self.runtime.localized(30495), status="error", error=self.runtime.localized(30499)),)
        try:
            return self._open_library(cancel, deadline)
        finally:
            self._operation_lock.release()

    def _open_library(self, cancel=None, deadline=None):
        self._check_cancel(cancel)
        source = self.source_loader()
        if source is None:
            return (Rail("local_movies", self.runtime.localized(30495), status="configuration", error=self.runtime.localized(30497)),)
        try:
            with self._storage_lock(cancel, deadline):
                # Reload only after acquiring ownership; other complete sources are retained.
                catalog = self._scan(source, cancel)
        except LocalScanAborted:
            raise
        except LocalSourceError:
            return (Rail("local_movies", self.runtime.localized(30495), status="error", error=self.runtime.localized(30499)),)
        # Once _scan commits, cancellation must not retain the old catalog over its persisted files.
        self._signature = self._signature_for(source)
        self._catalog = catalog
        self._playback_files = frozenset(self._source_state.get("files", ()))
        error = self.runtime.localized(30500) if catalog.incomplete else self.runtime.localized(30402) if catalog.tmdb_error else ""
        empty = not catalog.movies and not catalog.shows
        movie_genres = self._genre_map("movie") if catalog.movies else {}
        movies = Rail(
            "local_movies", self.runtime.localized(30495),
            tuple(sorted((self._movie_card(file, metadata, movie_genres) for file, metadata in catalog.movies), key=lambda card: czech_sort_key(card.title))),
            status="error" if empty and catalog.incomplete else "content" if catalog.movies else "empty",
            error=self.runtime.localized(30500) if empty and catalog.incomplete else self.runtime.localized(30498) if empty else error,
        )
        rails = [movies]
        if catalog.shows:
            show_genres = self._genre_map("tv")
            rails.append(Rail(
                "local_shows", self.runtime.localized(30496),
                tuple(sorted((self._show_card(show, show_genres) for show in catalog.shows.values()), key=lambda card: czech_sort_key(card.title))),
                status="content", error=error,
            ))
        return tuple(rails)

    def _ensure_catalog(self, cancel=None):
        self._check_cancel(cancel)
        source = self.source_loader()
        if source is None:
            raise LocalSourceError("Local source is not configured")
        if self._catalog is None or self._signature != self._signature_for(source):
            self.open_library(cancel)
        if self._catalog is None:
            raise LocalSourceError("Local catalog is unavailable")
        return source

    def _show(self, show_id):
        show = self._catalog.shows.get(show_id)
        if show is None:
            raise LocalSourceError("Local show is unavailable")
        return show

    def _detail(self, metadata, path, cancel=None):
        self._check_cancel(cancel)
        if not metadata or metadata.get("id") is None or not self.runtime.get_setting("tmdb_api_key").strip():
            return None
        key = self.language() + "|" + path
        details = self._source_state["details"]
        if key in details:
            return details[key].get("metadata")
        try:
            metadata_value = self.client.get(path)
        except (TMDBError, TypeError, ValueError, OverflowError):
            return None
        self._check_cancel(cancel)
        if not isinstance(metadata_value, dict):
            return None
        with self._storage_lock(cancel):
            source = self.source_loader()
            if source is None:
                raise LocalSourceError("Local source is not configured")
            document, state = self._load_state(source)
            current = state["details"].get(key)
            if current is not None:
                metadata_value = current.get("metadata")
            else:
                state["details"][key] = {"metadata": metadata_value}
                self._document = document
                if not self._save():
                    raise LocalSourceError("Local library details could not be saved")
            self._document = document
            self._source_state = state
        return metadata_value

    def open_seasons(self, show_id, cancel=None):
        with self._operation_lock:
            self._ensure_catalog(cancel)
            show = self._show(show_id)
            detail = self._detail(show.metadata, "/3/tv/{0}".format(show.metadata["id"]), cancel) if show.metadata else None
        season_values = {
            value.get("season_number"): value
            for value in (detail or {}).get("seasons", ())
            if isinstance(value, dict)
        }
        numbers = sorted({file.parsed.season for file in show.files})
        cards = []
        for number in numbers:
            values = season_values.get(number, {})
            art = self._art(values) or self._art(show.metadata, movie=False)
            cards.append(Card(
                media="season",
                media_id="season:" + show_id + ":" + str(number),
                title=self.runtime.localized(30410).format(number),
                original_title=show.title,
                year=0,
                genres=(),
                rating=0.0,
                plot=values.get("overview", "") if isinstance(values.get("overview", ""), str) else "",
                art=art,
                action=show_id,
                season=number,
                episode=sum(file.parsed.season == number for file in show.files),
            ))
        return Rail("local_seasons", show.title, tuple(cards), status="content" if cards else "empty")

    def trailer_identity(self, file_or_show_id):
        if not isinstance(file_or_show_id, str):
            return None
        with self._operation_lock:
            source = self._ensure_catalog()
            for file, metadata in self._catalog.movies:
                if source.file_id(file.relative_path) == file_or_show_id:
                    return ("movie", metadata["id"]) if metadata and metadata.get("id") is not None else None
            show = self._catalog.shows.get(file_or_show_id)
            metadata = show.metadata if show is not None else None
            return ("tv", metadata["id"]) if metadata and metadata.get("id") is not None else None

    def playback(self, file_id):
        with self._operation_lock:
            source = self.source_loader()
            failed = False
            relative_path = ""
            if source is not None:
                try:
                    relative_path = source.relative_path(file_id)
                except ValueError:
                    failed = True
            else:
                failed = True
            if not failed:
                document = self.cache.load()
                sources = document.get("sources", {}) if isinstance(document, dict) else {}
                state = sources.get(source.source_id, {}) if isinstance(sources, dict) else {}
                files = state.get("files", {}) if isinstance(state, dict) else {}
                failed = not isinstance(files, dict) or relative_path not in files
                if failed and self._signature and self._signature[0] == source.root:
                    failed = relative_path not in self._playback_files
            if failed:
                return PlaybackResult(False, self.runtime.list_item(label=self.runtime.localized(30502)))
            path = source.authenticated_root + "/" + relative_path
            return PlaybackResult(True, self.runtime.list_item(label=posixpath.basename(relative_path), path=path))

    def open_episodes(self, show_id, season, cancel=None):
        with self._operation_lock:
            self._ensure_catalog(cancel)
            show = self._show(show_id)
            files = sorted(
                (file for file in show.files if file.parsed.season == season),
                key=lambda file: (file.parsed.episode, file.relative_path.casefold()),
            )
            detail = self._detail(
                show.metadata,
                "/3/tv/{0}/season/{1}".format(show.metadata["id"], season),
                cancel,
            ) if show.metadata else None
        episodes = {
            value.get("episode_number"): value
            for value in (detail or {}).get("episodes", ())
            if isinstance(value, dict)
        }
        return Rail(
            "local_episodes",
            self.runtime.localized(30410).format(season),
            tuple(self._episode_card(file, show, episodes.get(file.parsed.episode, {})) for file in files),
            status="content" if files else "empty",
        )

    def _movie_card(self, file, metadata, genre_map):
        parsed = file.parsed
        title, original = self._name(metadata, movie=True)
        title = title or parsed.title or self.runtime.localized(30501)
        return Card(
            media="movie", media_id=self.source_loader().file_id(file.relative_path),
            title=title, original_title=original or title,
            year=self._year(metadata.get("release_date")) if metadata else parsed.year,
            genres=tuple(genre_map[item] for item in metadata.get("genre_ids", ()) if item in genre_map) if metadata else (),
            rating=self._rating(metadata.get("vote_average")) if metadata else 0.0,
            plot=metadata.get("overview", "") if metadata else self.runtime.localized(30501),
            art=self._art(metadata), action=self.source_loader().file_id(file.relative_path),
        )

    def _show_card(self, show, genre_map):
        metadata = show.metadata
        unused_title, original = self._name(metadata, movie=False)
        return Card(
            media="tvshow", media_id=show.show_id, title=show.title,
            original_title=original or show.title, year=show.year,
            genres=tuple(genre_map[item] for item in metadata.get("genre_ids", ()) if item in genre_map) if metadata else (),
            rating=self._rating(metadata.get("vote_average")) if metadata else 0.0,
            plot=metadata.get("overview", "") if metadata else self.runtime.localized(30501),
            art=self._art(metadata, movie=False), action=show.show_id,
        )

    def _episode_card(self, file, show, metadata):
        parsed = file.parsed
        title = metadata.get("name") if isinstance(metadata.get("name"), str) else ""
        title = title.strip() or self.runtime.localized(30467).format(parsed.season, parsed.episode)
        still = metadata.get("still_path")
        art = self._art(show.metadata, movie=False)
        if isinstance(still, str) and still.startswith("/") and len(still) > 1:
            art = dict(art)
            art["thumb"] = _IMAGE_URL + "w300" + still
        return Card(
            media="episode", media_id=self.source_loader().file_id(file.relative_path),
            title=title, original_title=title, year=self._year(metadata.get("air_date")),
            genres=(), rating=self._rating(metadata.get("vote_average")),
            plot=metadata.get("overview", "") if isinstance(metadata.get("overview", ""), str) else show.plot if hasattr(show, "plot") else self.runtime.localized(30501),
            art=art, action=self.source_loader().file_id(file.relative_path),
            season=parsed.season, episode=parsed.episode,
            duration=max(0, int(self._rating(metadata.get("runtime")) * 60)),
        )


@dataclass(frozen=True)
class _Catalog:
    movies: tuple
    shows: dict
    incomplete: bool
    tmdb_error: bool
