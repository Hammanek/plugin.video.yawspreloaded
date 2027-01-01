"""Pure filename classification shared by local SMB library scans."""

from dataclasses import dataclass
import re
import unicodedata


@dataclass(frozen=True)
class ParsedMedia:
    media: str
    title: str
    year: int = 0
    season: int = -1
    episode: int = -1


_EPISODE = re.compile(
    r"(?<![A-Za-z0-9])(?:[sS](\d{1,2})[ ._-]*[eE](\d{1,3})|(\d{1,2})[xX](\d{2}))(?!\d)"
)
_YEAR = re.compile(r"(?<!\d)((?:19|20)\d{2})(?!\d)")
_RELEASE = re.compile(
    r"^(?:480p|576p|720p|1080p|2160p|4k|8k|blu[ ._-]?ray|bdrip|web[ ._-]?dl|"
    r"webrip|hdrip|dvdrip|x26[45]|h[ ._-]?26[45]|hevc|xvid|aac|dts|proper|"
    r"repack|remux|hdr|dv)$",
    re.IGNORECASE,
)
_GENERIC = frozenset(("movie", "film", "video", "episode", "disk", "disc", "cd1", "cd2"))
_DUBBING = re.compile(r"(?<!\w)cz[ ._-]?dab(?:ing)?(?!\w)", re.IGNORECASE)
_SEASON_FOLDER = re.compile(r"^(?:season|s)[ ._-]*\d{0,2}$", re.IGNORECASE)


def normalize_media_title(value):
    if not isinstance(value, str):
        return ""
    decomposed = "".join(
        character for character in unicodedata.normalize("NFKD", value.casefold())
        if not unicodedata.combining(character)
    )
    normalized = unicodedata.normalize("NFC", decomposed)
    return " ".join("".join(
        character if character.isalnum() else " " for character in normalized
    ).split())


def _clean_title(value, current_year):
    value = re.sub(r"\.[A-Za-z0-9]{2,5}$", "", value or "")
    value = re.sub(r"[._]+", " ", value)
    value = re.sub(r"\s+[-–]\s+", " ", value)
    value = _DUBBING.sub(" ", value)
    words = value.split()
    for index, word in enumerate(words):
        if _RELEASE.fullmatch(word):
            words = words[:index]
            break
    value = " ".join(words)
    matches = [match for match in _YEAR.finditer(value) if 1900 <= int(match.group(1)) <= current_year + 1]
    year = 0
    if matches and value[:matches[-1].start()].strip(" ()[]-–"):
        match = matches[-1]
        year = int(match.group(1))
        value = value[:match.start()] + " " + value[match.end():]
    value = re.sub(r"[\s()\[\]{}_-]+", " ", value).strip(" -–")
    return " ".join(value.split()), year


def _parent_title(parts, current_year):
    for part in reversed(parts):
        if _SEASON_FOLDER.fullmatch(part.strip()):
            continue
        title, year = _clean_title(part, current_year)
        if title and normalize_media_title(title) not in _GENERIC:
            return title, year
    return "", 0


def parse_media_path(relative_path, current_year):
    if not isinstance(relative_path, str):
        relative_path = ""
    parts = [part for part in relative_path.replace("\\", "/").split("/") if part]
    filename = parts[-1] if parts else ""
    parents = parts[:-1]
    candidates = [filename] + list(reversed(parents))
    for index, candidate in enumerate(candidates):
        match = _EPISODE.search(candidate)
        if match is None:
            continue
        title, year = _clean_title(candidate[:match.start()], current_year)
        if not title or normalize_media_title(title) in _GENERIC:
            parent_parts = parents if index == 0 else parents[:len(parents) - index]
            title, parent_year = _parent_title(parent_parts, current_year)
            year = year or parent_year
        season = int(match.group(1) or match.group(3))
        episode = int(match.group(2) or match.group(4))
        return ParsedMedia("episode", title, year, season, episode)

    title, year = _clean_title(filename, current_year)
    if not title or normalize_media_title(title) in _GENERIC:
        parent_title, parent_year = _parent_title(parents, current_year)
        if parent_title:
            return ParsedMedia("movie", parent_title, year or parent_year)
    return ParsedMedia("movie", title, year)
