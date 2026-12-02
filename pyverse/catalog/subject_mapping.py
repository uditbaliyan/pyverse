"""Load, validate and apply ``docs/restructure/subject-mapping.toml``.

The file is the single reviewed source for the subject tree and for which
subject every old topic maps to. Applying it is idempotent and never deletes:
subjects missing from the file are left alone, rows are only pointed at a
subject. Items inherit the subject of their topic (a quiz's questions inherit
the quiz's), so the file maps topics and, only where needed, quizzes.

Format::

    [[subject]]
    path = "dsa"                  # slug path; every parent must be listed first
    title = "Data Structures & Algorithms"
    description = ""              # optional
    icon = ""                     # optional, Lucide name
    order = 20                    # optional, default = position in this file

    [practice_topic]              # PracticeTopicPage; key = url path below the root
    "practice/stack" = "dsa/stack"
    [drill_topic]                 # DrillTopicPage
    [lms_topic]                   # lms.TopicPage
    [quiz]                        # optional per-quiz override, key = quiz uid
    "quiz:some-slug" = "dsa/stack"

An empty value means "undecided" and fails the apply like a missing key does.
The ``lms_topic`` table is optional: when empty, TopicPages are left without a subject.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

from django.core.exceptions import ValidationError
from django.db import transaction

from pyverse.catalog.models import RESERVED_SUBJECT_SLUGS
from pyverse.catalog.models import SUBJECT_SLUG
from pyverse.catalog.models import ItemStatus
from pyverse.catalog.models import Subject

PAGE_SECTIONS = ("practice_topic", "drill_topic", "lms_topic")
_KNOWN = {"subject", "quiz", *PAGE_SECTIONS}


class MappingError(Exception):
    """The file is invalid, or the database has rows it does not cover."""

    def __init__(self, problems: list[str]):
        self.problems = problems
        super().__init__("\n".join(problems))


@dataclass
class Mapping:
    subjects: list[dict] = field(default_factory=list)
    pages: dict[str, dict[str, str]] = field(default_factory=dict)
    quizzes: dict[str, str] = field(default_factory=dict)


def page_key(page) -> str:
    """``practice/stack``: the page's url path below the site's root page.

    Relative to the default Wagtail site's root page, so it does not depend on
    how deep the root sits in the tree (``/home/`` or ``/home/pyverse/``). With
    no site it falls back to dropping the first path segment.
    """
    from wagtail.models import Site  # noqa: PLC0415

    site = (
        Site.objects.filter(is_default_site=True)
        .select_related(
            "root_page",
        )
        .first()
        or Site.objects.select_related("root_page").first()
    )
    path = page.url_path
    if site is not None and path.startswith(site.root_page.url_path):
        return path[len(site.root_page.url_path) :].strip("/")
    return "/".join(path.strip("/").split("/")[1:])


def load_mapping(path: Path) -> Mapping:  # noqa: C901 - one linear validation pass
    data = tomllib.loads(Path(path).read_text(encoding="utf-8"))
    problems: list[str] = []
    problems += [
        f"unknown top-level key: {unknown!r}" for unknown in sorted(set(data) - _KNOWN)
    ]

    subjects: list[dict] = []
    seen: dict[str, dict] = {}
    for index, raw in enumerate(data.get("subject", [])):
        sub_path = (raw.get("path") or "").strip("/")
        entry = {
            "path": sub_path,
            "title": raw.get("title", ""),
            "description": raw.get("description", ""),
            "icon": raw.get("icon", ""),
            "order": raw.get("order", (index + 1) * 10),
        }
        slugs = sub_path.split("/") if sub_path else []
        if not slugs or not entry["title"]:
            problems.append(f"subject #{index + 1}: path and title are required")
            continue
        for slug in slugs:
            if not SUBJECT_SLUG.fullmatch(slug):
                problems.append(f"{sub_path}: bad slug {slug!r}")
            elif slug in RESERVED_SUBJECT_SLUGS:
                problems.append(f"{sub_path}: slug {slug!r} is reserved for URLs")
        if sub_path in seen:
            problems.append(f"{sub_path}: listed twice")
            continue
        parent = "/".join(slugs[:-1])
        if parent and parent not in seen:
            problems.append(f"{sub_path}: parent {parent!r} must be listed before it")
        seen[sub_path] = entry
        subjects.append(entry)

    def check_targets(section: str, table: dict) -> dict[str, str]:
        out = {}
        for key, target in table.items():
            if not isinstance(target, str):
                problems.append(f"[{section}] {key}: value must be a string")
            elif target and target not in seen:
                problems.append(f"[{section}] {key} -> {target!r}: no such subject")
            else:
                out[key] = target
        return out

    pages = {s: check_targets(s, data.get(s, {})) for s in PAGE_SECTIONS}
    quizzes = check_targets("quiz", data.get("quiz", {}))
    if problems:
        raise MappingError(problems)
    return Mapping(subjects=subjects, pages=pages, quizzes=quizzes)


def upsert_subjects(entries: list[dict]) -> dict[str, Subject]:
    """Create or update every listed subject; returns ``slug_path -> Subject``."""
    nodes: dict[str, Subject] = {}
    for entry in entries:
        *parents, slug = entry["path"].split("/")
        parent = nodes["/".join(parents)] if parents else None
        siblings = parent.get_children() if parent else Subject.get_root_nodes()
        node = siblings.filter(slug=slug).first()
        values = {k: entry[k] for k in ("title", "description", "icon", "order")}
        if node is None:
            node = Subject(slug=slug, **values)
            try:
                node.clean()
            except ValidationError as exc:
                raise MappingError([f"{entry['path']}: {exc}"]) from exc
            node = (
                parent.add_child(instance=node)
                if parent
                else Subject.add_root(instance=node)
            )
        elif any(getattr(node, k) != v for k, v in values.items()):
            for k, v in values.items():
                setattr(node, k, v)
            node.save()
        nodes[entry["path"]] = node
    return nodes


def _models():
    from pyverse.coding.models import CodingProblem  # noqa: PLC0415
    from pyverse.drills.models import DrillTopicPage  # noqa: PLC0415
    from pyverse.drills.models import ParsonsProblem  # noqa: PLC0415
    from pyverse.lms.models import TopicPage  # noqa: PLC0415
    from pyverse.quiz.models import Question  # noqa: PLC0415
    from pyverse.quiz.models import Quiz  # noqa: PLC0415
    from pyverse.topics.models import PracticeTopicPage  # noqa: PLC0415

    return {
        "practice_topic": PracticeTopicPage,
        "drill_topic": DrillTopicPage,
        "lms_topic": TopicPage,
        "problem": CodingProblem,
        "puzzle": ParsonsProblem,
        "quiz": Quiz,
        "question": Question,
    }


def _set(queryset, target: Subject) -> int:
    # ``update`` on purpose: no save(), so ``updated_at`` (sitemap lastmod) and
    # page revisions are untouched. Only rows that differ are written.
    return queryset.exclude(subject=target).update(subject=target)


def apply_mapping(  # noqa: C901, PLR0915 - one transaction, one error list
    mapping: Mapping,
    *,
    dry_run: bool = False,
) -> dict:
    """Apply the mapping. Raises ``MappingError`` listing everything unmapped."""
    m = _models()
    problems: list[str] = []
    stale: list[str] = []
    changed: dict[str, int] = {}

    with transaction.atomic():
        nodes = upsert_subjects(mapping.subjects)

        # Topic pages -> subject path (the file decides, not what the row says now).
        topic_path: dict[str, dict[int, str]] = {}
        for section in PAGE_SECTIONS:
            model, table = m[section], mapping.pages[section]
            topic_path[section] = {}
            live_keys = set()
            if section == "lms_topic" and not table:
                continue  # optional: an empty table leaves TopicPage.subject unset
            for page in model.objects.all():
                key = page_key(page)
                live_keys.add(key)
                target = table.get(key)
                if not target:
                    problems.append(f"[{section}] {key}: unmapped")
                else:
                    topic_path[section][page.pk] = target
                    changed[section] = changed.get(section, 0) + _set(
                        model.objects.filter(pk=page.pk),
                        nodes[target],
                    )
            stale += [
                f"[{section}] {k}: no such page in this database"
                for k in table
                if k not in live_keys
            ]

        def finish(label: str, qs_all, resolve):
            """``resolve(row) -> subject path | None``; published rows must resolve."""
            by_target: dict[str, list[int]] = {}
            for row in qs_all:
                target = resolve(row)
                if target is None:
                    if row.status == ItemStatus.PUBLISHED:
                        problems.append(
                            f"[{label}] {row.uid}: no subject (no mapped topic)",
                        )
                    continue
                by_target.setdefault(target, []).append(row.pk)
            for target, pks in by_target.items():
                changed[label] = changed.get(label, 0) + _set(
                    qs_all.model.objects.filter(pk__in=pks),
                    nodes[target],
                )

        finish(
            "problem",
            m["problem"].objects.all(),
            lambda p: topic_path["practice_topic"].get(p.topic_id),
        )
        finish(
            "puzzle",
            m["puzzle"].objects.all(),
            lambda p: topic_path["drill_topic"].get(p.topic_id),
        )

        quiz_path: dict[int, str] = {}

        def quiz_subject(quiz):
            if mapping.quizzes.get(quiz.uid):
                target = mapping.quizzes[quiz.uid]
            else:
                found = {
                    t
                    for t in (
                        topic_path["practice_topic"].get(quiz.topic_id),
                        topic_path["drill_topic"].get(quiz.drill_topic_id),
                    )
                    if t
                }
                if len(found) > 1:
                    problems.append(
                        f"[quiz] {quiz.uid}: practice topic and drill topic map to "
                        f"different subjects {sorted(found)}; add a [quiz] override",
                    )
                    return None
                target = next(iter(found), None)
            if target:
                quiz_path[quiz.pk] = target
            return target

        finish("quiz", m["quiz"].objects.all(), quiz_subject)
        finish(
            "question",
            m["question"].objects.all(),
            lambda q: quiz_path.get(q.quiz_id),
        )
        stale += [
            f"[quiz] {uid}: no such quiz in this database"
            for uid in mapping.quizzes
            if not m["quiz"].objects.filter(uid=uid).exists()
        ]

        if problems:
            raise MappingError(problems)  # rolls the whole transaction back
        if dry_run:
            transaction.set_rollback(True)

    return {"changed": changed, "stale": stale, "subjects": len(nodes)}
