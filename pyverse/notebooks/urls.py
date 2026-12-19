from django.urls import path

from pyverse.notebooks import views

app_name = "notebooks"
urlpatterns = [
    path("notebooks/", views.index, name="index"),
    path("notebooks/lab/", views.lab, name="lab"),
    path("notebooks/<slug:chapter>/", views.chapter, name="chapter"),
    path("notebooks/<slug:chapter>/<slug:slug>/", views.challenge, name="challenge"),
]
