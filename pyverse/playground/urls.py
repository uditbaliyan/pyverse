from django.urls import path

from pyverse.playground import views

app_name = "playground"
urlpatterns = [
    path("playground/", views.hub, name="hub"),
    # Embedded tools first: their slugs would otherwise be read as library slugs.
    path("playground/<slug:slug>/", views.library_or_tool, name="library"),
]
