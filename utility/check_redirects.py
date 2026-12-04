# ruff: noqa: INP001
"""Check a frozen site's redirects against the redirect table and the baseline.

    python utility/check_redirects.py _site [--baseline <urls.txt>]

Fails when:
* a baseline URL is neither an exported page nor an old URL with a redirect stub;
* a table rule has no stub, or the stub does not point at the rule's target;
* a rule's target is not an exported page, or is itself redirected (a chain);
* `_redirects` lacks a 301 line for a rule.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from pyverse.catalog import redirects

REFRESH = re.compile(
    r"""http-equiv=["']refresh["'][^>]*content=["']\d+;\s*url=([^"']+)""",
    re.I,
)


def page_file(site: Path, url: str) -> Path:
    return site / url.strip("/") / "index.html"


def stub_target(site: Path, url: str) -> str | None:
    """Where the stub for ``url`` sends the visitor, as an absolute '/a/b/' path."""
    file = page_file(site, url)
    if not file.is_file():
        return None
    found = REFRESH.search(file.read_text(encoding="utf-8"))
    if not found:
        return None
    target = found.group(1)
    if not target.startswith("/"):  # relativized export: resolve from the stub's dir
        target = posixpath.normpath(posixpath.join(url, target))
    return redirects.normalise(target.split("#")[0].removesuffix("index.html"))


def check(site: Path, baseline: Path | None) -> list[str]:
    errors: list[str] = []
    rules = redirects.table()
    sources = set(rules)
    for old, new in sorted(rules.items()):
        got = stub_target(site, old)
        if got is None:
            errors.append(f"{old}: no redirect stub in the export")
        elif got != new:
            errors.append(f"{old}: stub points at {got}, table says {new}")
        target_file = page_file(site, new)
        if not target_file.is_file():
            errors.append(f"{old} -> {new}: target is not an exported page")
        elif stub_target(site, new) is not None:
            errors.append(f"{old} -> {new}: target is itself a redirect stub")
        if new in sources:
            errors.append(f"{old} -> {new}: chain")

    rules_file = site / "_redirects"
    text = rules_file.read_text(encoding="utf-8") if rules_file.is_file() else ""
    lines = {tuple(line.split()[:2]) for line in text.splitlines() if line.strip()}
    errors.extend(
        f"{old}: missing from _redirects"
        for old, new in sorted(rules.items())
        if (old, new) not in lines
    )
    chained = {a for a, b in lines if b in {x for x, _ in lines}}
    errors.extend(
        f"_redirects: {a} points at a redirected path" for a in sorted(chained)
    )

    if baseline is not None:
        urls = baseline.read_text(encoding="utf-8").split()
        errors.extend(
            f"baseline URL {url} is neither a page nor redirected"
            for url in urls
            if url not in sources and not page_file(site, url).is_file()
        )
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("site", type=Path)
    parser.add_argument("--baseline", type=Path)
    args = parser.parse_args()
    errors = check(args.site, args.baseline)
    for error in errors:
        print(f"check_redirects: {error}")  # noqa: T201
    if errors:
        return 1
    print(f"check_redirects: {len(redirects.table())} rules ok")  # noqa: T201
    return 0


if __name__ == "__main__":
    sys.exit(main())
