from django.db import models


class InitialScreeningResult(models.Model):
    application_id = models.BigIntegerField()
    initial_score = models.FloatField()
    reasoning = models.TextField(blank=True, default='')
    strengths = models.JSONField(default=list)
    areas_of_concern = models.JSONField(default=list)
    ranking = models.IntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'initial_screening_results'
        app_label = 'recruitment'
