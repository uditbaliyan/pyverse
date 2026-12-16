"""The Problems directory, read from the content index.

One loader feeds the JSON index, the landing pages and the sitemap, so they can
never disagree. Query count is constant: published problem rows, the subject
tree, and nothing per problem.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from dataclasses import field

from django.utils.text import slugify

from pyverse.catalog import sheets as sheets_mod
from pyverse.catalog.index import subject_paths
from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import ItemKind
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject
from pyverse.taxonomy import Difficulty

DIFFICULTIES = (Difficulty.EASY, Difficulty.MEDIUM, Difficulty.HARD)
RESERVED_SLUGS = frozenset({"subject", "pattern", "difficulty", "list", "index.json"})
INDEX_VERSION = 1


class VocabularyError(Exception):
    """Two different tag names collapse to one URL slug."""


@dataclass
class Row:
    slug: str
    uid: str
    title: str
    difficulty: str
    subject_path: str
    subject_title: str
    patterns: list[tuple[str, str]]
    techniques: list[tuple[str, str]]
    companies: list[tuple[str, str]]
    sheets: list[str] = field(default_factory=list)
    updated_at: object = None

    @property
    def url(self) -> str:
        return f"/problems/{self.slug}/"


@dataclass
class Directory:
    rows: list[Row]
    subjects: list[tuple[str, str]]  # (slug path, title), only with problems
    patterns: list[tuple[str, str]]
    techniques: list[tuple[str, str]]
    companies: list[tuple[str, str]]
    sheets: list[sheets_mod.Sheet]


def _vocab(names: set[str], what: str):
    """``([(slug, label)], {name: slug})``.

    Names that differ only by case share one entry (the data is not touched;
    merging tags is Phase 7's reviewed step). Two genuinely different names
    that slugify alike raise, so nothing is silently folded together.
    """
    groups: dict[str, set[str]] = {}
    for name in names:
        slug = slugify(name)
        if not slug:
            msg = f"{what} {name!r} has no usable URL slug"
            raise VocabularyError(msg)
        groups.setdefault(slug, set()).add(name)
    pairs, name_to_slug = [], {}
    for slug, variants in groups.items():
        if len({v.casefold() for v in variants}) > 1:
            msg = f"{what} names {sorted(variants)} share the slug {slug!r}"
            raise VocabularyError(msg)
        pairs.append((slug, sorted(variants)[0]))
        name_to_slug.update(dict.fromkeys(variants, slug))
    return sorted(pairs, key=lambda kv: (kv[1].lower(), kv[0])), name_to_slug


def load(sheets_dir=None) -> Directory:
    items = list(
        ContentItem.objects.filter(
            kind=ItemKind.PROBLEM,
            status=ItemStatus.PUBLISHED,
        ).values("uid", "title", "difficulty", "subject_id", "meta", "updated_at"),
    )
    paths = subject_paths()
    titles = dict(Subject.objects.values_list("pk", "title"))
    rank = {d: i for i, d in enumerate(DIFFICULTIES)}
    items.sort(key=lambda i: (rank.get(i["difficulty"], 9), i["title"].lower()))

    names = {
        axis: {n for i in items for n in i["meta"].get(axis, [])}
        for axis in ("patterns", "techniques", "companies")
    }
    built = {axis: _vocab(names[axis], axis[:-1]) for axis in names}
    vocab = {axis: built[axis][0] for axis in built}
    slug_of = {axis: built[axis][1] for axis in built}
    label_of = {axis: dict(vocab[axis]) for axis in vocab}

    def tags(i, axis):
        slugs = sorted({slug_of[axis][n] for n in i["meta"].get(axis, [])})
        return [(sl, label_of[axis][sl]) for sl in slugs]

    rows = [
        Row(
            slug=i["meta"]["slug"],
            uid=i["uid"],
            title=i["title"],
            difficulty=i["difficulty"],
            subject_path=paths[i["subject_id"]],
            subject_title=titles[i["subject_id"]],
            patterns=tags(i, "patterns"),
            techniques=tags(i, "techniques"),
            companies=tags(i, "companies"),
            updated_at=i["updated_at"],
        )
        for i in items
    ]
    clash = RESERVED_SLUGS & {r.slug for r in rows}
    if clash:
        msg = f"problem slug(s) collide with /problems/ routes: {sorted(clash)}"
        raise VocabularyError(msg)

    loaded = sheets_mod.load_sheets({r.uid for r in rows}, sheets_dir)
    by_uid = {r.uid: r for r in rows}
    for sheet in loaded:
        for uid in sheet.uids:
            by_uid[uid].sheets.append(sheet.slug)

    used = {r.subject_path for r in rows}
    subjects = sorted(
        {
            (p, titles[pk])
            for pk, p in paths.items()
            if any(u == p or u.startswith(p + "/") for u in used)
        },
    )
    return Directory(
        rows=rows,
        subjects=subjects,
        patterns=vocab["patterns"],
        techniques=vocab["techniques"],
        companies=vocab["companies"],
        sheets=loaded,
    )


def build_index(directory: Directory) -> str:
    """Compact JSON for the client-side filters (about 100 bytes per problem).

    Vocabularies are ``[slug, label]`` pairs; a problem row refers to them by
    position: ``[slug, title, difficulty, subject, patterns, techniques,
    companies, sheets]``.
    """
    pos = {
        "d": {d: i for i, d in enumerate(DIFFICULTIES)},
        "s": {p: i for i, (p, _) in enumerate(directory.subjects)},
        "pa": {s: i for i, (s, _) in enumerate(directory.patterns)},
        "te": {s: i for i, (s, _) in enumerate(directory.techniques)},
        "co": {s: i for i, (s, _) in enumerate(directory.companies)},
        "sh": {s.slug: i for i, s in enumerate(directory.sheets)},
    }
    data = {
        "v": INDEX_VERSION,
        "d": list(DIFFICULTIES),
        "s": [list(x) for x in directory.subjects],
        "pa": [list(x) for x in directory.patterns],
        "te": [list(x) for x in directory.techniques],
        "co": [list(x) for x in directory.companies],
        "sh": [[s.slug, s.title] for s in directory.sheets],
        "p": [
            [
                r.slug,
                r.title,
                pos["d"].get(r.difficulty, -1),  # empty difficulty must not crash
                pos["s"][r.subject_path],
                [pos["pa"][s] for s, _ in r.patterns],
                [pos["te"][s] for s, _ in r.techniques],
                [pos["co"][s] for s, _ in r.companies],
                [pos["sh"][s] for s in r.sheets],
            ]
            for r in directory.rows
        ],
    }
    return json.dumps(data, separators=(",", ":"), ensure_ascii=False)


def landing_paths(directory: Directory | None = None) -> list[str]:
    """Every URL the directory owns: the page, its index and all landing pages."""
    d = directory or load()
    paths = ["/problems/", "/problems/index.json", "/sheets/"]
    paths += [
        f"/problems/difficulty/{diff}/"
        for diff in DIFFICULTIES
        if any(r.difficulty == diff for r in d.rows)
    ]
    # `/problems/subject/<path>/` is retired: it 301s to `/problems/<path>/`
    # (catalog/redirects.toml), so it is neither listed nor exported as a page.
    paths += [f"/problems/pattern/{s}/" for s, _ in d.patterns]
    paths += [f"/problems/list/{s.slug}/" for s in d.sheets]
    return paths


def sitemap_entries():
    """``[(path, lastmod)]`` for every HTML page of the directory (not the JSON)."""
    d = load()

    def newest(rows):
        stamps = [r.updated_at for r in rows if r.updated_at]
        return max(stamps) if stamps else None

    out = []
    for path in landing_paths(d):
        if path.endswith(".json"):
            continue
        parts = path.strip("/").split("/")
        if len(parts) == 1:
            rows = d.rows
        elif parts[1] == "difficulty":
            rows = [r for r in d.rows if r.difficulty == parts[2]]
        elif parts[1] == "subject":
            sp = "/".join(parts[2:])
            rows = [
                r
                for r in d.rows
                if r.subject_path == sp or r.subject_path.startswith(sp + "/")
            ]
        elif parts[1] == "pattern":
            rows = [r for r in d.rows if any(s == parts[2] for s, _ in r.patterns)]
        else:
            rows = [r for r in d.rows if parts[2] in r.sheets]
        out.append((path, newest(rows)))
    return out
