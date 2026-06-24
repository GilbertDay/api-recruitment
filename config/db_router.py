class RecruitmentRouter:
    """Route all apps.recruitment models to the 'recruitment' PostgreSQL DB."""

    def db_for_read(self, model, **hints):
        if model._meta.app_label == 'recruitment':
            return 'recruitment'
        return None

    def db_for_write(self, model, **hints):
        if model._meta.app_label == 'recruitment':
            return 'recruitment'
        return None

    def allow_relation(self, obj1, obj2, **hints):
        if (obj1._meta.app_label == 'recruitment'
                or obj2._meta.app_label == 'recruitment'):
            return True
        return None

    def allow_migrate(self, db, app_label, model_name=None, **hints):
        if app_label == 'recruitment':
            return False  # Tables owned by Laravel; Django never migrates them
        return None
