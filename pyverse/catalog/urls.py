from django.urls import path

from pyverse.catalog import views

app_name = "catalog"
urlpatterns = [
    path("question-bank/", views.hub, name="hub"),
    path("question-bank/<path:rest>/", views.subject_page, name="subject"),
]
