"""The redirect table: strict loader, generator, routes, export rules, navigation."""

from http import HTTPStatus
from pathlib import Path

import pytest
from django.core.management import call_command
from django.core.management.base import CommandError

from pyverse.catalog import redirects as rd

BASELINE = Path(__file__).parents[3] / "docs" / "restructure" / "baseline"


def rule(src, dst):
    return f'[[redirect]]\nfrom = "{src}"\nto = "{dst}"\n'


def errors_of(text):
    with pytest.raises(rd.RedirectError) as exc:
        rd.parse(text)
    return exc.value.errors


def test_parse_accepts_a_good_table():
    assert rd.parse(rule("/a/", "/b/")) == [rd.Redirect("/a/", "/b/")]


@pytest.mark.parametrize(
    ("text", "needle"),
    [
        (rule("/a/", "/b/") + 'extra = "x"\n', "unknown field"),
        (rule("/a/", "/a/"), "redirects to itself"),
        (rule("/a/", "/b/") + rule("/a/", "/c/"), "duplicate"),
        (rule("/a/", "/b/") + rule("/b/", "/c/"), "chain"),
        (rule("a/", "/b/"), "must look like"),
        (rule("/a", "/b/"), "must look like"),
        (rule("/a/?x=1", "/b/"), "must look like"),
        ('[[redirect]]\nfrom = "/a/"\n', "must look like"),
        ("stray = 1\n", "unknown top-level"),
    ],
)
def test_parse_fails_loudly(text, needle):
    assert any(needle in e for e in errors_of(text))


def test_every_problem_is_reported_not_just_the_first():
    assert len(errors_of(rule("/a/", "/a/") + rule("b/", "/c/"))) == 2  # noqa: PLR2004


def test_committed_table_is_valid_and_matches_the_generator():
    assert rd.load()
    call_command("generate_redirects", "--check")


def test_every_baseline_url_is_unchanged_or_in_the_table():
    urls = (BASELINE / "urls.txt").read_text().split()
    table = rd.table()
    moved = [u for u in urls if u in table]
    assert moved, "no baseline URL is redirected"
    # no baseline URL is the target of another redirect (no chains)
    assert not set(table.values()) & set(table)
    # every move is one of the known shapes, to the one canonical URL
    for old in moved:
        if old.startswith("/drills/parsons/"):  # Parsons drills moved under Practice
            assert table[old] == old.replace("/drills/", "/practice/", 1)
            continue
        if old.startswith("/problems/subject/"):  # retired landing -> topic page
            assert table[old].startswith("/problems/")
            continue
        assert old.startswith("/practice/")
        assert table[old] == f"/problems/{old.strip('/').rsplit('/', 1)[-1]}/"
    # the 5 historical stubs: 4 map directly, 1 is left to its Wagtail row
    stubs = (BASELINE / "redirect-stubs.txt").read_text()
    direct = [
        p
        for p in table
        if p.startswith("/practice/") and p.count("/") > 3 and "/problem/" not in p  # noqa: PLR2004
    ]
    assert len(direct) == 4  # noqa: PLR2004
    assert "practice/syntax/nice-app/" in stubs


def test_generator_check_detects_drift(tmp_path):
    out = tmp_path / "r.toml"
    out.write_text("# stale\n")
    with pytest.raises(CommandError, match="out of date"):
        call_command("generate_redirects", "--check", "--out", str(out))


def test_generator_is_idempotent(tmp_path):
    out = tmp_path / "r.toml"
    call_command("generate_redirects", "--out", str(out))
    first = out.read_bytes()
    call_command("generate_redirects", "--out", str(out))
    assert out.read_bytes() == first == rd.REDIRECTS_FILE.read_bytes()


def test_final_target_applies_the_table_once():
    assert rd.final_target("/practice/problem/two-sum/") == "/problems/two-sum/"
    assert rd.final_target("/problems/two-sum/") == "/problems/two-sum/"
    assert rd.final_target("/somewhere/else/") == "/somewhere/else/"


def test_normalise():
    assert rd.normalise("a/b") == rd.normalise("/a/b/") == "/a/b/"


@pytest.mark.django_db
def test_redirect_routes_answer_301(client):
    for old, new in list(rd.table().items())[:5]:
        response = client.get(old)
        assert response.status_code == HTTPStatus.MOVED_PERMANENTLY
        assert response["Location"] == new


@pytest.mark.django_db
def test_export_rules_flatten_wagtail_rows_through_the_table():
    from wagtail.contrib.redirects.models import Redirect  # noqa: PLC0415
    from wagtail.models import Site  # noqa: PLC0415

    from pyverse.freeze import redirect_rules  # noqa: PLC0415

    site = Site.objects.get(is_default_site=True)
    Redirect.objects.create(
        old_path="/practice/arrays-and-hashing/zzz",
        site=site,
        redirect_link="/practice/problem/two-sum/",
    )
    Redirect.objects.create(
        old_path="/practice/syntax/nice-app",
        site=site,
        redirect_link="/somewhere/",
    )
    rules = redirect_rules()
    assert rules["/practice/arrays-and-hashing/zzz/"] == "/problems/two-sum/"
    assert rules["/practice/syntax/nice-app/"] == "/somewhere/"
    assert rules["/practice/problem/two-sum/"] == "/problems/two-sum/"
    assert not set(rules.values()) & set(rules), "a stub points at a stub"
