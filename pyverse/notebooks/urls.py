from django.urls import path

from pyverse.notebooks import views

app_name = "notebooks"
urlpatterns = [
    path("practice/sheets/", views.sheets, name="sheets"),
    path("notebooks/", views.index, name="index"),
    path("notebooks/<slug:chapter>/<slug:slug>/", views.challenge, name="challenge"),
]
