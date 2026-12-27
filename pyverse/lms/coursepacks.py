"""Course packs: whole courses written as Markdown, compiled to Wagtail pages.

A *pack* is a directory under ``pyverse/lms/courses/``::

    courses/<course-slug>/
        course.toml          # title, level, summary, what you'll learn, ...
        01-first-lesson.md   # lessons, in reading order (the number sets order)
        02-second-lesson.md

``seed_courses`` turns each pack into ``CoursePage`` + ``LessonPage`` rows. This
module is the pure part: it reads files and produces plain data (no database),
so it is unit-testable and the code samples can be executed by the test suite.

Lesson syntax (a deliberately small Markdown subset)
----------------------------------------------------
Front matter, then body::

    ---
    title: Comprehensions
    minutes: 15
    ---

* Paragraphs, ``## ``/``### `` headings, ``- `` and ``1. `` lists,
  ``**bold**``, ``*italic*``, ``code`` and ``[text](https://url)`` become one
  rich-text block (adjacent text merges).
* ```` ```python ```` is a highlighted **code example**. Add ``file=name.py`` for
  a filename. ``bash``, ``sql``, ``javascript``, ``html``, ``css`` also work.
* Add ``skip`` (```` ```python skip ````) to a plain example the test suite must
  not execute: code that is meant to raise, or needs threads or a network.
* ```` ```python run ```` is a **notebook**: the learner runs it in the browser.
  Consecutive ``run`` blocks (nothing but blank lines between them) become the
  cells of ONE notebook and share a namespace. Every notebook starts from a clean
  namespace in the browser, so it must be self-contained: it cannot use a name
  defined in an earlier notebook. The test suite enforces this.
* ```` ```python exercise ```` is a notebook with starter code. Put the checks
  after a line that is exactly ``# tests``; the next ```` ```python solution ````
  block is the reference answer (shown after a "Solution" callout). The test
  suite runs solution + tests, so every exercise is proven solvable.
* ``::: tip Optional title`` ... ``:::`` is a **callout**
  (``info``, ``tip``, ``warning``, ``danger``, ``note``).
* ```` ```mermaid ```` is a diagram.
"""

# This module exists to raise precise "file:line: what is wrong" errors for authors,
# so descriptive messages at the raise site are deliberate.
# ruff: noqa: EM102, TRY003

from __future__ import annotations

import html
import json
import re
import tomllib
import uuid
from dataclasses import dataclass
from dataclasses import field
from pathlib import Path

COURSES_DIR = Path(__file__).parent / "courses"

CODE_LANGUAGES = {"python", "sql", "javascript", "bash", "html", "css"}
CALLOUT_STYLES = {"info", "tip", "warning", "danger", "note"}
TESTS_MARKER = "# tests"
SOLUTION_INTRO = "<p>Try the exercise first, then compare with this one.</p>"
# code_example.html folds a block with this filename behind "Show solution".
SOLUTION_FILENAME = "solution.py"

DIFFICULTIES = {"beginner", "intermediate", "advanced", "all_levels"}
COURSE_TYPES = {"course", "micro", "workshop"}


class PackError(ValueError):
    """A course pack is malformed. The message names the file and line."""


# ── Data ─────────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Block:
    """One compiled lesson block.

    ``kind`` is one of: ``text`` (``text`` = HTML), ``code`` (a static example),
    ``run`` (a notebook cell), ``exercise`` (a notebook cell with ``# tests``),
    ``solution`` (reference answer for the preceding exercise), ``callout``
    (``style``/``title``/``text``) or ``mermaid``.
    """

    kind: str
    text: str = ""
    language: str = "python"
    filename: str = ""
    style: str = "info"
    title: str = ""
    skip: bool = False  # shown, but never executed by the test suite


@dataclass(frozen=True)
class Lesson:
    slug: str
    title: str
    minutes: int
    blocks: list[Block]
    source: Path

    def stream(self) -> list[dict]:
        return to_stream(self.blocks)


