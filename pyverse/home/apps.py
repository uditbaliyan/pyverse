from django.apps import AppConfig


class HomeConfig(AppConfig):
    name = "pyverse.home"

    def ready(self):
        from pyverse.home import checks  # noqa: F401, PLC0415  (registers the checks)
