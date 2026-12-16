"""Site chrome shared by every section.

The primary navigation lives in one place — Wagtail's Site Settings → nav items
— and is exposed to every template as `site_nav`, with the current section
already marked. Before this, three navs drifted apart: the homepage read Site
Settings, the light pages hardcoded HOME/ABOUT, and the Practice engine header
had its own list.
"""

from pyverse.home.models import SiteSettings

#: The designated colour of each section, as on the poster: 1 red, 2 orange,
#: 3 yellow, 4 green, 5 blue. It is keyed on the item's URL, not its position,
#: so reordering or adding nav items in the CMS never shuffles the colours.
#: Sheets, /problems/ and /quiz/ all belong to Practice, so they share its orange.
_SECTION_TONES = (
    ("/learn", 1),
    ("/practice", 2),
    ("/problems", 2),
    ("/quiz", 2),
    ("/sheets", 2),
    ("/notebooks", 2),
    ("/question-bank", 2),  # retired: only ever a redirect now
    ("/playground", 3),
    ("/labs", 3),
    ("/python", 4),
    ("/blog", 4),
    ("/about", 5),
)


def section_tone(url):
    """The 1-5 colour designated for the section `url` belongs to, else 0."""
    if not url or url.startswith("http"):
        return 0
    for prefix, tone in _SECTION_TONES:
        if url == prefix or url.startswith(prefix + "/"):
            return tone
    return 0


#: A nav item whose section spans several URL prefixes. Practice is one door:
#: the home, the Problems tree, the Quiz tree and the notebook challenges all
#: keep it marked current.
_SECTION_PREFIXES = {
    "/practice/": ("/practice/", "/problems/", "/quiz/", "/notebooks/"),
    # Sheet pages live under /problems/list/ but belong to Sheets, not Practice.
    "/sheets/": ("/sheets/", "/problems/list/"),
}


def _is_active(path, url):
    """True when `path` is inside the section a nav item points at."""
    if not url or url == "#" or url.startswith("http"):
        return False
    if url == "/":
        return path == "/"
    prefixes = _SECTION_PREFIXES.get(url, (url,))
    return path == url or any(path.startswith(p) for p in prefixes)


def _match_length(path, url):
    """How specifically `path` matches the section of nav item `url` (0: not at all)."""
    prefixes = _SECTION_PREFIXES.get(url, (url,))
    return max((len(p) for p in prefixes if path == p or path.startswith(p)), default=0)


def site_nav(request):
    settings_obj = SiteSettings.for_request(request)
    rows = list(settings_obj.nav_items.all())

    # /problems/list/<sheet>/ is inside both the Practice door and the Sheets item;
    # the item whose prefix matches the path most specifically is the current one.
    matches = [
        (_match_length(request.path, row.url), row.url)
        for row in rows
        if _is_active(request.path, row.url)
    ]
    current = max(matches)[1] if matches else None

    items = [
        {
            "label": row.label,
            "url": row.url,
            "external": bool(row.link_external),
            "active": row.url == current,
            "tone": section_tone(row.url),
        }
        for row in rows
    ]
    return {
        "site_nav": {
            "items": items,
            "cta_text": settings_obj.nav_cta_text,
            "cta_url": settings_obj.nav_cta_url,
            "brand": settings_obj.logo_text or "PYVERSE.",
            "logo": settings_obj.logo,
        },
    }
