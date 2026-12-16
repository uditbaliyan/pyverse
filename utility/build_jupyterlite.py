# ruff: noqa: INP001
"""Build the JupyterLite site served at /notebooks/lab/ (pyverse/static/jupyterlite/).

    uv run python utility/build_jupyterlite.py          # fetch + build (network)
    uv run python utility/build_jupyterlite.py --check  # verify the output, offline
    uv run python utility/build_jupyterlite.py --if-missing  # build only when needed

A real JupyterLab running in the browser on Pyodide, with the 110 challenges of
https://github.com/donnemartin/interactive-coding-challenges (Apache-2.0) in its
file browser as the *unchanged* upstream notebooks, helpers and unit tests.

Like `vendor_assets.py` the output is gitignored and every input is pinned here:

* JupyterLite + its Pyodide kernel (installed on the fly with `uv run --with`)
* Pyodide ``PYODIDE_VERSION`` (sha256 checked), trimmed to what the kernel needs:
  ~20 MB instead of the 390 MB release. Nothing is fetched from a CDN at runtime.
* the upstream notebooks at the commit ``ICC_SHA``.

Anything in ``jupyterlite/overlay/`` is copied over the notebooks, so PyVerse's own
notebooks can sit beside them. Versions are chosen ONLY by the constants below.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
LITE = ROOT / "jupyterlite"  # the JupyterLite "lite dir" (config + staged inputs)
OUT = ROOT / "pyverse" / "static" / "jupyterlite"
CACHE = LITE / ".cache"
NOTEBOOK_JSON = ROOT / "content" / "notebooks"

JUPYTERLITE_CORE = "0.6.4"
PYODIDE_KERNEL = "0.6.1"  # targets Pyodide 0.27.x
JUPYTER_SERVER = "2.21.2"  # JupyterLite uses it only to index the contents folder

PYODIDE_VERSION = "0.27.7"  # MPL-2.0; same version static/vendor/ ships
PYODIDE_URL = (
    "https://github.com/pyodide/pyodide/releases/download/"
    f"{PYODIDE_VERSION}/pyodide-{PYODIDE_VERSION}.tar.bz2"
)
PYODIDE_SHA256 = "08dd7f4fc4710110ea0fe2a7daa95bdf76001e596545267bc16dd760436ea755"
PYODIDE_CORE = (
    "pyodide.js",
    "pyodide.asm.js",
    "pyodide.asm.wasm",
    "python_stdlib.zip",
    "pyodide-lock.json",
)
# What the kernel installs when it starts (ssl, sqlite3, jedi, ipython, micropip)
# plus their dependencies. `comm` is not in Pyodide, so it is bundled below.
PYODIDE_PACKAGES = ("micropip", "ssl", "sqlite3", "jedi", "ipython")

# Pure-Python wheels that are not in Pyodide: bundled so the kernel never has to
# ask PyPI at runtime. name -> (url, sha256)
EXTRA_WHEELS = {
    "comm": (
        "https://files.pythonhosted.org/packages/60/97/891a0971e1e4a8c5d2b20bbe0e524dc04548d2307fee33cdeba148fd4fc7/comm-0.2.3-py3-none-any.whl",
        "c615d91d75f7f04f095b30d1c1711babd43bdc6419c1be9886a85f2f4e489417",
    ),
}

ICC_REPO = "donnemartin/interactive-coding-challenges"
ICC_SHA = "358f2cc60426d5c4c3d7d580910eec9a7b393fa9"
ICC_URL = f"https://codeload.github.com/{ICC_REPO}/tar.gz/{ICC_SHA}"
# Display order of the chapters (same as pyverse/notebooks/data.py).
ICC_CHAPTERS = (
    "arrays_strings",
    "linked_lists",
    "stacks_queues",
    "graphs_trees",
    "sorting_searching",
    "recursion_dynamic",
    "bit_manipulation",
    "math_probability",
    "online_judges",
)
ICC_SKIP = frozenset({"new_int"})  # needs `bitstring`, which Pyodide cannot assume
START_HERE = "Start here.ipynb"
LICENSE_NAME = "LICENSE-interactive-coding-challenges.txt"


# --- pure helpers (unit-tested) -------------------------------------------------


def _key(name: str) -> str:
    return name.lower().replace("_", "-")


def pyodide_closure(lock_packages: dict, roots: tuple[str, ...]) -> list[str]:
    """Lock names needed by ``roots``, dependencies included."""
    by_key = {_key(name): name for name in lock_packages}
    seen: list[str] = []
    todo = [by_key[_key(r)] for r in roots]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.append(name)
        todo.extend(by_key[_key(dep)] for dep in lock_packages[name].get("depends", []))
    return sorted(seen)


def trim_lock(lock: dict, roots: tuple[str, ...]) -> tuple[dict, list[str]]:
    """``lock`` cut down to ``roots`` and what they need, plus the wheel names."""
    keep = pyodide_closure(lock["packages"], roots)
    trimmed = {**lock, "packages": {name: lock["packages"][name] for name in keep}}
    return trimmed, [lock["packages"][name]["file_name"] for name in keep]


def challenge_files(folder: Path) -> tuple[str, str]:
    """``(challenge, solution)`` notebook names of one upstream folder."""
    challenge = next(folder.glob("*challenge.ipynb"))
    solution = next(folder.glob("*solution.ipynb"))
    return challenge.name, solution.name


def start_here_notebook(contents: Path, challenges: list[dict]) -> dict:
    """The index notebook: every challenge by chapter, linking the real files.

    ``challenges``: rows of ``content/notebooks/<chapter>/<slug>.json`` (``chapter``,
    ``chapter_title``, ``order``, ``name``, ``title``, ``source.path``).
    """

    def md(text: str) -> dict:
        return {
            "cell_type": "markdown",
            "metadata": {},
            "source": text.splitlines(keepends=True),
        }

    cells = [
        md(
            "# PyVerse Notebooks\n\n"
            "A real Jupyter environment that runs in your browser: Python is "
            "executed locally (Pyodide), nothing is sent to a server.\n\n"
            "Pick a challenge below. The **challenge** notebook has the problem, "
            "a code cell to fill in and a unit test that fails until you solve it. "
            "The **solution** notebook has the algorithm and a reference "
            "solution; try the challenge first.\n\n"
            "Your edits are saved in this browser only.",
        ),
    ]
    by_chapter: dict[str, list[dict]] = {}
    for row in challenges:
        by_chapter.setdefault(row["source"]["path"].split("/")[0], []).append(row)
    for chapter in ICC_CHAPTERS:
        rows = sorted(by_chapter.get(chapter, []), key=lambda r: r["order"])
        if not rows:
            continue
        lines = [f"## {rows[0]['chapter_title']}\n"]
        for row in rows:
            path = row["source"]["path"]
            challenge, solution = challenge_files(contents / path)
            lines.append(
                f"* **{row['name']}**: {row['title']}  \n"
                f"  [challenge]({path}/{challenge}) · [solution]({path}/{solution})",
            )
        cells.append(md("\n".join(lines)))
    cells.append(
        md(
            "---\n"
            f"Challenges: [{ICC_REPO}](https://github.com/{ICC_REPO}) by Donne "
            f"Martin, Apache-2.0 (see `{LICENSE_NAME}`).",
        ),
    )
    return {
        "cells": cells,
        "metadata": {
            "kernelspec": {
                "display_name": "Python",
                "language": "python",
                "name": "python",
            },
            "language_info": {"name": "python"},
        },
        "nbformat": 4,
        "nbformat_minor": 5,
    }


def notebook_rows() -> list[dict]:
    return [
        json.loads(path.read_text(encoding="utf-8"))
        for path in sorted(NOTEBOOK_JSON.glob("*/*.json"))
    ]


# --- fetching -------------------------------------------------------------------


def _download(url: str, dest: Path, sha256: str | None = None) -> Path:
    if dest.exists() and (sha256 is None or _sha256(dest) == sha256):
        return dest
    dest.parent.mkdir(parents=True, exist_ok=True)
    print(f"fetching {url}")  # noqa: T201
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(url) as resp, tmp.open("wb") as handle:  # noqa: S310
        shutil.copyfileobj(resp, handle)
    if sha256 is not None and _sha256(tmp) != sha256:
        tmp.unlink()
        sys.exit(f"sha256 mismatch for {url}")
    tmp.replace(dest)
    return dest


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


# --- staging --------------------------------------------------------------------


def stage_pyodide() -> None:
    """``jupyterlite/static/pyodide``: the trimmed distribution."""
    dest = LITE / "static" / "pyodide"
    stamp = dest / ".trimmed"
    wanted = f"{PYODIDE_VERSION} {sorted(PYODIDE_PACKAGES)}"
    if stamp.exists() and stamp.read_text() == wanted:
        return
    tarball = _download(
        PYODIDE_URL,
        CACHE / f"pyodide-{PYODIDE_VERSION}.tar.bz2",
        PYODIDE_SHA256,
    )
    shutil.rmtree(dest, ignore_errors=True)
    dest.mkdir(parents=True)
    print("trimming pyodide (two streaming passes over the archive)")  # noqa: T201

    def stream():  # forward-only: seeking back in a .bz2 re-reads it from the start
        return tarfile.open(tarball, "r|bz2")

    lock = None
    with stream() as tar:
        for member in tar:
            if member.name.split("/", 1)[-1] == "pyodide-lock.json":
                lock = json.load(tar.extractfile(member))
                break
    if lock is None:
        sys.exit("pyodide-lock.json not found in the archive")
    trimmed, wheels = trim_lock(lock, PYODIDE_PACKAGES)
    wanted_files = {*PYODIDE_CORE[:-1], *wheels}
    found: set[str] = set()
    with stream() as tar:
        for member in tar:
            name = member.name.split("/", 1)[-1]
            if member.isfile() and name in wanted_files:
                with tar.extractfile(member) as src, (dest / name).open("wb") as out:
                    shutil.copyfileobj(src, out)
                found.add(name)
    if found != wanted_files:
        sys.exit(f"missing from the pyodide archive: {sorted(wanted_files - found)}")
    (dest / "pyodide-lock.json").write_text(json.dumps(trimmed), encoding="utf-8")
    stamp.write_text(wanted)


def stage_wheels() -> None:
    """``jupyterlite/pypi``: wheels the kernel installs that Pyodide does not ship."""
    pypi = LITE / "pypi"
    pypi.mkdir(exist_ok=True)
    for url, sha256 in EXTRA_WHEELS.values():
        _download(url, pypi / url.rsplit("/", 1)[1], sha256)


def stage_contents() -> None:
    """``jupyterlite/files``: upstream chapters (verbatim), index, licence, overlay."""
    tarball = _download(ICC_URL, CACHE / f"icc-{ICC_SHA[:7]}.tar.gz")
    files = LITE / "files"
    shutil.rmtree(files, ignore_errors=True)
    files.mkdir(parents=True)
    with tarfile.open(tarball, "r:gz") as tar:
        top = tar.getnames()[0].split("/")[0]
        wanted = tuple(f"{top}/{chapter}/" for chapter in ICC_CHAPTERS)
        for member in tar:
            parts = member.name.split("/")
            skip = (
                not member.name.startswith(wanted)
                or any(part in ICC_SKIP for part in parts[2:3])
                or "__pycache__" in parts
                or ".ipynb_checkpoints" in parts
            )
            if skip or not member.isfile():
                continue
            target = files / "/".join(parts[1:])
            target.parent.mkdir(parents=True, exist_ok=True)
            with tar.extractfile(member) as src, target.open("wb") as out:
                shutil.copyfileobj(src, out)
        licence = tar.extractfile(f"{top}/LICENSE")
        (files / LICENSE_NAME).write_bytes(licence.read())
    notebook = start_here_notebook(files, notebook_rows())
    (files / START_HERE).write_text(
        json.dumps(notebook, indent=1) + "\n",
        encoding="utf-8",
    )
    overlay = LITE / "overlay"
    if overlay.is_dir():
        shutil.copytree(overlay, files, dirs_exist_ok=True)


# --- build ----------------------------------------------------------------------


def lite_command() -> list[str]:
    return [
        sys.executable,
        "-m",
        "jupyterlite_core",
        "build",
        "--lite-dir",
        str(LITE),
        "--contents",
        str(LITE / "files"),
        "--output-dir",
        str(OUT),
        "--apps",
        "lab",
        "--no-sourcemaps",
    ]


def build() -> None:
    stage_pyodide()
    stage_wheels()
    stage_contents()
    shutil.rmtree(OUT, ignore_errors=True)
    # doit remembers finished tasks here; with the output gone it would skip them.
    for state in LITE.glob(".jupyterlite.doit.db*"):
        state.unlink()
    subprocess.run(lite_command(), cwd=LITE, check=True)  # noqa: S603
    problems = check()
    if problems:
        sys.exit("\n".join(problems))
    print(f"built {OUT.relative_to(ROOT)}")  # noqa: T201


def expected_files() -> list[Path]:
    return [
        OUT / "lab" / "index.html",
        OUT / "jupyter-lite.json",
        OUT / "static" / "pyodide" / "pyodide.js",
        OUT / "static" / "pyodide" / "pyodide.asm.wasm",
        OUT / "static" / "pyodide" / "pyodide-lock.json",
        OUT / "api" / "contents" / "all.json",
        OUT / "files" / START_HERE,
    ]


def check() -> list[str]:
    """Problems with the built site; empty when it is complete. No network."""
    problems = [
        f"missing or empty: jupyterlite/{p.relative_to(OUT)}"
        for p in expected_files()
        if not p.is_file() or p.stat().st_size == 0
    ]
    if problems:
        return problems
    config = json.loads((OUT / "jupyter-lite.json").read_text(encoding="utf-8"))
    settings = config["jupyter-config-data"].get("litePluginSettings", {})
    kernel = settings.get("@jupyterlite/pyodide-kernel-extension:kernel", {})
    if not str(kernel.get("pyodideUrl", "")).startswith("./"):
        problems.append("the kernel does not use the bundled Pyodide (CDN fallback)")
    if not kernel.get("disablePyPIFallback"):
        problems.append("the kernel may fetch from PyPI at runtime")
    return problems


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--check",
        action="store_true",
        help="verify the output, offline",
    )
    parser.add_argument(
        "--if-missing",
        action="store_true",
        help="build only when the output is missing or incomplete",
    )
    args = parser.parse_args()
    if args.check:
        problems = check()
        if problems:
            sys.exit(
                "\n".join(problems)
                + "\nRun: uv run python utility/build_jupyterlite.py",
            )
        print("jupyterlite output is complete")  # noqa: T201
        return
    if args.if_missing and not check():
        print("jupyterlite output is up to date")  # noqa: T201
        return
    try:
        import jupyterlite_core  # noqa: F401, PLC0415
    except ImportError:
        if os.environ.get("PYVERSE_JUPYTERLITE_INNER"):
            raise
        uv = shutil.which("uv")
        if uv is None:
            sys.exit("jupyterlite-core is not installed and uv was not found")
        env = {**os.environ, "PYVERSE_JUPYTERLITE_INNER": "1"}
        sys.exit(
            subprocess.run(  # noqa: S603
                [
                    uv,
                    "run",
                    "--no-project",
                    "--with",
                    f"jupyterlite-core=={JUPYTERLITE_CORE}",
                    "--with",
                    f"jupyterlite-pyodide-kernel=={PYODIDE_KERNEL}",
                    "--with",
                    f"jupyter-server=={JUPYTER_SERVER}",
                    "python",
                    __file__,
                ],
                env=env,
                check=False,
            ).returncode,
        )
    build()


if __name__ == "__main__":
    main()
