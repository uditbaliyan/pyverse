from django.urls import path

from pyverse.playground import advent
from pyverse.playground import collections
from pyverse.playground import games
from pyverse.playground import views
from pyverse.playground import visualizers

app_name = "playground"
urlpatterns = [
    path("playground/", views.hub, name="hub"),
    path("practice/visualizers/", visualizers.index, name="visualizers"),
    path("practice/visualizers/<slug:slug>/", visualizers.detail, name="visualizer"),
    *[
        route
        for game in games.GAMES
        for route in (
            path(f"practice/{game}/", games.index, {"game": game}, name=game),
            path(
                f"practice/{game}/<slug:slug>/",
                games.play,
                {"game": game},
                name=f"{game}-play",
            ),
        )
    ],
    path("practice/pythonic-swap/", games.swap_index, name="pythonic-swap"),
    path("practice/pythonic-swap/<slug:slug>/", games.swap, name="pythonic-swap-play"),
    *[
        route
        for kind in collections.KINDS
        for route in (
            path(f"practice/{kind}/", collections.index, {"kind": kind}, name=kind),
            path(
                f"practice/{kind}/<slug:slug>/",
                collections.detail,
                {"kind": kind},
                name=f"{kind}-item",
            ),
        )
    ],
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
