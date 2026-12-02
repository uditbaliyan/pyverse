from django.apps import AppConfig


class CatalogConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "pyverse.catalog"
    verbose_name = "Catalog"

    def ready(self):
        from django.db.models.signals import pre_save  # noqa: PLC0415

        from pyverse.catalog.models import ItemIdentity  # noqa: PLC0415

        def assign_uid(sender, instance, **kwargs):
            # pre_save also fires for loaddata (raw=True), which bypasses save().
            if isinstance(instance, ItemIdentity):
                instance.ensure_identity()

        pre_save.connect(assign_uid, weak=False, dispatch_uid="catalog.assign_uid")
