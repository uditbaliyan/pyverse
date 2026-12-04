from django.urls import path
from django.views.generic import RedirectView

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

urlpatterns = [
    *redirect_patterns,
    path("problems/", pv.directory, name="problems"),
    path("problems/index.json", pv.index_json, name="problems-index"),
    path(
        "problems/difficulty/<str:difficulty>/",
        pv.by_difficulty,
        name="problems-difficulty",
    ),
    path("problems/subject/<path:slug_path>/", pv.by_subject, name="problems-subject"),
    path("problems/pattern/<slug:slug>/", pv.by_pattern, name="problems-pattern"),
    path("problems/list/<slug:slug>/", pv.by_sheet, name="problems-sheet"),
    path("problems/<slug:slug>/", pv.problem_detail, name="problem"),
    path("question-bank/", views.hub, name="hub"),
    path("question-bank/<path:rest>/", views.subject_page, name="subject"),
]