@dataclass(frozen=True)
class CoursePack:
    slug: str
    title: str
    summary: str
    topic: str
    difficulty: str
    language: str
    hours: int
    course_type: str
    order: int
    featured: bool
    learn: list[str]
    prerequisites: list[str]
    lessons: list[Lesson] = field(default_factory=list)
    topic_title: str = ""
    topic_description: str = ""
    topic_icon: str = ""
    topic_color: str = ""

    @property
    def minutes(self) -> int:
        return sum(lesson.minutes for lesson in self.lessons)


# ── Inline + block Markdown → rich-text HTML ─────────────────────────────
_CODE = re.compile(r"`([^`]+)`")
_BOLD = re.compile(r"\*\*(.+?)\*\*")
_ITALIC = re.compile(r"(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])")
_LINK = re.compile(r"\[([^\]]+)\]\((https?://[^)\s]+|/[^)\s]*)\)")
_STASH = "\x00{}\x00"


def inline(text: str) -> str:
    """Escape ``text`` and apply the inline subset. Code spans are protected."""
    stash: list[str] = []

    def keep(match: re.Match[str]) -> str:
        stash.append(f"<code>{html.escape(match.group(1), quote=False)}</code>")
        return _STASH.format(len(stash) - 1)

    text = _CODE.sub(keep, text)
    text = html.escape(text, quote=False)
    text = _LINK.sub(
        lambda m: f'<a href="{html.escape(m.group(2), quote=True)}">{m.group(1)}</a>',
        text,
    )
    text = _BOLD.sub(r"<b>\1</b>", text)
    text = _ITALIC.sub(r"<i>\1</i>", text)
    for i, snippet in enumerate(stash):
        text = text.replace(_STASH.format(i), snippet)
    return text


def rich(md: str) -> str:
    """Block-level Markdown subset → the HTML a Wagtail ``RichTextBlock`` stores."""
    out: list[str] = []
    for raw_chunk in re.split(r"\n\s*\n", md.strip()):
        if not raw_chunk.strip():
            continue
        lines = raw_chunk.strip("\n").splitlines()
        first = lines[0]
        if first.startswith("#### "):
            out.append(f"<h4>{inline(first[5:])}</h4>")
        elif first.startswith("### "):
            out.append(f"<h3>{inline(first[4:])}</h3>")
        elif first.startswith("## "):
            out.append(f"<h2>{inline(first[3:])}</h2>")
        elif all(line.startswith("- ") for line in lines):
            items = "".join(f"<li>{inline(line[2:])}</li>" for line in lines)
            out.append(f"<ul>{items}</ul>")
        elif all(re.match(r"\d+\.\s", line) for line in lines):
            items = "".join(
                f"<li>{inline(re.sub(r'^\d+\.\s+', '', line))}</li>" for line in lines
            )
            out.append(f"<ol>{items}</ol>")
        else:
            out.append(f"<p>{inline(' '.join(s.strip() for s in lines))}</p>")
    return "".join(out)


# ── Lesson parsing ───────────────────────────────────────────────────────
_FENCE = re.compile(r"^```(?P<info>[^`]*)$")
_CALLOUT_OPEN = re.compile(r"^:::\s*(?P<style>\w+)(?:\s+(?P<title>.+?))?\s*$")


def _split_front_matter(raw: str, path: Path) -> tuple[dict[str, str], str, int]:
    """``(front matter, body, line offset of the body)``."""
    lines = raw.splitlines()
    if not lines or lines[0].strip() != "---":
        raise PackError(f"{path}: lesson must start with a '---' front-matter block")
    meta: dict[str, str] = {}
    for n, line in enumerate(lines[1:], start=2):
        if line.strip() == "---":
            return meta, "\n".join(lines[n:]), n
        key, sep, value = line.partition(":")
        if not sep:
            raise PackError(f"{path}:{n}: expected 'key: value', got {line!r}")
        meta[key.strip()] = value.strip().strip("\"'")
    raise PackError(f"{path}: front matter is never closed with '---'")


