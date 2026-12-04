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
        "Question Bank",
        "Problems",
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
    assert [r[0] for r in rows][:3] == ["Courses", "Question Bank", "Problems"]
    assert rows[-1] == ("Blog", "/python/")
    assert not NavItem.objects.filter(label="Old").exists()
    call_command("apply_navigation")
    assert [(r.label, r.url) for r in site_settings.nav_items.all()] == rows
