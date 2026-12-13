"""Every build path runs the same prepare sequence (restructure invariant 10).

Reads ``Makefile`` and ``.github/workflows/ci.yml``; never edits them. A build
that migrates but skips ``apply_subject_mapping`` and ``rebuild_content_index``
ships an empty Question Bank and an empty Problems directory.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[3]
STEPS = ("apply_subject_mapping", "rebuild_content_index")


def _prepare_commands() -> list[tuple[str, str]]:
    """``(where, command text)`` for each Makefile PREPARE_DB and each CI step."""
    found = []
    makefile = (REPO / "Makefile").read_text(encoding="utf-8")
    # PREPARE_DB refers to `$(CONTENT_STEPS)`; expand it so the steps it runs
    # are visible to the order check below.
    steps = next(
        (
            line.split("=", 1)[1].strip()
            for line in makefile.splitlines()
            if line.startswith("CONTENT_STEPS")
        ),
        "",
    )
    for n, line in enumerate(makefile.splitlines(), 1):
        if line.startswith("PREPARE_DB"):
            found.append((f"Makefile:{n}", line.replace("$(CONTENT_STEPS)", steps)))
    ci = (REPO / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")
    # A build path is a CI step that runs `manage.py load_content`.
    found.extend(
        (f"ci.yml: {chunk.splitlines()[0]}", chunk)
        for chunk in re.split(r"\n\s*- name: ", ci)[1:]
        if "manage.py load_content" in chunk
    )
    return found


def _missing(text: str) -> list[str]:
    seed_or_migrate = max(text.rfind("seed_drills"), text.rfind("manage.py migrate"))
    out, last = [], seed_or_migrate
    for step in STEPS:
        at = text.find(step, last + 1) if last >= 0 else -1
        if at < 0:
            out.append(step)
        else:
            last = at
    return out


def test_ci_build_paths_run_mapping_and_index():
    ci = [(w, t) for w, t in _prepare_commands() if w.startswith("ci.yml")]
    assert len(ci) >= 2, "expected the build and the e2e step in ci.yml"  # noqa: PLR2004
    bad = {w: _missing(t) for w, t in ci if _missing(t)}
    assert not bad, bad


def test_makefile_prepare_branches_run_mapping_and_index():
    make = [(w, t) for w, t in _prepare_commands() if w.startswith("Makefile")]
    assert len(make) == 2, "expected both PREPARE_DB branches"  # noqa: PLR2004
    bad = {w: _missing(t) for w, t in make if _missing(t)}
    assert not bad, bad