def _take_until(lines: list[str], i: int, closer: str) -> tuple[list[str], int]:
    """Lines from ``i`` up to (not including) ``closer``; index of the closer.

    Returns ``len(lines)`` as the index when the closer never appears.
    """
    taken: list[str] = []
    while i < len(lines) and lines[i].rstrip() != closer:
        taken.append(lines[i])
        i += 1
    return taken, i


def _callout_block(
    opener: re.Match[str],
    inner: list[str],
    path: Path | str,
    line: int,
) -> Block:
    style = opener["style"]
    if style not in CALLOUT_STYLES:
        raise PackError(
            f"{path}:{line}: unknown callout style {style!r} "
            f"(use one of {sorted(CALLOUT_STYLES)})",
        )
    body_html = rich("\n".join(inner))
    if not body_html:
        raise PackError(f"{path}:{line}: callout is empty")
    return Block("callout", text=body_html, style=style, title=opener["title"] or "")


def parse_blocks(
    body: str,
    path: Path | str = "<lesson>",
    offset: int = 0,
) -> list[Block]:
    """Compile a lesson body into blocks, merging adjacent prose."""
    lines = body.splitlines()
    blocks: list[Block] = []
    prose: list[str] = []

    def flush_prose() -> None:
        html_ = rich("\n".join(prose))
        prose.clear()
        if html_:
            blocks.append(Block("text", text=html_))

    i = 0
    while i < len(lines):
        fence = _FENCE.match(lines[i])
        opener = _CALLOUT_OPEN.match(lines[i])
        line_no = i + offset + 1
        if fence or opener:
            flush_prose()
            closer = "```" if fence else ":::"
            inner, end = _take_until(lines, i + 1, closer)
            if end >= len(lines):
                raise PackError(
                    f"{path}:{line_no}: block is never closed with {closer}",
                )
            if fence:
                code = "\n".join(inner)
                blocks.append(_code_block(fence["info"].split(), code, path, line_no))
            elif opener:
                blocks.append(_callout_block(opener, inner, path, line_no))
            i = end
        else:
            prose.append(lines[i])
        i += 1
    flush_prose()
    return _link_exercises(blocks, path)


_RUN_FLAGS = {"run", "exercise", "solution"}


def _code_block(info: list[str], code: str, path: Path | str, line: int) -> Block:
    if not info:
        raise PackError(f"{path}:{line}: code fence needs a language")
    language, flags = info[0], info[1:]
    code = code.rstrip("\n")
    if not code.strip():
        raise PackError(f"{path}:{line}: empty code block")
    if language == "mermaid":
        return Block("mermaid", text=code)
    if language not in CODE_LANGUAGES:
        raise PackError(f"{path}:{line}: unsupported language {language!r}")
    unknown = [f for f in flags if f not in {*_RUN_FLAGS, "skip"}]
    unknown = [f for f in unknown if not f.startswith("file=")]
    if unknown:
        raise PackError(f"{path}:{line}: unknown fence flag {unknown[0]!r}")
    kinds = [f for f in flags if f in _RUN_FLAGS]
    kind = kinds[0] if kinds else "code"
    skip = "skip" in flags
    filename = next((f[5:] for f in flags if f.startswith("file=")), "")
    if kind != "code" and language != "python":
        raise PackError(f"{path}:{line}: only python blocks can be {kind!r}")
    if skip and kind != "code":
        raise PackError(f"{path}:{line}: 'skip' only applies to plain code examples")
    if kind == "exercise" and TESTS_MARKER not in code.splitlines():
        raise PackError(f"{path}:{line}: an exercise needs a line '{TESTS_MARKER}'")
    return Block(kind, text=code, language=language, filename=filename, skip=skip)


