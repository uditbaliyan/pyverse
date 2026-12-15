"""Write ``catalog/redirects.toml`` from the phase 0 baseline.

Pure file work: no database. Rules, in order:

* ``/practice/problem/<slug>/`` -> ``/problems/<slug>/`` for every baseline URL
  of that shape (the old page is a canonical-only duplicate of the new one);
* every old nested path listed in ``redirect-stubs.txt`` whose slug has such a
  baseline URL -> ``/problems/<slug>/`` directly, so no chain is ever longer
  than one hop. A stub with no matching problem is reported and left to the
  Wagtail redirect row that already serves it.

* ``/drills/parsons/...`` -> ``/practice/parsons/...`` for every baseline URL of
  that shape (the Parsons drills moved under Practice);
* the retired Question Bank and ``/problems/subject/<path>/`` URL space, derived
  from ``content/items`` by ``catalog.legacy_urls`` (see its docstring for the
  old shapes and their new homes).

Every other baseline URL stays a live page (it maps to itself).
``--check`` exits non-zero when the committed file differs from the output.
"""

from __future__ import annotations

import re
from pathlib import Path

from django.core.management.base import BaseCommand
from django.core.management.base import CommandError

from pyverse.catalog import legacy_urls
from pyverse.catalog import redirects as rd

BASELINE = Path("docs/restructure/baseline")
ITEMS = Path("content/items")
_PROBLEM = re.compile(r"^/practice/problem/([a-z0-9-]+)/$")
_STUB = re.compile(r"'path':\s*'([^']+)'")


def build_rules(urls: list[str], stub_paths: list[str], counts=None):
    """Return ``(rules, unmatched stub paths)``.

    ``counts``: per-subject item counts from ``legacy_urls.read_counts``; the
    retired Question Bank space is only redirected when it is given.
    """
    slugs = {m.group(1) for url in urls if (m := _PROBLEM.match(url))}
    rules = [rd.Redirect(f"/practice/problem/{s}/", f"/problems/{s}/") for s in slugs]
    unmatched = []
    for raw in stub_paths:
        old = rd.normalise(raw)
        slug = old.strip("/").rsplit("/", 1)[-1]
        if slug in slugs and not _PROBLEM.match(old):
            rules.append(rd.Redirect(old, f"/problems/{slug}/"))
        elif not _PROBLEM.match(old):
            unmatched.append(old)
    rules += [
        rd.Redirect(url, url.replace("/drills/parsons/", "/practice/parsons/", 1))
        for url in urls
        if url.startswith("/drills/parsons/")
    ]
    if counts:
        rules += [rd.Redirect(*pair) for pair in legacy_urls.legacy_rules(counts)]
    return sorted(rules, key=lambda r: r.source), unmatched


class Command(BaseCommand):
    help = "Generate catalog/redirects.toml from the baseline URL list."

    def add_arguments(self, parser):
        parser.add_argument("--baseline", default=str(BASELINE))
        parser.add_argument("--items", default=str(ITEMS))
        parser.add_argument("--out", default=str(rd.REDIRECTS_FILE))
        parser.add_argument("--check", action="store_true")

    def handle(self, *args, **opts):
        base = Path(opts["baseline"])
        try:
            urls = (base / "urls.txt").read_text(encoding="utf-8").split()
            stubs = _STUB.findall((base / "redirect-stubs.txt").read_text("utf-8"))
        except OSError as exc:
            msg = f"cannot read baseline: {exc}"
            raise CommandError(msg) from exc

        counts = legacy_urls.read_counts(Path(opts["items"]))
        rules, unmatched = build_rules(urls, stubs, counts)
        text = rd.render(rules)
        rd.parse(text)  # the generator never writes a file the loader rejects
        out = Path(opts["out"])
        if opts["check"]:
            if not out.is_file() or out.read_text(encoding="utf-8") != text:
                msg = f"{out} is out of date; run generate_redirects"
                raise CommandError(msg)
            self.stdout.write(f"{out}: up to date ({len(rules)} rules)")
        else:
            out.write_text(text, encoding="utf-8")
            self.stdout.write(f"wrote {len(rules)} rules to {out}")
        for path in unmatched:
            self.stderr.write(f"no matching problem for stub {path}: left to Wagtail")
