from django.urls import path

from pyverse.catalog import problem_views as pv
from pyverse.catalog import views

app_name = "catalog"
urlpatterns = [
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
