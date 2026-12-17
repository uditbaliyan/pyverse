"""Hand-curated problem sheets: ``catalog/sheets/<slug>.toml``.

    title = "Two-pointer warm-up"
    description = "Short text shown on the sheet page."
    uids = ["problem:two-sum", "problem:valid-palindrome"]   # order is the sheet

Optional, for the sheet pages:

    channel = "NeetCode"      # YouTube channel searched for a question with no video
    links = [{label = "NeetCode 150", url = "https://neetcode.io/..."}]   # resources
    [videos]                  # explicit video per question; overrides the search
    "problem:two-sum" = "https://www.youtube.com/watch?v=..."

The file name is the sheet's slug. Validation is strict and loud: unknown
fields, a missing title, a duplicate uid, or a uid that is not a published
problem in the content index all raise ``SheetError`` listing every problem
found, so a bad sheet fails the build instead of rendering a short list.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import quote_plus
from urllib.parse import urlparse

SHEETS_DIR = Path(__file__).parent / "sheets"
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_FIELDS = {"title", "description", "uids", "channel", "links", "videos"}
_YOUTUBE_HOSTS = frozenset(
    {"www.youtube.com", "youtube.com", "m.youtube.com", "youtu.be"},
)
YOUTUBE_SEARCH = "https://www.youtube.com/results?search_query="
RESERVED_SLUGS = frozenset({"index"})


class SheetError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass(frozen=True)
class Sheet:
    slug: str
    title: str
    description: str
    uids: tuple[str, ...]
    channel: str = ""
    links: tuple[tuple[str, str], ...] = ()  # (label, https url)
    videos: tuple[tuple[str, str], ...] = ()  # (uid, youtube url)

    def video_for(self, uid: str, title: str) -> tuple[str, bool]:
        """``(url, is_search)``: the curated video, else a YouTube search for it."""
        explicit = dict(self.videos).get(uid)
        if explicit:
            return explicit, False
        query = f"{title} {self.channel}" if self.channel else f"{title} python"
        return YOUTUBE_SEARCH + quote_plus(query), True


def _https(url: object) -> bool:
    return (
        isinstance(url, str)
        and urlparse(url).scheme == "https"
        and bool(
            urlparse(url).netloc,
        )
    )


def _extra_errors(name: str, data: dict, uids: list) -> list[str]:
    errors: list[str] = []
    channel = data.get("channel", "")
    if not isinstance(channel, str) or len(channel) > 60:  # noqa: PLR2004
        errors.append(f"{name}: channel must be a short string")
    links = data.get("links", [])
    if not isinstance(links, list):
        errors.append(f"{name}: links must be a list of {{label, url}} tables")
        links = []
    for i, link in enumerate(links, 1):
        ok = isinstance(link, dict) and set(link) == {"label", "url"}
        if not ok or not str(link["label"]).strip() or not _https(link["url"]):
            errors.append(f"{name}: links #{i} needs a label and an https url")
    videos = data.get("videos", {})
    if not isinstance(videos, dict):
        errors.append(f"{name}: videos must be a table of uid = youtube url")
        videos = {}
    for uid, url in videos.items():
        if uid not in uids:
            errors.append(f"{name}: video for {uid!r}, which is not in the sheet")
        host = urlparse(url).netloc if isinstance(url, str) else ""
        if not _https(url) or host not in _YOUTUBE_HOSTS:
            errors.append(f"{name}: video for {uid!r} must be an https YouTube url")
    return errors


def _uid_errors(name: str, uids: list, known_uids: set[str]) -> list[str]:
    errors, seen = [], set()
    for uid in uids:
        if uid in seen:
            errors.append(f"{name}: duplicate uid {uid!r}")
        elif uid not in known_uids:
            errors.append(f"{name}: unknown or unpublished problem uid {uid!r}")
        seen.add(uid)
    return errors


def load_sheets(
    known_uids: set[str],
    directory: Path | None = None,
) -> list[Sheet]:
    """Every sheet, sorted by title. ``known_uids``: published problem uids."""
    directory = SHEETS_DIR if directory is None else directory
    errors: list[str] = []
    sheets: list[Sheet] = []
    for path in sorted(directory.glob("*.toml")) if directory.is_dir() else []:
        name = path.name
        if not _SLUG.match(path.stem) or path.stem in RESERVED_SLUGS:
            errors.append(f"{name}: file name is not a usable slug")
            continue
        try:
            data = tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            errors.append(f"{name}: invalid TOML ({exc})")
            continue
        errors.extend(
            f"{name}: unknown field {extra!r}" for extra in sorted(set(data) - _FIELDS)
        )
        title = data.get("title")
        uids = data.get("uids")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"{name}: title is required")
        if not isinstance(uids, list) or not uids:
            errors.append(f"{name}: uids must be a non-empty list")
            continue
        errors.extend(_uid_errors(name, uids, known_uids))
        extra = _extra_errors(name, data, uids)
        errors.extend(extra)
        if extra:
            continue
        sheets.append(
            Sheet(
                slug=path.stem,
                title=str(title),
                description=str(data.get("description", "")),
                uids=tuple(uids),
                channel=str(data.get("channel", "")),
                links=tuple(
                    (str(lk["label"]), lk["url"]) for lk in data.get("links", [])
                ),
                videos=tuple(data.get("videos", {}).items()),
            ),
        )
    if errors:
        raise SheetError(errors)
    return sorted(sheets, key=lambda s: (s.title.lower(), s.slug))
