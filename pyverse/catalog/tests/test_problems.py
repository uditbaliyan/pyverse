"""Problems directory, canonical problem URLs, landing pages and sheets (phase 4)."""

import json
import re
from http import HTTPStatus

import pytest
from django.core.management import call_command
from django.db import connection
from django.test.utils import CaptureQueriesContext
from wagtail.models import Site

from pyverse.catalog import problems as pb
from pyverse.catalog import sheets as sheets_mod
from pyverse.catalog.models import ContentItem
from pyverse.catalog.models import Subject
from pyverse.coding.models import CodingProblem
from pyverse.topics.models import PracticeHubPage
from pyverse.topics.models import PracticeTopicPage

pytestmark = pytest.mark.django_db

QUERY_CEILING = 40  # the old practice hub costs 1151
BYTES_PER_PROBLEM = 130
PROBLEMS = 3
SLACK = 20  # a longer number in the intro sentence

COMMITTED_SHEETS_DIR = sheets_mod.SHEETS_DIR  # before the autouse fixture redirects it


def status(client, url):
    return client.get(url).status_code


def canon(html):
    href = re.search(r'rel="canonical" href="([^"]*)"', html).group(1)
    return re.sub(r"^(?:https?:)?//[^/]+", "", href)


def make_problem(slug, subject, difficulty="easy", patterns=(), techniques=()):
    p = CodingProblem.objects.create(
        title=slug.replace("-", " ").title(),
        slug=slug,
        difficulty=difficulty,
        subject=subject,
    )
    if patterns:
        p.patterns.add(*patterns)
    if techniques:
        p.techniques.add(*techniques)
    return p


@pytest.fixture
def world():
    root = Site.objects.get(is_default_site=True).root_page
    hub = root.add_child(instance=PracticeHubPage(title="Practice", slug="practice"))
    topic = hub.add_child(instance=PracticeTopicPage(title="Stack", slug="stack"))
    area = Subject.add_root(title="DSA", slug="dsa", order=1)
    stack = area.add_child(title="Stack", slug="stack", order=1)
    sorting = area.add_child(title="Sorting", slug="sorting", order=2)
    two_sum = make_problem("two-sum", stack, "easy", ["Hash Map"], ["enumerate"])
    CodingProblem.objects.filter(pk=two_sum.pk).update(topic=topic)
    make_problem("valid-parens", stack, "medium", ["Stack"], ["Enumerate"])
    make_problem("merge-sort", sorting, "hard", ["Divide"])
    call_command("rebuild_content_index")
    return {"area": area, "stack": stack, "sorting": sorting}


@pytest.fixture
def sheet_dir(tmp_path, monkeypatch):
    monkeypatch.setattr(sheets_mod, "SHEETS_DIR", tmp_path)
    return tmp_path


def test_old_problem_route_redirects_to_the_one_canonical_url(world, client):
    new = client.get("/problems/two-sum/")
    old = client.get("/practice/problem/two-sum/")
    assert new.status_code == HTTPStatus.OK
    assert canon(new.content.decode()) == "/problems/two-sum/"
    assert old.status_code == HTTPStatus.MOVED_PERMANENTLY
    assert old["Location"] == "/problems/two-sum/"


def test_problem_page_has_its_own_breadcrumb(world, client):
    html = client.get("/problems/two-sum/").content.decode()
    nav = html[html.index('aria-label="Breadcrumb"') :]
    nav = nav[: nav.index("</nav>")]
    assert 'href="/"' in nav
    assert 'href="/problems/"' in nav
    assert "Practice" not in nav
    assert 'aria-current="page"' in nav
    assert '"BreadcrumbList"' in html


def test_new_route_404s_unknown_and_retired(world, client):
    assert status(client, "/problems/nope/") == HTTPStatus.NOT_FOUND
    CodingProblem.objects.filter(slug="two-sum").update(status="retired")
    assert status(client, "/problems/two-sum/") == HTTPStatus.NOT_FOUND


def test_index_json_is_compact_and_consistent(world, client):
    raw = client.get("/problems/index.json")
    assert raw["Content-Type"].startswith("application/json")
    data = json.loads(raw.content)
    published = CodingProblem.objects.filter(status="published").count()
    assert len(data["p"]) == published == PROBLEMS
    assert len(raw.content) / published < BYTES_PER_PROBLEM
    by_slug = {row[0]: row for row in data["p"]}
    row = by_slug["valid-parens"]
    assert data["d"][row[2]] == "medium"
    assert data["s"][row[3]][0] == "dsa/stack"
    assert [data["pa"][i][1] for i in row[4]] == ["Stack"]
    # every position resolves
    for r in data["p"]:
        assert r[3] < len(data["s"])
        assert all(i < len(data["pa"]) for i in r[4])
        assert all(i < len(data["te"]) for i in r[5])


