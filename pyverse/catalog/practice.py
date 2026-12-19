"""Practice: the Problems and Quiz trees, read from the content index.

One decision per screen: a learner picks a *kind* (Problems or Quiz) once, then
a topic, then works. This module answers every question those screens ask, so
views stay thin and templates hold no logic.

* Source of truth is ``catalog.ContentItem`` + ``catalog.Subject``. No new
  models.
* A *topic* is a depth-2 subject (``/<kind>/<area>/<subject>/``). Items filed
  under a deeper subject roll up into their depth-2 ancestor, as in the old
  Question Bank hub.
* Counts come from ONE grouped query on ``(subject, kind)``.
* Kind map: ``problem`` -> Problems; ``mcq``/``tf``/``output``/``trace``/
  ``quiz`` -> Quiz. Puzzles are out of scope and never counted here.
"""

from __future__ import annotations

from dataclasses import dataclass
from dataclasses import field
from functools import cached_property

from django.contrib.contenttypes.models import ContentType
from django.core.paginator import EmptyPage
from django.core.paginator import Paginator
from django.db.models import Count
from django.db.models import Max
from django.http import Http404

from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject

PROBLEMS = "problems"
QUIZ = "quiz"
KINDS = (PROBLEMS, QUIZ)

#: Index kinds behind each Practice kind.
ITEM_KINDS = {
    PROBLEMS: ("problem",),
    QUIZ: ("mcq", "tf", "output", "trace", "quiz"),
}
KIND_OF_ITEM = {item: kind for kind, items in ITEM_KINDS.items() for item in items}

LABELS = {PROBLEMS: "Problems", QUIZ: "Quiz"}
#: ``(singular, plural)`` of what a count counts.
UNITS = {PROBLEMS: ("problem", "problems"), QUIZ: ("question", "questions")}
#: One line under each door on the Practice home.
BLURBS = {
    PROBLEMS: "Write code, run it in your browser and get it checked.",
    QUIZ: "Short questions with instant feedback and the reason why.",
}

#: Rows per topic page. Problems are never paged: one page per topic, filtered in
#: the browser (``static/js/problem-filter.js``), so a topic is one URL however
#: large it grows. Quiz questions are played in place, 12 to a page.
PROBLEMS_UNPAGED = 100_000
PAGE_SIZE = {PROBLEMS: PROBLEMS_UNPAGED, QUIZ: 12}
#: Badge tone per difficulty (text is always shown too: never colour alone).
DIFFICULTY_TONES = {"easy": "ok", "medium": "warn", "hard": "err"}
#: Topic chips on a Practice door.
CHIP_LIMIT = 5
#: Subject depth of a topic: ``area/subject``.
TOPIC_DEPTH = 2

#: First URL segment after ``/<kind>/`` that is not an area: the paging marker
#: and the legacy ``/problems/...`` landing routes that stay alive, unlinked.
RESERVED_AREA_SLUGS = frozenset(
    {"page", "difficulty", "pattern", "list", "subject", "index.json"},
)


def plural(n: int, kind: str) -> str:
    """``"1 problem"`` / ``"12 problems"``."""
    one, many = UNITS[kind]
    return f"{n} {one if n == 1 else many}"


# ── Topics ────────────────────────────────────────────────────────────────