def _link_exercises(blocks: list[Block], path: Path | str) -> list[Block]:
    """Every exercise is followed by its solution, and a solution only follows one."""
    for n, block in enumerate(blocks):
        nxt = blocks[n + 1] if n + 1 < len(blocks) else None
        if block.kind == "exercise" and (nxt is None or nxt.kind != "solution"):
            raise PackError(f"{path}: an exercise must be followed by a solution block")
        if block.kind == "solution" and (n == 0 or blocks[n - 1].kind != "exercise"):
            raise PackError(f"{path}: a solution must directly follow an exercise")
    return blocks


def split_exercise(exercise: Block) -> tuple[str, str]:
    """``(starter code, tests)`` of an exercise block."""
    lines = exercise.text.splitlines()
    at = lines.index(TESTS_MARKER)
    return "\n".join(lines[:at]).rstrip(), "\n".join(lines[at + 1 :]).strip()


def to_stream(blocks: list[Block]) -> list[dict]:
    """Blocks → ``LessonPage.body`` StreamField data (the raw JSON shape)."""
    out: list[dict] = []
    for item in group_runs(blocks):
        if isinstance(item, list):
            out.append(_notebook([block.text for block in item]))
            continue
        block = item
        if block.kind == "text":
            out.append({"type": "text", "value": block.text})
        elif block.kind == "callout":
            out.append(_callout(block.style, block.title, block.text))
        elif block.kind == "mermaid":
            out.append({"type": "mermaid", "value": block.text})
        elif block.kind == "code":
            out.append(_code_example(block.text, block.language, block.filename))
        elif block.kind == "exercise":
            starter, tests = split_exercise(block)
            out.append(_notebook([f"{starter}\n\n{tests}"]))
        elif block.kind == "solution":
            out.append(_callout("tip", "Solution", SOLUTION_INTRO))
            out.append(_code_example(block.text, "python", SOLUTION_FILENAME))
    return out


def group_runs(blocks: list[Block]) -> list[Block | list[Block]]:
    """Merge adjacent ``run`` blocks into one list (one notebook, many cells)."""
    grouped: list[Block | list[Block]] = []
    for block in blocks:
        if block.kind == "run" and grouped and isinstance(grouped[-1], list):
            grouped[-1].append(block)
        elif block.kind == "run":
            grouped.append([block])
        else:
            grouped.append(block)
    return grouped


def _callout(style: str, title: str, body: str) -> dict:
    return {"type": "callout", "value": {"style": style, "title": title, "body": body}}


def _code_example(code: str, language: str, filename: str) -> dict:
    return {
        "type": "code_example",
        "value": {
            "language": language,
            "code": code,
            "filename": filename,
            "show_line_numbers": True,
        },
    }


def _notebook(sources: list[str]) -> dict:
    # ListBlock only reads an item as one when it has an "id"; without it every
    # cell loads as None. Derived from the content, so reseeding is stable.
    cells = [
        {
            "type": "item",
            "id": str(uuid.uuid5(uuid.NAMESPACE_URL, f"{n}:{source}")),
            "value": {"cell_type": "code", "source": source},
        }
        for n, source in enumerate(sources)
    ]
    return {"type": "notebook", "value": {"cells": cells}}


def parse_lesson(path: Path) -> Lesson:
    raw = path.read_text(encoding="utf-8")
    meta, body, offset = _split_front_matter(raw, path)
    for key in ("title", "minutes"):
        if key not in meta:
            raise PackError(f"{path}: front matter is missing '{key}'")
    if not meta["minutes"].isdigit() or int(meta["minutes"]) < 1:
        raise PackError(f"{path}: 'minutes' must be a positive whole number")
    match = re.match(r"^\d+-(?P<slug>[a-z0-9-]+)\.md$", path.name)
    if not match:
        raise PackError(f"{path}: file name must look like '01-some-slug.md'")
    blocks = parse_blocks(body, path, offset)
    if not blocks:
        raise PackError(f"{path}: lesson has no content")
    return Lesson(
        slug=match["slug"],
        title=meta["title"],
        minutes=int(meta["minutes"]),
        blocks=blocks,
        source=path,
    )