def test_case_variant_tags_share_one_entry_but_different_names_raise(world):
    d = pb.load()
    assert [name for _, name in d.techniques] == ["Enumerate"]  # not two entries
    assert {s for s, _ in d.techniques} == {"enumerate"}
    with pytest.raises(pb.VocabularyError):
        pb._vocab({"C++", "C"}, "technique")  # noqa: SLF001


def test_landing_pages_match_the_index(world, client):
    easy = client.get("/problems/difficulty/easy/").content.decode()
    assert "Two Sum" in easy
    assert "Valid Parens" not in easy
    # the subject landings are retired: they 301 to the Practice topic pages
    assert client.get("/problems/subject/dsa/")["Location"] == "/problems/"
    assert (
        client.get("/problems/subject/dsa/stack/")["Location"] == "/problems/dsa/stack/"
    )
    pat = client.get("/problems/pattern/hash-map/").content.decode()
    assert "Two Sum" in pat
    assert status(client, "/problems/pattern/nope/") == HTTPStatus.NOT_FOUND
    assert status(client, "/problems/difficulty/extreme/") == HTTPStatus.NOT_FOUND
    assert status(client, "/problems/subject/dsa/missing/") == HTTPStatus.NOT_FOUND
    html = client.get("/problems/difficulty/hard/").content.decode()
    assert canon(html) == "/problems/difficulty/hard/"
    assert "/problems/merge-sort/" in html  # links go to the canonical URL


def test_directory_page_size_is_independent_of_problem_count(world, client):
    before = len(client.get("/problems/").content)
    for i in range(40):
        make_problem(f"extra-{i}", world["stack"], "easy", ["Stack"])
    call_command("rebuild_content_index")
    page = client.get("/problems/").content
    # no per-problem markup: the page only knows the total
    assert b"Extra 5" not in page
    assert len(page) - before < SLACK
    # /problems/ is now the topic grid (the old table lives at no URL any more,
    # see DEVLOG "Practice"): topic names and counts only.
    assert b"data-topic-item" in page


def test_query_counts_bounded_and_flat(world, client):
    urls = [
        "/problems/",
        "/problems/index.json",
        "/problems/difficulty/easy/",
        "/problems/dsa/stack/",
        "/problems/pattern/stack/",
    ]

    def count(u):
        with CaptureQueriesContext(connection) as q:
            assert client.get(u).status_code == HTTPStatus.OK
        return len(q)

    for u in urls:
        count(u)
    before = [count(u) for u in urls]
    for i in range(30):
        make_problem(f"more-{i}", world["stack"], "medium", ["Stack"], ["enumerate"])
    call_command("rebuild_content_index")
    after = [count(u) for u in urls]
    assert before == after
    assert max(after) < QUERY_CEILING


def test_sitemap_has_new_urls_and_not_the_old_ones(world):
    from pyverse.seo import CodingProblemSitemap  # noqa: PLC0415

    locs = {u for u, _ in pb.sitemap_entries()}
    assert {
        "/problems/",
        "/problems/difficulty/easy/",
        "/problems/pattern/stack/",
    } <= locs
    assert not any(u.startswith("/problems/subject/") for u in locs)  # retired
    assert all(not u.endswith(".json") for u in locs)
    assert (
        CodingProblemSitemap().location(CodingProblem.objects.get(slug="two-sum"))
        == "/problems/two-sum/"
    )
    paths = pb.landing_paths()
    assert "/problems/index.json" in paths  # registered for freeze
    assert len(paths) == len(set(paths))


def test_index_url_path_for_problems_is_canonical(world):
    item = ContentItem.objects.get(uid="problem:two-sum")
    assert item.url_path == "/problems/two-sum/"


# --- sheets -----------------------------------------------------------------


def write(d, name, text):
    (d / name).write_text(text, encoding="utf-8")


def test_sheet_renders_in_its_own_order_and_filters_the_index(world, client, sheet_dir):
    write(
        sheet_dir,
        "warmup.toml",
        'title = "Warm-up"\ndescription = "Start here."\n'
        'uids = ["problem:valid-parens", "problem:two-sum"]\n',
    )
    html = client.get("/problems/list/warmup/").content.decode()
    assert html.index("Valid Parens") < html.index("Two Sum")
    assert "Merge Sort" not in html
    data = json.loads(client.get("/problems/index.json").content)
    assert data["sh"] == [["warmup", "Warm-up"]]
    assert [r[0] for r in data["p"] if r[7]] == ["two-sum", "valid-parens"]
    assert "/problems/list/warmup/" in {u for u, _ in pb.sitemap_entries()}
    assert status(client, "/problems/list/missing/") == HTTPStatus.NOT_FOUND


