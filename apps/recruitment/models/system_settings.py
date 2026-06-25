from django.db import models


class SystemSetting(models.Model):
    id = models.UUIDField(primary_key=True)
    default_cv_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    default_psychotest_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    default_technical_threshold = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    default_cv_weight = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    default_psychotest_weight = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    default_technical_weight = models.DecimalField(max_digits=5, decimal_places=2, default=0)
    default_threshold_highly_recommended = models.DecimalField(max_digits=5, decimal_places=2, default=80)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'system_settings'
        app_label = 'recruitment'