# ── Course loading ───────────────────────────────────────────────────────
def load_pack(directory: Path) -> CoursePack:
    toml_path = directory / "course.toml"
    if not toml_path.is_file():
        raise PackError(f"{directory}: missing course.toml")
    data = tomllib.loads(toml_path.read_text(encoding="utf-8"))
    required = ("title", "summary", "topic", "difficulty", "hours", "learn")
    missing = [key for key in required if key not in data]
    if missing:
        raise PackError(f"{toml_path}: missing {', '.join(missing)}")
    if data["difficulty"] not in DIFFICULTIES:
        raise PackError(
            f"{toml_path}: difficulty must be one of {sorted(DIFFICULTIES)}",
        )
    course_type = data.get("course_type", "course")
    if course_type not in COURSE_TYPES:
        raise PackError(
            f"{toml_path}: course_type must be one of {sorted(COURSE_TYPES)}",
        )
    files = sorted(directory.glob("*.md"))
    if not files:
        raise PackError(f"{directory}: no lessons (expected files like 01-intro.md)")
    lessons = [parse_lesson(path) for path in files]
    slugs = [lesson.slug for lesson in lessons]
    if len(set(slugs)) != len(slugs):
        raise PackError(f"{directory}: duplicate lesson slugs")
    topic = data["topic"]
    return CoursePack(
        slug=directory.name,
        title=data["title"],
        summary=data["summary"],
        topic=topic["slug"] if isinstance(topic, dict) else topic,
        difficulty=data["difficulty"],
        language=data.get("language", ""),
        hours=int(data["hours"]),
        course_type=course_type,
        order=int(data.get("order", 0)),
        featured=bool(data.get("featured", False)),
        learn=list(data["learn"]),
        prerequisites=list(data.get("prerequisites", [])),
        lessons=lessons,
        topic_title=topic.get("title", "") if isinstance(topic, dict) else "",
        topic_description=topic.get("description", "")
        if isinstance(topic, dict)
        else "",
        topic_icon=topic.get("icon", "") if isinstance(topic, dict) else "",
        topic_color=topic.get("color", "") if isinstance(topic, dict) else "",
    )


def load_packs(root: Path = COURSES_DIR) -> list[CoursePack]:
    """Every pack under ``root``, ordered by (``order``, slug)."""
    if not root.is_dir():
        return []
    packs = [
        load_pack(d) for d in sorted(root.iterdir()) if (d / "course.toml").is_file()
    ]
    return sorted(packs, key=lambda pack: (pack.order, pack.slug))


def runnable_checks(lesson: Lesson) -> list[tuple[str, str]]:
    """``(label, source)`` pairs the test suite executes for one lesson.

    * Each **notebook** (a group of adjacent ``run`` blocks) runs alone, in a
      clean namespace, as it does in the browser. This is what catches a cell
      that quietly depends on an earlier notebook.
    * Each **exercise** runs as *solution + tests* in a clean namespace, which
      proves it is solvable and that the tests are not vacuous.
    * Static ``python`` examples are not run by the browser, but they must still
      be valid, so they run in order together with the notebooks before them.
      Mark deliberate exceptions ``skip``.
    """
    checks: list[tuple[str, str]] = []
    shared: list[str] = []
    for n, item in enumerate(group_runs(lesson.blocks)):
        if isinstance(item, list):
            source = "\n\n".join(block.text for block in item)
            checks.append((f"{lesson.slug} notebook {n}", source))
            shared.append(source)
        elif item.kind == "code" and item.language == "python" and not item.skip:
            shared.append(item.text)
        elif item.kind == "exercise":
            solution = lesson.blocks[lesson.blocks.index(item) + 1]
            tests = split_exercise(item)[1]
            checks.append(
                (f"{lesson.slug} exercise {n}", f"{solution.text}\n\n{tests}"),
            )
    if shared:
        checks.insert(0, (f"{lesson.slug} examples in order", "\n\n".join(shared)))
    return checks


def dumps_stream(blocks: list[Block]) -> str:
    return json.dumps(to_stream(blocks))
