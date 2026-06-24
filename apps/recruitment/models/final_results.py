from django.db import models


class FinalResult(models.Model):
    application_id = models.BigIntegerField()
    final_score = models.FloatField()
    recommendation = models.CharField(max_length=50)
    component_scores = models.JSONField(default=dict)
    reasoning = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'final_results'
        app_label = 'recruitment'
