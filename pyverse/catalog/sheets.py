"""Hand-curated problem sheets: ``catalog/sheets/<slug>.toml``.

    title = "Two-pointer warm-up"
    description = "Short text shown on the sheet page."
    uids = ["problem:two-sum", "problem:valid-palindrome"]   # order is the sheet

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

SHEETS_DIR = Path(__file__).parent / "sheets"
_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_FIELDS = {"title", "description", "uids"}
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
        sheets.append(
            Sheet(
                slug=path.stem,
                title=str(title),
                description=str(data.get("description", "")),
                uids=tuple(uids),
            ),
        )
    if errors:
        raise SheetError(errors)
    return sorted(sheets, key=lambda s: (s.title.lower(), s.slug))
