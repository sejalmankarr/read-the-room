from django.apps import AppConfig
from django.db import connections
from django.db.models.signals import post_migrate


def _seed_after_migrate(sender, using="default", **kwargs):
    """After `migrate`, load/refresh the question bank (safe to run many times)."""
    if "game_question" not in connections[using].introspection.table_names():
        return
    from .seed import seed_questions

    seed_questions(using=using)


class GameConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "game"

    def ready(self):
        post_migrate.connect(_seed_after_migrate, sender=self)
