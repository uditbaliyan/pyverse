#!/usr/bin/env python3
"""Stopgap: drop path prefixes (e.g. the quiz) from a frozen _site and its sitemap.

    python utility/prune_site.py _site --drop practice/quiz --drop practice/quiz/

Proper fix is excluding the prefix in pyverse/seo.py's "what is live" enumeration so
export and sitemap agree; until then run this after distill. Also hide the links
(Practice home Quiz card) or they will 404.
"""
from __future__ import annotations

import argparse
import re
import shutil
from pathlib import Path


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--drop", action="append", required=True, help="path prefix under root, no leading slash")
    a = ap.parse_args()

    prefixes = [d.strip("/") for d in a.drop]
    removed = 0
    for d in prefixes:
        t = a.root / d
        if t.is_dir():
            removed += sum(1 for p in t.rglob("*") if p.is_file())
            shutil.rmtree(t)
    sm = a.root / "sitemap.xml"
    dropped = 0
    if sm.exists():
        xml = sm.read_text(encoding="utf-8")
        def keep(m: re.Match) -> str:
            nonlocal dropped
            loc = re.search(r"<loc>https?://[^/]+/(.*?)</loc>", m.group(0))
            path = (loc.group(1) if loc else "").strip("/")
            if any(path == d or path.startswith(d + "/") for d in prefixes):
                dropped += 1
                return ""
            return m.group(0)
        sm.write_text(re.sub(r"<url>.*?</url>\s*", keep, xml, flags=re.S), encoding="utf-8")
    print(f"removed {removed} files, {dropped} sitemap urls")


if __name__ == "__main__":
    main()
