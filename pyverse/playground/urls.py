from django.urls import path

from pyverse.playground import advent
from pyverse.playground import views

app_name = "playground"
urlpatterns = [
    path("playground/", views.hub, name="hub"),
    path("practice/sql/", views.sql_practice, name="sql-practice"),
    path("practice/sql/<slug:problem>/", views.sql_problem, name="sql-problem"),
    path("practice/advent-of-code/", advent.page, name="advent"),
    path(
        "practice/advent-of-code/<int:year>/<int:day>/",
        views.advent_day,
        name="advent-day",
    ),
    # Embedded tools first: their slugs would otherwise be read as library slugs.
    path("playground/<slug:slug>/", views.library_or_tool, name="library"),
]
