from django.db import models


class EvaluationWeight(models.Model):
    position_id = models.BigIntegerField()
    weight_cv = models.FloatField(default=0)
    weight_psychotest = models.FloatField(default=0)
    weight_technical = models.FloatField(default=0)
    threshold_cv = models.FloatField(default=0)
    threshold_psychotest = models.FloatField(default=0)
    threshold_technical = models.FloatField(default=0)
    threshold_highly_recommended = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'evaluation_weights'
        app_label = 'recruitment'
