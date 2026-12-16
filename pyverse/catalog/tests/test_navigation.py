"""Navigation: strict config, plan, idempotent apply."""

from pathlib import Path

import pytest
from django.core.management import call_command

from pyverse.catalog import navigation as nav

NAV_FILE = Path(__file__).parents[3] / "docs" / "restructure" / "navigation.toml"


def test_navigation_file_has_the_agreed_labels_in_order():
    items = nav.load(NAV_FILE)
    labels = [i.get("label") or i["keep"] for i in items]
    assert labels == [
        "Courses",
        "Practice",
        "Sheets",
        "Playground",
        "Blog",
    ]


@pytest.mark.parametrize(
    "text",
    ['[[item]]\nlabel="A"\nurl="a"\n', '[[item]]\nkeep="A"\nurl="/a/"\n', "x=1\n"],
)
def test_navigation_is_strict(text):
    with pytest.raises(nav.NavigationError):
        nav.parse(text)


def test_navigation_plan_keeps_cms_rows_and_fails_on_a_missing_one():
    items = nav.parse(
        '[[item]]\nkeep = "Roadmaps"\n[[item]]\nlabel = "B"\nurl = "/b/"\n',
    )
    assert nav.plan(items, {"Roadmaps": "/r/"}) == [("Roadmaps", "/r/"), ("B", "/b/")]
    with pytest.raises(nav.NavigationError):
        nav.plan(items, {})


@pytest.mark.django_db
def test_apply_navigation_is_idempotent(tmp_path):
    from wagtail.models import Site  # noqa: PLC0415

    from pyverse.home.models import NavItem  # noqa: PLC0415
    from pyverse.home.models import SiteSettings  # noqa: PLC0415

    site_settings = SiteSettings.for_site(Site.objects.get(is_default_site=True))
    NavItem.objects.create(settings=site_settings, label="Old", link_external="/old/")
    call_command("apply_navigation", "--dry-run")
    assert NavItem.objects.filter(label="Old").exists()
    call_command("apply_navigation")
    rows = [(r.label, r.url) for r in site_settings.nav_items.all()]
    assert [r[0] for r in rows] == [
        "Courses",
        "Practice",
        "Sheets",
        "Playground",
        "Blog",
    ]
    assert dict(rows)["Practice"] == "/practice/"
    assert rows[-1] == ("Blog", "/python/")
    assert not NavItem.objects.filter(label="Old").exists()
    call_command("apply_navigation")
    assert [(r.label, r.url) for r in site_settings.nav_items.all()] == rows


def test_cms_fixture_nav_matches_navigation_toml():
    """content/site.json, navigation.toml and the live nav used to disagree.

    The fixture is what `load_content` restores before `apply_navigation`; if
    the two differ, a fresh database shows one nav until the command runs.
    """
    import json  # noqa: PLC0415

    fixture = json.loads((NAV_FILE.parents[2] / "content" / "site.json").read_text())
    rows = sorted(
        (o["fields"] for o in fixture if o["model"] == "home.navitem"),
        key=lambda f: f["sort_order"],
    )
    planned = [i.get("label") for i in nav.load(NAV_FILE)]
    assert [r["label"] for r in rows] == planned
    external = {r["label"]: r["link_external"] for r in rows if r["link_external"]}
    toml = {i["label"]: i["url"] for i in nav.load(NAV_FILE)}
    assert external.items() <= toml.items()
    assert "Question Bank" not in toml
    assert "Problems" not in toml
