"""Import Interactive Coding Challenges as notebook challenges.

    manage.py import_icc_notebooks /path/to/interactive-coding-challenges \
        --chapter linked_lists --chapter stacks_queues

Source: https://github.com/donnemartin/interactive-coding-challenges (Apache-2.0).
Per challenge it reads ``*_challenge.ipynb``, ``*_solution.ipynb`` and the
``test_*.py`` file, resolves the notebooks' ``%run ../x/x.py`` helper modules
here (so the browser needs no IPython magics) and writes one JSON file under
``content/notebooks/<chapter>/``. The unit test is copied unchanged.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import markdown
import nh3
from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

CHAPTERS = {
    "arrays_strings": "Arrays & Strings",
    "linked_lists": "Linked Lists",
    "stacks_queues": "Stacks & Queues",
    "graphs_trees": "Trees & Graphs",
    "sorting_searching": "Sorting & Searching",
    "recursion_dynamic": "Recursion & Dynamic Programming",
    "bit_manipulation": "Bit Manipulation",
    "math_probability": "Math & Probability",
    "online_judges": "Online Judges",
}
FIRST = (
    "linked_list",
    "stack",
    "queue_list",
)  # the data structures later challenges build on
NEEDED = ("*challenge.ipynb", "*solution.ipynb", "test_*.py")
REPO = "donnemartin/interactive-coding-challenges"
DEST = Path(__file__).resolve().parents[4] / "content" / "notebooks"


def _src(cell) -> str:
    return "".join(cell["source"])


def _cells(path: Path) -> list[dict]:
    return json.loads(path.read_text(encoding="utf-8"))["cells"]


def _html(text: str) -> str:
    out = nh3.clean(markdown.markdown(text.strip(), extensions=["fenced_code"]))
    out = re.sub(r"<img[^>]*>", "", out)  # upstream images are not ours to ship
    return re.sub(r'<a href="#[^"]*"[^>]*>(.*?)</a>', r"\1", out)  # in-notebook anchors


def _section(cells, head: str) -> str:
    for cell in cells:
        if cell["cell_type"] == "markdown" and _src(cell).lstrip().startswith(
            "## " + head,
        ):
            return _src(cell).split("\n", 1)[1] if "\n" in _src(cell) else ""
    return ""


def _body(cell) -> str | None:
    """Code of a cell; None for magics and comments.

    A helper module the notebook writes to disk counts as code.
    """
    text = _src(cell)
    m = re.match(r"%%writefile\s+(\S+)\n", text)
    if m and not m.group(1).startswith("test_"):
        return text[m.end() :]
    return None if text.startswith(("%", "#")) else text


def _classes(cells) -> list[str]:
    bodies = (_body(c) for c in cells if c["cell_type"] == "code")
    return [b for b in bodies if b and re.search(r"^class ", b, re.MULTILINE)]


def convert(folder: Path, chapter: str, order: int) -> dict:  # noqa: C901
    challenge = _cells(next(folder.glob("*challenge.ipynb")))
    solution = _cells(next(folder.glob("*solution.ipynb")))
    name = folder.name
    title = next(
        re.search(r"## Problem:\s*(.+)", _src(c)).group(1).strip()
        for c in challenge
        if c["cell_type"] == "markdown" and "## Problem:" in _src(c)
    )
    title = re.sub(r"\[(.*?)\]\(.*?\)", r"\1", title)
    modules: list[str] = []
    for cell in challenge:
        if cell["cell_type"] != "code":
            continue
        for m in re.finditer(r"^%run\s+(\S+\.py)", _src(cell), re.MULTILINE):
            text = (folder / m.group(1)).resolve().read_text(encoding="utf-8")
            if text not in modules:
                modules.append(text)
    test_file = folder / f"test_{name}.py"
    if not test_file.exists():
        test_file = next(folder.glob("test_*.py"))
    algorithm, grab = [], False
    for cell in solution:
        if cell["cell_type"] != "markdown":
            continue
        text = _src(cell)
        if text.lstrip().startswith("## Algorithm"):
            grab = True
        elif text.lstrip().startswith(("## Unit Test", "## Code")):
            grab = False
        if grab or "Complexity" in text:
            algorithm.append(text)
    slug = name.replace("_", "-")
    return {
        "chapter": chapter.replace("_", "-"),
        "chapter_title": CHAPTERS[chapter],
        "slug": slug,
        "order": order,
        "name": name.replace("_", " ").title(),
        "title": title,
        "constraints_html": _html(_section(challenge, "Constraints")),
        "cases_html": _html(_section(challenge, "Test Cases")),
        "algorithm_html": _html("\n\n".join(algorithm)),
        "prelude": "\n\n".join(modules)
        or "# (no helper module needed for this challenge)",
        "starter": _classes(challenge)[0],
        "test": test_file.read_text(encoding="utf-8"),
        "solution": "\n\n".join(_classes(solution)),
        "source": {"repo": REPO, "path": f"{chapter}/{name}", "license": "Apache-2.0"},
    }


class Command(BaseCommand):
    help = (
        "Write content/notebooks/<chapter>/<slug>.json from a clone of "
        "interactive-coding-challenges."
    )

    def add_arguments(self, parser):
        parser.add_argument("icc_root", type=Path)
        parser.add_argument(
            "--chapter",
            action="append",
            choices=sorted(CHAPTERS),
            help="repeatable; default: all",
        )
        parser.add_argument("--dest", type=Path, default=DEST)

    def handle(self, *args, icc_root, chapter, dest, **options):
        written = 0
        for key in chapter or sorted(CHAPTERS):
            folders = [
                d
                for d in sorted((icc_root / key).glob("*/"))
                if all(any(d.glob(p)) for p in NEEDED)
            ]
            folders.sort(
                key=lambda d: (
                    d.name not in FIRST,
                    FIRST.index(d.name) if d.name in FIRST else 0,
                    d.name,
                ),
            )
            for order, folder in enumerate(folders, start=1):
                try:
                    item = convert(folder, key, order)
                except (StopIteration, KeyError, AttributeError) as exc:
                    message = f"{folder}: unexpected notebook layout ({exc!r})"
                    raise CommandError(message) from exc
                out = dest / item["chapter"] / f"{item['slug']}.json"
                out.parent.mkdir(parents=True, exist_ok=True)
                out.write_text(
                    json.dumps(item, indent=2, sort_keys=True, ensure_ascii=False)
                    + "\n",
                    encoding="utf-8",
                )
                written += 1
        self.stdout.write(f"wrote {written} notebook challenge(s) under {dest}")
