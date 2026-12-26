"""Per-library playground configuration: ``playground/library_configs/<slug>.toml``.

    title = "Python"
    description = "Short text shown under the heading."
    packages = []                    # Pyodide packages to load at start
    preload = ["math"]               # modules imported at start
    examples = [{ title = "Hello", code = "print('hi')" }]
    datasets = [{ path = "data/x.csv", content = "a,b\\n1,2\\n" }]   # synthetic only

The file name is the library's slug (``/playground/<slug>/``). Validation is
strict and loud like ``catalog.sheets``: an unknown field, a missing title, a
duplicate example title, a bad path, or a package that has not been enabled
raises ``LibraryError`` listing every problem, so a bad file fails the build.

``ENABLED_PACKAGES`` is the approval gate. The vendored Pyodide ships the
stdlib only (no wheels), so a page whose library lists packages loads Pyodide
(and the wheels) from the pinned jsDelivr build instead: ``PYODIDE_CDN_URL``.
Only those pages talk to a third-party host; Core Python stays fully vendored.
To self-host later, vendor the wheels and point ``views.pyodide_src`` back.
"""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass
from pathlib import Path

from pyverse.playground import games
from pyverse.playground import visualizers

LIBRARIES_DIR = Path(__file__).parent / "library_configs"
ENABLED_PACKAGES: frozenset[str] = frozenset({"numpy", "pandas", "sqlite3"})
#: Same version as the vendored core (``vendor/pyodide/0.27.7/``).
PYODIDE_CDN_URL = "https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js"
MAX_EXAMPLE_CHARS = 4000
MAX_DATASET_CHARS = 250_000

_SLUG = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
_MODULE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*(?:\.[A-Za-z_][A-Za-z0-9_]*)*$")
_DATA_PATH = re.compile(
    r"^[A-Za-z0-9_][A-Za-z0-9_.-]*(?:/[A-Za-z0-9_][A-Za-z0-9_.-]*)*$",
)
_FIELDS = {
    "title",
    "description",
    "packages",
    "preload",
    "examples",
    "datasets",
    "language",
    "challenges",
}
_CHALLENGE_FIELDS = {
    "id",
    "title",
    "difficulty",
    "prompt",
    "solution",
    "ordered",
    "leetcode",
    "hidden",
    "category",
    "explanation",
    "check",
}
_EXAMPLE_FIELDS = {"title", "code"}
_DATASET_FIELDS = {"path", "content"}


class LibraryError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


@dataclass(frozen=True)
class Example:
    title: str
    code: str


@dataclass(frozen=True)
class Dataset:
    path: str
    content: str


@dataclass(frozen=True)
class Library:
    slug: str
    title: str
    description: str
    packages: tuple[str, ...]
    preload: tuple[str, ...]
    examples: tuple[Example, ...]
    datasets: tuple[Dataset, ...]

    language: str = "python"
    challenges: tuple[dict, ...] = ()

    @property
    def path(self) -> str:
        return f"/playground/{self.slug}/"

    @property
    def needs_cdn(self) -> bool:
        """Packages are wheels the vendored runtime does not ship."""
        return bool(self.packages)


def _str_list(name: str, field: str, value, errors: list[str]) -> list[str]:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        errors.append(f"{name}: {field} must be a list of strings")
        return []
    return value


def _tables(name: str, field: str, value, allowed: set[str], errors: list[str]):
    if not isinstance(value, list) or not all(isinstance(v, dict) for v in value):
        errors.append(f"{name}: {field} must be an array of tables")
        return []
    for row in value:
        errors.extend(
            f"{name}: unknown field {extra!r} in {field}"
            for extra in sorted(set(row) - allowed)
        )
    return value


def _examples(name: str, raw, errors: list[str]) -> list[Example]:
    out, seen = [], set()
    for row in _tables(name, "examples", raw, _EXAMPLE_FIELDS, errors):
        title, code = row.get("title"), row.get("code")
        if not isinstance(title, str) or not title.strip():
            errors.append(f"{name}: every example needs a title")
            continue
        if title in seen:
            errors.append(f"{name}: duplicate example title {title!r}")
        seen.add(title)
        if not isinstance(code, str) or not code.strip():
            errors.append(f"{name}: example {title!r} needs code")
        elif len(code) > MAX_EXAMPLE_CHARS:
            errors.append(
                f"{name}: example {title!r} is over {MAX_EXAMPLE_CHARS} chars",
            )
        else:
            out.append(Example(title, code))
    if not raw:
        errors.append(f"{name}: at least one example is required")
    return out


def _datasets(name: str, raw, errors: list[str]) -> list[Dataset]:
    out, seen, total = [], set(), 0
    for row in _tables(name, "datasets", raw, _DATASET_FIELDS, errors):
        path, content = row.get("path"), row.get("content")
        if not isinstance(path, str) or not _DATA_PATH.match(path) or ".." in path:
            errors.append(f"{name}: dataset path {path!r} must be a safe relative path")
            continue
        if path in seen:
            errors.append(f"{name}: duplicate dataset path {path!r}")
        seen.add(path)
        if not isinstance(content, str):
            errors.append(f"{name}: dataset {path!r} needs string content")
            continue
        total += len(content)
        out.append(Dataset(path, content))
    if total > MAX_DATASET_CHARS:
        errors.append(f"{name}: datasets are over {MAX_DATASET_CHARS} chars in total")
    return out


