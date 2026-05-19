from django.apps import AppConfig


class AiChatConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'apps.ai_chat'

    def ready(self):
        try:
            # from .services import populate_cache
            # populate_cache.populate()
            pass
        except Exception as e:
            print("Cache population failed:", e)
