"""Pure detached media/file values used by Netflix rails and screens."""

from dataclasses import dataclass, field
import math
from types import MappingProxyType

try:
    from urllib.parse import urlencode
except ImportError:  # pragma: no cover - Kodi's older interpreters
    from urllib import urlencode

from yawsp_app.webshare_ui import _sizelize


_IMAGE_URL = "https://image.tmdb.org/t/p/"

CATALOG_LABEL_IDS = MappingProxyType({
    "popular_movies": 30464,
    "popular_shows": 30481,
    "top_rated_movies": 30480,
    "top_rated_shows": 30482,
})
WATCHLIST_LABEL_IDS = MappingProxyType({"movies": 30485, "shows": 30486})


@dataclass(frozen=True)
class Card:
    media: str
    media_id: object
    title: str
    original_title: str
    year: int
    genres: tuple
    rating: float
    plot: str
    art: object
    action: str
    original_action: str = ""
    season: int = 0
    episode: int = 0
    duration: int = 0
    size_label: str = ""

    def __post_init__(self):
        object.__setattr__(self, "genres", tuple(self.genres))
        object.__setattr__(self, "art", MappingProxyType(dict(self.art)))


@dataclass(frozen=True)
class Rail:
    key: str
    title: str
    cards: tuple = field(default_factory=tuple)
    status: str = "content"
    error: str = ""

    def __post_init__(self):
        object.__setattr__(self, "cards", tuple(self.cards))


def _text(value):
    return value.strip() if isinstance(value, str) else ""


def _year(value):
    if type(value) is int and not isinstance(value, bool):
        return value if 0 <= value <= 9999 else 0
    value = _text(value)
    return int(value[:4]) if len(value) >= 4 and value[:4].isdigit() else 0


def _rating(value):
    if isinstance(value, bool):
        return 0.0
    try:
        result = float(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0.0
    return result if math.isfinite(result) else 0.0


def _positive_id(value):
    if isinstance(value, bool):
        return None
    if type(value) is int:
        return value if value > 0 else None
    if isinstance(value, str) and value.isdigit() and int(value) > 0:
        return int(value)
    return None


def _genres(value, genre_map):
    if not isinstance(value, (list, tuple)):
        return ()
    if not isinstance(genre_map, dict):
        return ()
    return tuple(
        genre_map[item]
        for item in value
        if item in genre_map and isinstance(genre_map[item], str) and genre_map[item]
    )


def _clean_art(values):
    if not isinstance(values, dict):
        return {}
    return {
        key: value.strip()
        for key, value in values.items()
        if key in ("poster", "thumb", "fanart") and isinstance(value, str) and value.strip()
    }


def _path_art(size, path):
    return _IMAGE_URL + size + path if isinstance(path, str) and path.startswith("/") and len(path) > 1 else ""


def _watchlist_art(value):
    values = {
        "poster": _path_art("w500", value.get("poster_path")),
        "thumb": _path_art("w500", value.get("poster_path")),
        "fanart": _path_art("w780", value.get("backdrop_path")),
    }
    return {key: item for key, item in values.items() if item}


def largest_search(base_url, title):
    return "{0}?{1}".format(
        base_url, urlencode({"action": "search", "what": title, "sort": "largest"})
    )


def episode_search(base_url, series_title, season, episode):
    return "{0}?{1}".format(
        base_url,
        urlencode(
            {
                "action": "search",
                "what": "{0} S{1:02d}E{2:02d}".format(series_title, season, episode),
            }
        ),
    )


def card_from_discovery(record):
    if record is None:
        return None
    media_id = _positive_id(record.media_id)
    if media_id is None:
        return None
    return Card(
        media="tvshow" if record.media == "tv" else record.media,
        media_id=media_id,
        title=_text(record.title) or _text(record.original_title),
        original_title=_text(record.original_title) or _text(record.title),
        year=_year(record.year),
        genres=tuple(record.genres),
        rating=_rating(record.rating),
        plot=_text(record.plot),
        art=_clean_art(dict(record.art)),
        action=record.search_url,
        original_action=record.original_search_url,
    )


def card_from_watchlist(
    value, media, action, original_action="", unknown_title="Unknown title"
):
    if not isinstance(value, dict):
        return None
    media_id = _positive_id(value.get("id"))
    if media_id is None:
        return None
    is_movie = media == "movie"
    title = _text(value.get("title") if is_movie else value.get("name"))
    original = _text(
        value.get("original_title") if is_movie else value.get("original_name")
    )
    title = title or original or unknown_title
    original = original or title
    return Card(
        media="movie" if is_movie else "tvshow",
        media_id=media_id,
        title=title,
        original_title=original,
        year=_year(value.get("release_date") if is_movie else value.get("first_air_date")),
        genres=_genres(value.get("genre_ids"), value.get("genre_map")),
        rating=_rating(value.get("vote_average")),
        plot=_text(value.get("overview")),
        art=_watchlist_art(value),
        action=action,
        original_action=original_action,
    )


def episode_card(value, show_id, season, series_title, action, unknown_title="Unknown title"):
    if not isinstance(value, dict):
        return None
    media_id = _positive_id(show_id)
    episode_number = _positive_id(value.get("episode_number"))
    if type(season) is int and not isinstance(season, bool) and season >= 0:
        season_number = season
    elif isinstance(season, str) and season.isdigit():
        season_number = int(season)
    else:
        season_number = None
    if media_id is None or episode_number is None or season_number is None:
        return None
    title = _text(value.get("name")) or unknown_title
    return Card(
        media="episode",
        media_id=media_id,
        title=title,
        original_title=title,
        year=_year(value.get("air_date")),
        genres=(),
        rating=_rating(value.get("vote_average")),
        plot=_text(value.get("overview")),
        art=_clean_art({"thumb": _path_art("w300", value.get("still_path"))}),
        action=action,
        season=season_number,
        episode=episode_number,
        duration=max(0, int(_rating(value.get("runtime")) * 60)),
    )


def webshare_card(value, action):
    if not isinstance(value, dict):
        return None
    ident = _text(value.get("ident"))
    name = _text(value.get("name"))
    if not ident or not name:
        return None
    size_label = _sizelize(value.get("size") or value.get("sizelized") or "?")
    return Card(
        media="file",
        media_id=ident,
        title="{0} ({1})".format(name, size_label),
        original_title=name,
        year=0,
        genres=(),
        rating=0.0,
        plot="",
        art=_clean_art({"thumb": _text(value.get("img"))}),
        action=action,
        size_label=size_label,
    )
