# ruff: noqa: INP001
"""Write the restructure baseline URL lists and measure hot-page query counts.

    DJANGO_SETTINGS_MODULE=config.settings.distill \\
    DATABASE_URL=sqlite:///$PWD/build.sqlite3 \\
    uv run python utility/restructure_baseline.py [--out docs/restructure/baseline]

Run it against the database ``make build-site`` just built. Output is sorted, so
two runs on the same database are byte-identical.
"""

import argparse
import re
import sys
from pathlib import Path

import django

ROOT = Path(__file__).resolve().parents[1]
# "/drills/<subject>/<topic>/" has four slashes: a topic page, not a sub-page.
DRILL_TOPIC_URL_SLASHES = 4
sys.path.insert(0, str(ROOT))


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", type=Path, default=ROOT / "docs/restructure/baseline")
    parser.add_argument("--site", type=Path, default=ROOT / "_site")
    args = parser.parse_args()
    django.setup()

    from django.db import connection  # noqa: PLC0415
    from django.test import Client  # noqa: PLC0415
    from django.test.utils import CaptureQueriesContext  # noqa: PLC0415

    from pyverse.freeze import discovered  # noqa: PLC0415
    from pyverse.freeze import legacy_redirect_paths  # noqa: PLC0415

    result = discovered()
    urls = sorted("/" + key for key in result.pages)
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "urls.txt").write_text("\n".join(urls) + "\n", encoding="utf-8")

    sitemap = (args.site / "sitemap.xml").read_text(encoding="utf-8")
    locs = sorted(set(re.findall(r"<loc>(.*?)</loc>", sitemap)))
    (args.out / "sitemap-urls.txt").write_text("\n".join(locs) + "\n", encoding="utf-8")

    legacy = sorted(str(p) for p in legacy_redirect_paths())
    (args.out / "redirect-stubs.txt").write_text(
        "\n".join(legacy) + ("\n" if legacy else ""),
        encoding="utf-8",
    )

    client = Client(SERVER_NAME="testserver")
    probes = {
        "practice hub": "/practice/",
        "drill topic (page 1)": next(
            (
                u
                for u in urls
                if u.startswith("/drills/") and u.count("/") == DRILL_TOPIC_URL_SLASHES
            ),
            "",
        ),
    }
    lines = []
    for label, url in probes.items():
        if not url:
            continue
        with CaptureQueriesContext(connection) as ctx:
            status = client.get(url).status_code
        lines.append(f"{label}\t{url}\t{status}\t{len(ctx)} queries")
    (args.out / "queries.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(  # noqa: T201
        result.summary(),
        f"| {len(urls)} urls, {len(locs)} sitemap, {len(legacy)} stubs",
    )
    print("\n".join(lines))  # noqa: T201


if __name__ == "__main__":
    main()
