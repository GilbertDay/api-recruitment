from django.db import models


class EvaluationWeight(models.Model):
    id = models.UUIDField(primary_key=True)
    position_id = models.UUIDField(unique=True)
    cv_weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    psychotest_weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    technical_weight = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    cv_min_threshold = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    psychotest_min_threshold = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    technical_min_threshold = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    threshold_highly_recommended = models.DecimalField(max_digits=5, decimal_places=2, default=80)
    qdrant_point_id = models.CharField(max_length=100, null=True, blank=True)
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'evaluation_weights'
        app_label = 'recruitment'
