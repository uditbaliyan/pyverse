"""Plan and apply the primary navigation from ``docs/restructure/navigation.toml``."""

from __future__ import annotations

import tomllib
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from pathlib import Path

_FIELDS = {"label", "url", "keep"}


class NavigationError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def parse(text: str) -> list[dict]:
    data = tomllib.loads(text)
    errors = [f"unknown top-level key {k!r}" for k in sorted(set(data) - {"item"})]
    items = data.get("item", [])
    for i, item in enumerate(items, 1):
        name = f"item #{i}"
        errors += [f"{name}: unknown field {k!r}" for k in sorted(set(item) - _FIELDS)]
        if "keep" in item:
            if set(item) != {"keep"}:
                errors.append(f"{name}: `keep` takes no other field")
        elif not (item.get("label") and str(item.get("url", "")).startswith("/")):
            errors.append(f"{name}: needs a label and a url starting with '/'")
    labels = [i.get("label") or i.get("keep") for i in items]
    errors += [
        f"duplicate item {x!r}"
        for x in sorted({x for x in labels if labels.count(x) > 1})
    ]
    if not items:
        errors.append("no items")
    if errors:
        raise NavigationError(errors)
    return items


def load(path: Path) -> list[dict]:
    return parse(path.read_text(encoding="utf-8"))


def plan(items: list[dict], current: dict[str, str]) -> list[tuple[str, str]]:
    """Final ``[(label, url)]``. ``current`` maps today's labels to urls."""
    missing = [i["keep"] for i in items if "keep" in i and i["keep"] not in current]
    if missing:
        raise NavigationError(
            [f"keep {m!r}: no such nav item in the CMS" for m in missing],
        )
    return [
        (i["keep"], current[i["keep"]]) if "keep" in i else (i["label"], i["url"])
        for i in items
    ]