def test_every_sheet_problem_must_exist_and_errors_are_all_listed(world, sheet_dir):
    write(
        sheet_dir,
        "bad.toml",
        'title = "Bad"\nextra = 1\n'
        'uids = ["problem:two-sum", "problem:two-sum", "problem:ghost"]\n',
    )
    write(sheet_dir, "Not A Slug.toml", 'title = "x"\nuids = ["problem:two-sum"]\n')
    write(sheet_dir, "notitle.toml", 'uids = ["problem:two-sum"]\n')
    with pytest.raises(sheets_mod.SheetError) as exc:
        pb.load()
    msg = str(exc.value)
    for needle in (
        "unknown field 'extra'",
        "duplicate uid",
        "problem:ghost",
        "not a usable slug",
        "title is required",
    ):
        assert needle in msg


def test_retired_problem_in_a_sheet_fails(world, sheet_dir):
    write(sheet_dir, "s.toml", 'title = "S"\nuids = ["problem:two-sum"]\n')
    CodingProblem.objects.filter(slug="two-sum").update(status="retired")
    call_command("rebuild_content_index")
    with pytest.raises(sheets_mod.SheetError, match="unpublished"):
        pb.load()


def test_committed_sheets_are_valid():
    """Whatever is in catalog/sheets/ parses with the strict schema."""
    paths = list(COMMITTED_SHEETS_DIR.glob("*.toml"))
    uids = {
        line.strip(' ",[]')
        for path in paths
        for line in path.read_text().splitlines()
        if "problem:" in line
    }
    sheets_mod.load_sheets(uids, COMMITTED_SHEETS_DIR)


def test_reserved_problem_slug_is_rejected(world):
    make_problem("list", world["stack"])
    call_command("rebuild_content_index")
    with pytest.raises(pb.VocabularyError, match="collide"):
        pb.load()


def test_sheets_page_shows_a_card_per_sheet_and_no_questions(
    world, client, sheet_dir,
):
    write(
        sheet_dir,
        "warmup.toml",
        'title = "Warm-up"\ndescription = "Start here."\n'
        'uids = ["problem:valid-parens", "problem:two-sum"]\n',
    )
    write(
        sheet_dir,
        "blind-75.toml",
        'title = "Blind 75"\nuids = ["problem:merge-sort"]\n',
    )
    html = client.get("/sheets/").content.decode()
    cards = html.count('class="card group no-underline"')  # the shared link card
    directory = pb.load()
    # file sheets, the SQL sheet and one per pattern
    assert cards == len(directory.sheets) + 1 + len(directory.patterns)
    assert 'href="/problems/list/warmup/"' in html
    assert 'href="/problems/list/blind-75/"' in html
    assert "2 questions · 1 easy · 1 medium · 0 hard" in html
    assert "Two Sum" not in html  # questions live on the sheet's own page
    # the famous sheets come first, whatever the file names sort to
    assert html.index("Interview sheets") < html.index("Beginner sheets")
    assert html.index("Blind 75") < html.index("Warm-up")


def test_sheet_page_lists_questions_in_order_with_practice_and_video(
    world, client, sheet_dir,
):
    write(
        sheet_dir,
        "warmup.toml",
        'title = "Warm-up"\ndescription = "Start here."\nchannel = "NeetCode"\n'
        'uids = ["problem:valid-parens", "problem:two-sum"]\n'
        '[[links]]\nlabel = "The list"\nurl = "https://example.org/list"\n'
        '[videos]\n"problem:two-sum" = "https://www.youtube.com/watch?v=abc123"\n',
    )
    html = client.get("/problems/list/warmup/").content.decode()
    assert html.index("Valid Parens") < html.index("Two Sum")
    assert 'href="/problems/two-sum/"' in html  # practice
    # the curated video wins; the other question falls back to a YouTube search
    assert 'href="https://www.youtube.com/watch?v=abc123"' in html
    assert "results?search_query=Valid+Parens+NeetCode" in html
    assert 'rel="noopener noreferrer"' in html
    assert 'href="https://example.org/list"' in html  # the sheet's resource link
    assert 'href="/sheets/"' in html  # back to the cards


def test_sheets_page_still_has_the_sql_sheet_with_no_others(client, sheet_dir):
    response = client.get("/sheets/")
    assert response.status_code == HTTPStatus.OK
    assert "SQL sheet" in response.content.decode()


def test_sheets_page_is_in_the_sitemap_and_exported_paths(world):
    assert "/sheets/" in pb.landing_paths()
    assert "/sheets/" in {u for u, _ in pb.sitemap_entries()}
