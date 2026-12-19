#!/usr/bin/env python3
"""Cloudflare Pages budget check for the frozen site.

    python utility/site_stats.py _site                 # report
    python utility/site_stats.py _site --max-files 18000 --max-mb 200   # CI gate

Counts every file (that is what Cloudflare limits, not just .html), sizes raw and
gzip-estimated, and breaks both down by top-level path so you can see what to cut.
"""
from __future__ import annotations

import argparse
import gzip
import sys
from collections import Counter
from pathlib import Path

CF_FREE_FILES = 20_000      # Pages Free plan, files per site
CF_FILE_BYTES = 25 * 2**20  # 25 MiB per file


def bucket(rel: Path, depth: int) -> str:
    parts = rel.parts[:-1][:depth]
    return "/" + "/".join(parts) if parts else "/"


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("root", type=Path)
    ap.add_argument("--depth", type=int, default=2, help="path depth for the breakdown")
    ap.add_argument("--top", type=int, default=12)
    ap.add_argument("--max-files", type=int, default=CF_FREE_FILES)
    ap.add_argument("--max-mb", type=float, default=0, help="fail if total raw MB exceeds (0 = off)")
    a = ap.parse_args()

    files = [p for p in a.root.rglob("*") if p.is_file()]
    if not files:
        print(f"no files under {a.root}", file=sys.stderr)
        return 2

    n_by, raw_by, gz_by = Counter(), Counter(), Counter()
    raw_total = gz_total = 0
    html = 0
    sized = []
    for p in files:
        data = p.read_bytes()
        raw = len(data)
        gz = len(gzip.compress(data, 6)) if p.suffix in {".html", ".js", ".css", ".json", ".xml", ".svg", ".txt"} else raw
        b = bucket(p.relative_to(a.root), a.depth)
        n_by[b] += 1; raw_by[b] += raw; gz_by[b] += gz
        raw_total += raw; gz_total += gz
        html += p.suffix == ".html"
        sized.append((raw, p))

    mb = lambda x: f"{x / 2**20:8.2f} MB"
    print(f"files  {len(files):>7}  (html pages {html})   limit {a.max_files} (CF Free {CF_FREE_FILES})")
    print(f"raw    {mb(raw_total)}   gzip~ {mb(gz_total)}\n")
    print(f"{'path':32}{'files':>8}{'raw':>13}{'gzip~':>13}")
    for b, _ in sorted(raw_by.items(), key=lambda kv: -kv[1])[: a.top]:
        print(f"{b:32}{n_by[b]:>8}{mb(raw_by[b]):>13}{mb(gz_by[b]):>13}")
    print("\nlargest files")
    for raw, p in sorted(sized, reverse=True)[:5]:
        print(f"  {raw / 1024:9.1f} KB  {p.relative_to(a.root)}")

    bad = []
    if len(files) > a.max_files: bad.append(f"{len(files)} files > {a.max_files}")
    if a.max_mb and raw_total / 2**20 > a.max_mb: bad.append(f"{raw_total / 2**20:.1f} MB > {a.max_mb} MB")
    if big := [p for r, p in sized if r > CF_FILE_BYTES]: bad.append(f"{len(big)} file(s) over 25 MiB: {big[0]}")
    for m in bad: print("FAIL:", m, file=sys.stderr)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