def _parse(path: Path, errors: list[str]) -> Library | None:
    name = path.name
    try:
        data = tomllib.loads(path.read_text(encoding="utf-8"))
    except tomllib.TOMLDecodeError as exc:
        errors.append(f"{name}: invalid TOML ({exc})")
        return None
    start = len(errors)
    errors.extend(f"{name}: unknown field {x!r}" for x in sorted(set(data) - _FIELDS))
    title = data.get("title")
    if not isinstance(title, str) or not title.strip():
        errors.append(f"{name}: title is required")
    description = data.get("description", "")
    if not isinstance(description, str):
        errors.append(f"{name}: description must be a string")
    packages = _str_list(name, "packages", data.get("packages", []), errors)
    errors.extend(
        f"{name}: package {p!r} is not enabled "
        "(wheels are not vendored; needs owner approval)"
        for p in packages
        if p not in ENABLED_PACKAGES
    )
    preload = _str_list(name, "preload", data.get("preload", []), errors)
    errors.extend(
        f"{name}: preload {m!r} is not a module name"
        for m in preload
        if not _MODULE.match(m)
    )
    examples = _examples(name, data.get("examples", []), errors)
    raw_datasets = list(data.get("datasets", []))
    # Large data is beside the config: ``<slug>.<name>.sql`` is dataset ``<name>.sql``.
    raw_datasets += [
        {"path": f.name.split(".", 1)[1], "content": f.read_text(encoding="utf-8")}
        for f in sorted(path.parent.glob(f"{path.stem}.*.sql"))
    ]
    datasets = _datasets(name, raw_datasets, errors)
    language = data.get("language", "python")
    if language not in {"python", "sql", "aql"}:
        errors.append(f"{name}: language must be python, sql or aql")
    raw_challenges = data.get("challenges", [])
    # Or one file per challenge: ``challenges/<slug>/*.toml``, in file name order.
    for file in sorted((path.parent.parent / "challenges" / path.stem).glob("*.toml")):
        try:
            row = tomllib.loads(file.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as exc:
            errors.append(f"{file.name}: invalid TOML ({exc})")
        else:
            raw_challenges = [*raw_challenges, row]
    challenges = _tables(
        name,
        "challenges",
        raw_challenges,
        _CHALLENGE_FIELDS,
        errors,
    )
    required = _CHALLENGE_FIELDS - {
        "ordered",
        "leetcode",
        "hidden",
        "category",
        "explanation",
        "check",
    }
    errors.extend(
        f"{name}: every challenge needs {', '.join(sorted(required))}"
        for c in challenges
        if not required <= set(c)
    )
    if len(errors) > start:
        return None
    return Library(
        slug=path.stem,
        title=title,
        description=description,
        packages=tuple(packages),
        preload=tuple(preload),
        examples=tuple(examples),
        datasets=tuple(datasets),
        language=language,
        challenges=tuple(challenges),
    )


def load_libraries(directory: Path | None = None) -> list[Library]:
    """Every library, sorted by title. Raises ``LibraryError`` listing all problems."""
    directory = LIBRARIES_DIR if directory is None else directory
    errors: list[str] = []
    libraries: list[Library] = []
    for path in sorted(directory.glob("*.toml")) if directory.is_dir() else []:
        if not _SLUG.match(path.stem):
            errors.append(f"{path.name}: file name is not a usable slug")
            continue
        library = _parse(path, errors)
        if library is not None:
            libraries.append(library)
    if errors:
        raise LibraryError(errors)
    return sorted(libraries, key=lambda x: (x.title.lower(), x.slug))


def get_library(slug: str) -> Library | None:
    return next((x for x in load_libraries() if x.slug == slug), None)


@dataclass(frozen=True)
class EmbeddedTool:
    """A third-party in-browser tool shown inside our page (no runtime of ours)."""

    slug: str
    title: str
    description: str
    kind: str
    src: str  # the iframe address, also offered as "open in a new tab"

    @property
    def path(self) -> str:
        return f"/playground/{self.slug}/"


#: Tools embedded as-is. JupyterLite is the real JupyterLab running in the browser
#: (WebAssembly, no server). Add another entry and it gets a card, a page, a sitemap
#: entry and a freeze seed. Check that the host allows framing before adding one.
EMBEDDED_TOOLS: tuple[EmbeddedTool, ...] = (
    EmbeddedTool(
        slug="jupyterlite",
        title="JupyterLite",
        description=(
            "The full JupyterLab notebook, running entirely in your browser. "
            "No install, no server, nothing saved to an account."
        ),
        kind="Notebook",
        src="https://jupyterlite.github.io/demo/lab/index.html",
    ),
)


def get_tool(slug: str) -> EmbeddedTool | None:
    return next((t for t in EMBEDDED_TOOLS if t.slug == slug), None)


def sitemap_entries() -> list[tuple[str, None]]:
    """``(path, lastmod)``: the hub, every library and every embedded tool.

    No lastmod: the files carry no real date.
    """
    paths = ["/playground/"]
    paths += [library.path for library in load_libraries()]
    paths.append("/practice/sql/")
    paths += visualizers.paths()
    paths += games.paths()
    from pyverse.playground import collections  # noqa: PLC0415 (it imports this)

    paths += collections.paths()
    sqlite = get_library("sqlite")
    paths += [f"/practice/sql/{c['id']}/" for c in sqlite.challenges]
    paths += [tool.path for tool in EMBEDDED_TOOLS]
    return [(path, None) for path in paths]
