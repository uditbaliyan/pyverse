from django.urls import path
from django.views.generic import RedirectView

from pyverse.catalog import practice_views
from pyverse.catalog import problem_views as pv
from pyverse.catalog import redirects
from pyverse.catalog import views

app_name = "catalog"

# One 301 per row of catalog/redirects.toml, ahead of the Wagtail catch-all, so
# the old URL answers the same way while authoring as the export's stub does.
redirect_patterns = [
    path(
        source.lstrip("/"),
        RedirectView.as_view(url=target, permanent=True),
    )
    for source, target in redirects.table().items()
]


def _practice_routes(kind):
    """``/<kind>/`` and its topic pages. Same shape for Problems and Quiz."""
    kwargs = {"kind": kind}
    return [
        path(f"{kind}/", practice_views.grid, kwargs, name=f"{kind}-grid"),
        path(
            f"{kind}/<slug:area>/<slug:subject>/",
            practice_views.topic,
            kwargs,
            name=f"{kind}-topic",
        ),
        path(
            f"{kind}/<slug:area>/<slug:subject>/page/<int:number>/",
            practice_views.topic_page,
            kwargs,
            name=f"{kind}-topic-page",
        ),
    ]


urlpatterns = [
    *redirect_patterns,
    # Legacy /problems/... landing pages and the JSON index stay alive, unlinked
    # from the new navigation. They must come BEFORE the topic routes below:
    # `/problems/difficulty/easy/` has the same shape as `/problems/<area>/<subject>/`.
    # The Practice home. A Django route, so it answers before (and instead of)
    # the Wagtail PracticeHubPage that used to own this URL.
    path("practice/", practice_views.home, name="practice"),
    path("problems/index.json", pv.index_json, name="problems-index"),
    path("sheets/", pv.sheets_index, name="sheets"),
    path(
        "problems/difficulty/<str:difficulty>/",
        pv.by_difficulty,
        name="problems-difficulty",
    ),
    path("problems/subject/<path:slug_path>/", pv.by_subject, name="problems-subject"),
    path("problems/pattern/<slug:slug>/", pv.by_pattern, name="problems-pattern"),
    path("problems/list/<slug:slug>/", pv.by_sheet, name="problems-sheet"),
    path("problems/<slug:slug>/", pv.problem_detail, name="problem"),
    # Before the topic routes: `/problems/<slug>/editorial/` has the same shape as
    # `/problems/<area>/<subject>/`.
    path(
        "problems/<slug:slug>/editorial/",
        pv.problem_editorial,
        name="problem-editorial",
    ),
    *_practice_routes("problems"),
    *_practice_routes("quiz"),
    # Quiz only: ``/problems/<slug>/`` is a problem, so Problems have no area page.
    path("quiz/<slug:area>/", practice_views.area, {"kind": "quiz"}, name="quiz-area"),
    path("question-bank/", views.hub, name="hub"),
    path("question-bank/<path:rest>/", views.subject_page, name="subject"),
]
