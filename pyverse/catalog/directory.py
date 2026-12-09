"""DEPRECATED (Practice IA, see DEVLOG 2026-12-09).

The Question Bank hub/subject data. Every /question-bank/** URL now 301s
(catalog/redirects.toml); replaced by catalog/practice.py. Kept for the
follow-up patch that deletes it; do not build on it.

Read side of the index: hub counts and subject listings.

Every query count here is constant: it depends on the number of subjects at
most through one fetch of the tree, never on the number of items.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass
from dataclasses import field

from django.db.models import Count

from pyverse.catalog.index import subject_url
from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import ItemKind
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject
from pyverse.catalog.tabs import KINDS_BY_TAB
from pyverse.catalog.tabs import QUESTIONS
from pyverse.catalog.tabs import TAB_BY_KIND
from pyverse.catalog.tabs import TABS

KIND_ORDER = ("mcq", "tf", "output", "trace", "puzzle", "problem")
KIND_LABELS = {
    "mcq": "Multiple choice",
    "tf": "True / false",
    "output": "Predict the output",
    "trace": "Trace",
    "puzzle": "Puzzles",
    "problem": "Problems",
}
assert set(KIND_ORDER) <= set(ItemKind.values)


def sort_key(subject: Subject):
    """Same order as ``Subject.children_ordered()``: ``order`` then ``title``."""
    return (subject.order, subject.title)


@dataclass
class Node:
    subject: Subject
    slug_path: str
    kinds: dict[str, int] = field(default_factory=lambda: defaultdict(int))
    children: list[Node] = field(default_factory=list)

    @property
    def total(self) -> int:
        return sum(self.kinds.values())

    def tab_counts(self) -> dict[str, int]:
        out = dict.fromkeys(TABS, 0)
        for kind, n in self.kinds.items():
            out[TAB_BY_KIND[kind]] += n
        return out

    @property
    def url(self) -> str:
        counts = self.tab_counts()
        tab = next((t for t in TABS if counts[t]), QUESTIONS)
        return subject_url(self.slug_path, tab)

    @property
    def kind_rows(self):
        return [
            {"kind": k, "label": KIND_LABELS[k], "n": self.kinds[k]}
            for k in KIND_ORDER
            if self.kinds.get(k)
        ]


def load_tree():
    """All subjects as ``Node``s with subtree-rolled-up published counts.

    Two queries: the subject tree and one grouped count over the index.
    Returns ``(nodes_by_pk, roots)``; children are sorted like
    ``children_ordered`` and every node's ``kinds`` includes its descendants.
    """
    subjects = list(Subject.objects.all())  # path order: parents before children
    by_path = {s.path: s for s in subjects}
    step = Subject.steplen
    nodes: dict[int, Node] = {}
    for s in subjects:
        slugs = [by_path[s.path[: i * step]].slug for i in range(1, s.depth)]
        nodes[s.pk] = Node(subject=s, slug_path="/".join([*slugs, s.slug]))
    roots: list[Node] = []
    for s in subjects:
        node = nodes[s.pk]
        if s.depth == 1:
            roots.append(node)
        else:
            nodes[by_path[s.path[: (s.depth - 1) * step]].pk].children.append(node)
    counts = (
        ContentItem.objects.filter(status=ItemStatus.PUBLISHED, subject__isnull=False)
        .values("subject_id", "kind")
        .annotate(n=Count("id"))
    )
    for row in counts:
        s = nodes[row["subject_id"]].subject
        for depth in range(1, s.depth + 1):  # self and every ancestor
            nodes[by_path[s.path[: depth * step]].pk].kinds[row["kind"]] += row["n"]
    for node in nodes.values():
        node.children.sort(key=lambda n: sort_key(n.subject))
    roots.sort(key=lambda n: sort_key(n.subject))
    return nodes, roots


def hub_context():
    """Two levels for the hub: areas, and their direct children as rows.

    Deeper subjects are already rolled into their depth-2 ancestor. Subjects
    and kinds with a zero count are left out.
    """
    _, roots = load_tree()
    areas = []
    kind_totals: dict[str, dict] = {}
    for area in roots:
        if not area.total:
            continue
        rows = [c for c in area.children if c.total]
        areas.append({"node": area, "rows": rows})
        for row in rows or [area]:
            for k in row.kind_rows:
                slot = kind_totals.setdefault(
                    k["kind"],
                    {"kind": k["kind"], "label": k["label"], "total": 0, "rows": []},
                )
                slot["total"] += k["n"]
                slot["rows"].append({"node": row, "n": k["n"]})
    by_kind = [kind_totals[k] for k in KIND_ORDER if k in kind_totals]
    return {"areas": areas, "by_kind": by_kind}


def published_in(subject: Subject, tab: str):
    """Published index rows of ``subject`` and everything below it, in order."""
    return ContentItem.objects.filter(
        status=ItemStatus.PUBLISHED,
        subject__path__startswith=subject.path,
        kind__in=KINDS_BY_TAB[tab],
    ).order_by("subject__path", "position", "uid")


def sitemap_entries():
    """``[(url path, lastmod)]`` for the hub, every non-empty subject tab and its
    ``page/<n>/`` URLs. ``lastmod`` is the newest ``updated_at`` in the index
    for that subject subtree and tab (the whole index for the hub)."""
    from django.db.models import Max  # noqa: PLC0415

    from pyverse.catalog.tabs import PAGE_SIZE  # noqa: PLC0415

    nodes, _ = load_tree()
    by_path = {n.subject.path: n for n in nodes.values()}
    step = Subject.steplen
    newest: dict[tuple[int, str], object] = {}
    rows = (
        ContentItem.objects.filter(status=ItemStatus.PUBLISHED, subject__isnull=False)
        .values("subject_id", "kind")
        .annotate(last=Max("updated_at"))
    )
    overall = None
    for row in rows:
        s = nodes[row["subject_id"]].subject
        last = row["last"]
        if last and (overall is None or last > overall):
            overall = last
        for depth in range(1, s.depth + 1):
            key = (
                by_path[s.path[: depth * step]].subject.pk,
                TAB_BY_KIND[row["kind"]],
            )
            if last and (key not in newest or last > newest[key]):
                newest[key] = last
    out = [("/question-bank/", overall)]
    for node in nodes.values():
        for tab, n in node.tab_counts().items():
            if not n:
                continue
            last = newest.get((node.subject.pk, tab))
            pages = -(-n // PAGE_SIZE)
            out.extend(
                (subject_url(node.slug_path, tab, p), last) for p in range(1, pages + 1)
            )
    return sorted(out, key=lambda e: e[0])
