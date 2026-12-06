"""Controlled vocabularies: ``content/vocab/<axis>.toml``.

    [[term]]
    name = "Two Pointers"            # the exact spelling items use
    variant_of = "Enumerate"         # optional: an unreviewed spelling variant

An item tag must be the exact ``name`` of a term. Two terms may share a slug
only when one of them declares ``variant_of`` naming the other (a variant that
awaits the owner's merge decision, see ``docs/restructure/vocab-report.md``).
Axes today: pattern, technique, company. ``source`` and ``library`` have no
data yet and get a file when an item field needs them.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from typing import TYPE_CHECKING

from django.utils.text import slugify

if TYPE_CHECKING:
    from pathlib import Path

#: axis -> file name under ``content/vocab/``
AXES = {"pattern": "patterns", "technique": "techniques", "company": "companies"}


@dataclass(frozen=True)
class Term:
    name: str
    variant_of: str = ""

    @property
    def slug(self) -> str:
        return slugify(self.name)


def load_axis(  # noqa: C901 - one linear validation pass
    path: Path,
    axis: str,
    errors: list[str],
) -> dict[str, Term]:
    """``{name: Term}`` for one axis; problems are appended to ``errors``."""
    where = path.name
    if not path.is_file():
        return {}
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        errors.append(f"{where}: invalid TOML ({exc})")
        return {}
    errors.extend(
        f"{where}: unknown top-level key {k!r}" for k in sorted(set(data) - {"term"})
    )
    terms: dict[str, Term] = {}
    for i, raw in enumerate(data.get("term", [])):
        label = f"{where}: term #{i + 1}"
        errors.extend(
            f"{label}: unknown field {k!r}"
            for k in sorted(set(raw) - {"name", "variant_of"})
        )
        name = raw.get("name")
        if not isinstance(name, str) or not name.strip():
            errors.append(f"{label}: name is required")
            continue
        if name != name.strip() or not slugify(name):
            errors.append(f"{label}: {name!r} is not a usable term name")
            continue
        if name in terms:
            errors.append(f"{where}: duplicate term {name!r}")
            continue
        terms[name] = Term(name, str(raw.get("variant_of", "")))
    by_slug: dict[str, list[Term]] = {}
    for term in terms.values():
        by_slug.setdefault(term.slug, []).append(term)
        if term.variant_of and term.variant_of not in terms:
            errors.append(
                f"{where}: {term.name!r} is a variant of "
                f"unknown term {term.variant_of!r}",
            )
        elif term.variant_of and terms[term.variant_of].variant_of:
            errors.append(f"{where}: {term.name!r} points at another variant")
    for slug, group in by_slug.items():
        if len(group) > 1:
            canon = [t for t in group if not t.variant_of]
            ok = len(canon) == 1 and all(
                t.variant_of == canon[0].name for t in group if t is not canon[0]
            )
            if not ok:
                names = sorted(t.name for t in group)
                errors.append(
                    f"{where}: {names} share the slug {slug!r} "
                    f"without a variant_of link",
                )
    return terms


def load_all(root: Path, errors: list[str]) -> dict[str, dict[str, Term]]:
    return {
        axis: load_axis(root / f"{stem}.toml", axis, errors)
        for axis, stem in AXES.items()
    }


def render(terms: list[Term]) -> str:
    from pyverse.catalog.contentfiles import toml_io  # noqa: PLC0415

    rows = [
        {"name": t.name, **({"variant_of": t.variant_of} if t.variant_of else {})}
        for t in terms
    ]
    return toml_io.dumps({"term": rows}) if rows else ""
