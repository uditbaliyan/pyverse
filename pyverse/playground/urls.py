from django.urls import path

from pyverse.playground import views

app_name = "playground"
urlpatterns = [
    path("playground/<slug:slug>/", views.library_page, name="library"),
]