@dataclass(frozen=True)
class Topic:
    """One depth-2 subject as seen from one kind."""

    kind: str
    subject: Subject
    area: Subject
    count: int
    last: object = None  # newest ``updated_at`` in the topic, for the sitemap

    @property
    def title(self) -> str:
        return self.subject.title

    @property
    def slug_path(self) -> str:
        return f"{self.area.slug}/{self.subject.slug}"

    @property
    def pages(self) -> int:
        return -(-self.count // PAGE_SIZE[self.kind])

    @property
    def label(self) -> str:
        return plural(self.count, self.kind)

    def url(self, page: int = 1) -> str:
        url = f"/{self.kind}/{self.slug_path}/"
        return url if page <= 1 else f"{url}page/{page}/"


@dataclass(frozen=True)
class Area:
    """An area (depth-1 subject) and its non-empty topics for one kind."""

    subject: Subject
    topics: list[Topic] = field(default_factory=list)

    @property
    def title(self) -> str:
        return self.subject.title

    @property
    def slug(self) -> str:
        return self.subject.slug

    @property
    def kind(self) -> str:
        return self.topics[0].kind

    @property
    def count(self) -> int:
        return sum(t.count for t in self.topics)

    @property
    def last(self) -> object:
        return max((t.last for t in self.topics if t.last), default=None)

    def url(self) -> str:
        """``/quiz/<area>/``. Only Quiz has area pages: ``/problems/<area>/`` is
        ambiguous with a problem slug (see ``check_slugs``)."""
        return f"/{self.kind}/{self.slug}/"


def _sort_key(subject: Subject) -> tuple[int, str]:
    return (subject.order, subject.title.lower())


def counts() -> dict[tuple[int, str], dict]:
    """``{(topic subject pk, kind): {"n", "last"}}`` from ONE grouped query.

    Published items only. Items under a deeper subject are rolled into their
    depth-2 ancestor; items filed directly on an area have no topic page and
    are left out (``check_slugs`` reports them).
    """
    grouped = (
        ContentItem.objects.filter(
            status=ItemStatus.PUBLISHED,
            subject__isnull=False,
            kind__in=list(KIND_OF_ITEM),
        )
        .values("subject__path", "kind")
        .annotate(n=Count("id"), last=Max("updated_at"))
    )
    step = Subject.steplen
    # Two cheap queries in total: this one, and the (tiny) subject table below.
    pk_by_path = {s.path: s.pk for s in Subject.objects.all()}
    out: dict[tuple[int, str], dict] = {}
    for row in grouped:
        path = row["subject__path"]
        if len(path) // step < TOPIC_DEPTH:
            continue
        key = (pk_by_path[path[: TOPIC_DEPTH * step]], KIND_OF_ITEM[row["kind"]])
        slot = out.setdefault(key, {"n": 0, "last": None})
        slot["n"] += row["n"]
        if row["last"] and (slot["last"] is None or row["last"] > slot["last"]):
            slot["last"] = row["last"]
    return out


def _load() -> dict[str, list[Topic]]:
    """Every non-empty topic per kind, in display order."""
    totals = counts()
    subjects = {s.pk: s for s in Subject.objects.all()}
    by_path = {s.path: s for s in subjects.values()}
    step = Subject.steplen
    found: dict[str, list[Topic]] = {kind: [] for kind in KINDS}
    for (pk, kind), slot in totals.items():
        subject = subjects[pk]
        area = by_path[subject.path[:step]]
        found[kind].append(Topic(kind, subject, area, slot["n"], slot["last"]))
    for topics in found.values():
        topics.sort(key=lambda t: (_sort_key(t.area), _sort_key(t.subject)))
    return found


def topics(kind: str) -> list[Topic]:
    """Non-empty topics of ``kind``: empty subjects are never listed."""
    return _load()[kind]


def _group_areas(found: list[Topic]) -> list[Area]:
    grouped: dict[int, Area] = {}
    for topic in found:
        grouped.setdefault(topic.area.pk, Area(topic.area)).topics.append(topic)
    return list(grouped.values())


def areas(kind: str) -> list[Area]:
    """Topics grouped by area, areas and topics in their authored order."""
    return _group_areas(topics(kind))


def find_area(kind: str, area_slug: str) -> Area:
    """The area at ``/<kind>/<area>/``; 404 when it has no items."""
    for area in areas(kind):
        if area.slug == area_slug:
            return area
    raise Http404


def _chips(found: list[Topic]) -> list[Topic]:
    biggest = sorted(found, key=lambda t: (-t.count, t.title.lower()))
    return biggest[:CHIP_LIMIT]


def _area_chips(found: list[Area]) -> list[Area]:
    biggest = sorted(found, key=lambda a: (-a.count, a.title.lower()))
    return biggest[:CHIP_LIMIT]


def doors() -> list[dict]:
    """The two doors of the Practice home: Problems, then Quiz. Always both."""
    loaded = _load()
    out = []
    for kind in KINDS:
        found = loaded[kind]
        total = sum(t.count for t in found)
        # Quiz is browsed subject first (317 topics do not fit on a card), so its
        # chips and its "All N ..." link count subjects. Problems keep topics.
        by_area = _group_areas(found) if kind == QUIZ else None
        index = by_area if by_area is not None else found
        out.append(
            {
                "kind": kind,
                "label": LABELS[kind],
                "blurb": BLURBS[kind],
                "url": f"/{kind}/",
                "count": total,
                "unit": plural(total, kind),
                "topic_count": len(found),
                "index_count": len(index),
                "index_noun": "subject" if kind == QUIZ else "topic",
                "chips": _area_chips(by_area) if by_area is not None else _chips(found),
            },
        )
    return out


def find_topic(kind: str, area_slug: str, subject_slug: str) -> Topic:
    """The topic at ``/<kind>/<area>/<subject>/``; 404 when it has no items."""
    for topic in topics(kind):
        if topic.area.slug == area_slug and topic.subject.slug == subject_slug:
            return topic
    raise Http404


# ── Pages ─────────────────────────────────────────────────────────────────


@dataclass
class Page:
    """One page of a topic, ready for a template."""

    topic: Topic
    number: int
    pages: int
    total: int
    offset: int
    rows: list[dict] = field(default_factory=list)
    groups: list[dict] = field(default_factory=list)  # quiz: rows by quiz title
    slugs: list[str] = field(default_factory=list)  # progress keys
    urls: list[str] = field(default_factory=list)  # parallel to ``slugs``

    @cached_property
    def prev_url(self) -> str:
        return self.topic.url(self.number - 1) if self.number > 1 else ""

    @cached_property
    def next_url(self) -> str:
        return self.topic.url(self.number + 1) if self.number < self.pages else ""

    @cached_property
    def links(self) -> list[dict]:
        return [
            {"number": n, "url": self.topic.url(n), "current": n == self.number}
            for n in range(1, self.pages + 1)
        ]

    @property
    def keyed(self) -> list[dict]:
        """``[{"slug", "url"}]``: how the browser finds the next unsolved item."""
        return [
            {"slug": s, "url": u} for s, u in zip(self.slugs, self.urls, strict=True)
        ]

    @property
    def first_url(self) -> str:
        """Where "Next unsolved" points before the browser knows progress."""
        return self.rows[0]["url"] if self.rows and self.topic.kind == PROBLEMS else ""


def _topic_items(topic: Topic):
    """Published index rows of the topic and everything below it, in order."""
    return list(
        ContentItem.objects.filter(
            status=ItemStatus.PUBLISHED,
            subject__path__startswith=topic.subject.path,
            kind__in=ITEM_KINDS[topic.kind],
        )
        .order_by("subject__path", "position", "uid")
        .only(
            "uid",
            "kind",
            "title",
            "difficulty",
            "url_path",
            "meta",
            "content_type_id",
            "object_id",
        ),
    )


def problem_slug(item: ContentItem) -> str:
    """``/problems/two-sum/`` -> ``two-sum``: the key progress is stored under."""
    return item.url_path.strip("/").rsplit("/", 1)[-1]


def _problem_row(number: int, item: ContentItem) -> dict:
    return {
        "number": number,
        "slug": problem_slug(item),
        "title": item.title,
        "url": item.url_path,
        "difficulty": item.difficulty,
        "difficulty_label": item.difficulty.capitalize() if item.difficulty else "",
        "difficulty_tone": DIFFICULTY_TONES.get(item.difficulty, "neutral"),
        "patterns": list((item.meta or {}).get("patterns", [])),
    }


def _quiz_groups(items: list[ContentItem], first_number: int) -> list[dict]:
    """The page's questions, grouped under their quiz title (first seen first)."""
    from pyverse.quiz.models import Question  # noqa: PLC0415

    question_type = ContentType.objects.get_for_model(Question)
    ids = [i.object_id for i in items if i.content_type_id == question_type.pk]
    by_pk = {
        q.pk: q
        for q in Question.objects.filter(pk__in=ids)
        .select_related("quiz")
        .prefetch_related("choices")
    }
    groups: dict[str, dict] = {}
    for number, item in enumerate(items, first_number):
        question = (
            by_pk.get(item.object_id)
            if item.content_type_id == question_type.pk
            else None
        )
        title = item.meta.get("quiz_title") or (question.quiz.title if question else "")
        group = groups.setdefault(title, {"title": title, "rows": []})
        # A row is a Question the browser grades, or (any other indexed kind)
        # a plain titled row, so what the page shows always equals what was
        # counted. It is never a link: ``url_path`` of a question still holds
        # the retired /question-bank/ anchor.
        group["rows"].append(
            {"number": number, "item": item, "question": question},
        )
    return list(groups.values())


def page_of(kind: str, area_slug: str, subject_slug: str, number: int = 1) -> Page:
    """Page ``number`` of a topic; 404 for an empty topic or a page past the end."""
    topic = find_topic(kind, area_slug, subject_slug)
    items = _topic_items(topic)
    paginator = Paginator(items, PAGE_SIZE[kind])
    try:
        current = paginator.page(number)
    except EmptyPage as exc:
        raise Http404 from exc
    offset = (current.number - 1) * PAGE_SIZE[kind]
    page = Page(
        topic=topic,
        number=current.number,
        pages=paginator.num_pages,
        total=paginator.count,
        offset=offset,
    )
    chunk = list(current.object_list)
    if kind == PROBLEMS:
        page.rows = [_problem_row(n, i) for n, i in enumerate(chunk, offset + 1)]
        # Progress keys and links cover the WHOLE topic, not just this page, so
        # "Next unsolved" can point to a problem on another page.
        page.slugs = [problem_slug(i) for i in items]
        page.urls = [i.url_path for i in items]
    else:
        page.groups = _quiz_groups(chunk, offset + 1)
        page.rows = [row for g in page.groups for row in g["rows"]]
        page.slugs = [i.uid for i in chunk]
        page.urls = ["" for _ in chunk]
    return page


def continue_data() -> list[dict]:
    """Every topic with the progress keys of its items, for the "Continue" strip.

    One query. ``slugs`` are what the browser stores progress under: problem
    slugs for Problems, question uids for Quiz. The browser picks the topics the
    learner has started; the server only says what exists.
    """
    loaded = _load()
    topic_of = {
        (t.subject.path, kind): t for kind, found in loaded.items() for t in found
    }
    step = Subject.steplen
    keys: dict[tuple[str, str], list[str]] = {}
    rows = (
        ContentItem.objects.filter(
            status=ItemStatus.PUBLISHED,
            subject__isnull=False,
            kind__in=list(KIND_OF_ITEM),
        )
        .order_by("subject__path", "position", "uid")
        .values_list("subject__path", "kind", "uid", "url_path")
    )
    for path, item_kind, uid, url_path in rows:
        if len(path) // step < TOPIC_DEPTH:
            continue
        kind = KIND_OF_ITEM[item_kind]
        key = url_path.strip("/").rsplit("/", 1)[-1] if kind == PROBLEMS else uid
        keys.setdefault((path[: TOPIC_DEPTH * step], kind), []).append(key)
    return [
        {
            "kind": topic.kind,
            "title": topic.title,
            "url": topic.url(),
            "slugs": keys.get(path_kind, []),
        }
        for path_kind, topic in topic_of.items()
    ]


# ── SEO / breadcrumbs ─────────────────────────────────────────────────────


def trail(kind: str | None = None, topic: Topic | None = None, area=None):
    """``[(label, path)]`` of the *visible* breadcrumb: Practice / Kind / Topic.

    The last entry is the current page. The same list feeds the JSON-LD, so
    markup and screen cannot disagree.
    """
    out = [("Practice", "/practice/")]
    if kind:
        out.append((LABELS[kind], f"/{kind}/"))
    # Quiz is browsed Practice / Quiz / Subject / Topic. ``area``: an Area or Subject.
    owner = area or (topic.area if topic else None)
    if kind == QUIZ and owner is not None:
        out.append((owner.title, f"/{kind}/{owner.slug}/"))
    if topic:
        out.append((topic.title, topic.url()))
    return out


def seo_for(
    kind: str | None = None,
    topic: Topic | None = None,
    page: int = 1,
    area: Area | None = None,
):
    """``(title, description)`` for the home, a grid, a quiz subject or a topic."""
    if kind is None:
        return (
            "Practice Python: problems and quizzes",
            (
                "Practise Python your way: write and run coding problems, or "
                "answer short quiz questions with instant feedback."
            ),
        )
    label = LABELS[kind]
    if area is not None and topic is None:
        return (
            f"{area.title}: Python quiz questions by topic",
            (
                f"{plural(area.count, kind)} across {len(area.topics)} topics in "
                f"{area.title}, with instant feedback and the reason why."
            ),
        )
    if topic is None:
        noun = "coding problems" if kind == PROBLEMS else "quiz questions"
        return (
            f"{label}: Python {noun} by topic",
            (
                f"Pick a topic and practise Python with {noun}, from the "
                "basics to data structures and algorithms."
            ),
        )
    title = f"{topic.title}: {label}"
    if page > 1:
        title += f" (Page {page})"
    desc = (
        topic.subject.description
        or f"{plural(topic.count, kind)} on {topic.title} for Python learners."
    )
    return title, desc


# ── Sitemap ───────────────────────────────────────────────────────────────


def sitemap_entries() -> list[tuple[str, object]]:
    """``[(path, lastmod)]``: the home, both grids, every topic page and page/N."""
    loaded = _load()
    newest = [t.last for found in loaded.values() for t in found if t.last]
    overall = max(newest) if newest else None
    out: list[tuple[str, object]] = [("/practice/", overall)]
    for kind in KINDS:
        found = loaded[kind]
        last = max((t.last for t in found if t.last), default=None)
        out.append((f"/{kind}/", last))
        if kind == QUIZ:
            out.extend((a.url(), a.last) for a in _group_areas(found))
        for topic in found:
            out.extend((topic.url(p), topic.last) for p in range(1, topic.pages + 1))
    return sorted(out, key=lambda e: e[0])


# ── Guard ─────────────────────────────────────────────────────────────────


def check_slugs() -> list[str]:
    """Why the URL space ``/<kind>/<area>/...`` is ambiguous, or ``[]``.

    ``/problems/<slug>/`` (a problem) and ``/problems/<area>/<subject>/`` (a
    topic) share a prefix. They cannot clash by shape, but a problem whose slug
    equals an area slug would make ``/problems/<area>/`` look like both, and
    ``page`` / the legacy landing words are reserved path segments.
    """
    errors: list[str] = []
    areas_by_slug = {s.slug: s for s in Subject.get_root_nodes()}
    errors += [
        f"area slug {slug!r} is reserved in /<kind>/ URLs"
        for slug in sorted(set(areas_by_slug) & RESERVED_AREA_SLUGS)
    ]
    problem_slugs = {
        problem_slug(i): i.uid
        for i in ContentItem.objects.filter(
            status=ItemStatus.PUBLISHED,
            kind="problem",
        ).only("uid", "url_path")
    }
    errors += [
        f"problem {uid!r}: slug equals area slug {slug!r}"
        for slug, uid in sorted(problem_slugs.items())
        if slug in areas_by_slug
    ]
    errors += [
        f"problem {problem_slugs[slug]!r}: slug {slug!r} is reserved"
        for slug in sorted(set(problem_slugs) & RESERVED_AREA_SLUGS)
    ]
    on_area = ContentItem.objects.filter(
        status=ItemStatus.PUBLISHED,
        kind__in=list(KIND_OF_ITEM),
        subject__depth=1,
    ).values_list("uid", flat=True)
    errors += [
        f"item {uid!r} is filed on an area, so it has no topic page"
        for uid in sorted(on_area)
    ]
    return errors
