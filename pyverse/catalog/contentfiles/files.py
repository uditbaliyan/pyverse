"""Read and validate ``content/items/**`` and ``content/vocab/*``. No database.

``load_tree`` returns every problem it finds in one pass (``Tree.errors``);
callers decide whether that fails a build. The subject set comes from
``docs/restructure/subject-mapping.toml``, the reviewed source of the tree.
"""

from __future__ import annotations

import tomllib
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

from pyverse.catalog.contentfiles import pointers
from pyverse.catalog.contentfiles import schema
from pyverse.catalog.contentfiles import vocab

CONTENT_ROOT = Path(__file__).resolve().parents[3] / "content"
MAPPING_FILE = (
    Path(__file__).resolve().parents[3] / "docs/restructure/subject-mapping.toml"
)


@dataclass
class Tree:
    items: list = field(default_factory=list)  # [(kind, obj, Path)]
    vocab: dict = field(default_factory=dict)
    errors: list[str] = field(default_factory=list)

    def of_kind(self, kind: str) -> list:
        return [obj for k, obj, _ in self.items if k == kind]


def subject_paths(mapping_file: Path = MAPPING_FILE) -> set[str]:
    from pyverse.catalog.subject_mapping import load_mapping  # noqa: PLC0415

    return {s["path"] for s in load_mapping(mapping_file).subjects}


def load_tree(root: Path = CONTENT_ROOT, subjects: set[str] | None = None) -> Tree:
    subjects = subject_paths() if subjects is None else subjects
    tree = Tree()
    errors = tree.errors
    tree.vocab = vocab.load_all(root / "vocab", errors)
    scope = _Scope(subjects, tree, {})
    for kind, dirname in schema.DIRECTORIES.items():
        folder = root / "items" / dirname
        for path in sorted(folder.glob("*.toml")) if folder.is_dir() else []:
            where = f"{dirname}/{path.name}"
            try:
                data = tomllib.loads(path.read_text(encoding="utf-8"))
            except tomllib.TOMLDecodeError as exc:
                errors.append(f"{where}: invalid TOML ({exc})")
                continue
            obj = schema.build(schema.KINDS[kind], data, where, errors)
            if obj is None:
                continue
            tree.items.append((kind, obj, path))
            _check(kind, obj, path, where, scope)
    return tree


def _claim(uid: str, where: str, seen: dict[str, str], errors: list[str]) -> None:
    if uid in seen:
        errors.append(f"{where}: duplicate uid {uid!r} (also in {seen[uid]})")
    seen[uid] = where


@dataclass
class _Scope:
    subjects: set[str]
    tree: Tree
    seen: dict[str, str]


def _check(kind, obj, path, where, scope: _Scope):
    tree, subjects, seen = scope.tree, scope.subjects, scope.seen
    errors = tree.errors
    errors.extend(schema.uid_errors(kind, obj, where))
    if path.stem != obj.slug:
        errors.append(f"{where}: file name must be {obj.slug}.toml")
    _claim(obj.uid, where, seen, errors)
    if obj.subject not in subjects:
        errors.append(f"{where}: unknown subject {obj.subject!r}")
    for fname in ("companies", "patterns", "techniques"):
        if hasattr(obj, fname):
            _check_terms(obj, fname, where, tree)
    if kind == "quiz":
        from pyverse.quiz.models import Quiz  # noqa: PLC0415

        limit = Quiz._meta.get_field("slug").max_length  # noqa: SLF001
        if len(obj.slug) > limit:
            errors.append(f"{where}: slug is {len(obj.slug)} characters; the limit is {limit}")
        for q in obj.questions:
            _check_question(obj, q, where, scope)
    if kind == "problem" and not obj.test_cases:
        errors.append(f"{where}: a problem needs at least one test case")


_AXIS = {"companies": "company", "patterns": "pattern", "techniques": "technique"}


def _check_terms(obj, fname, where, tree) -> None:
    known = tree.vocab.get(_AXIS[fname], {})
    for name in getattr(obj, fname):
        if name not in known:
            tree.errors.append(f"{where}: unknown {_AXIS[fname]} term {name!r}")


def _unanswerable(q) -> list[str]:
    """Problems that make a question impossible to answer from what is stored."""
    out = []
    if pointers.has_blank_choice(q.choices):
        out.append(pointers.BLANK_MESSAGE)
    if pointers.is_pointer_only(q.text):
        out.append(pointers.MESSAGE)
    return out


def _check_question(quiz, q, where, scope: _Scope) -> None:
    tree, subjects, seen = scope.tree, scope.subjects, scope.seen
    errors = tree.errors
    label = f"{where} question {q.uid}"
    _claim(q.uid, label, seen, errors)
    if not q.uid.startswith(f"mcq:{quiz.slug}-"):
        errors.append(f"{label}: uid must start with 'mcq:{quiz.slug}-'")
    if q.subject and q.subject not in subjects:
        errors.append(f"{label}: unknown subject {q.subject!r}")
    errors.extend(f"{label}: {msg}" for msg in _unanswerable(q))
    if q.type == "true_false":
        if q.correct_bool is None:
            errors.append(f"{label}: a true/false question needs correct_bool")
        if q.choices:
            errors.append(f"{label}: a true/false question has no choices")
    else:
        if q.correct_bool is not None:
            errors.append(f"{label}: correct_bool is only for true/false questions")
        if len(q.choices) < 2:  # noqa: PLR2004
            errors.append(f"{label}: needs at least two choices")
        if not any(c.is_correct for c in q.choices):
            errors.append(f"{label}: no correct choice")
