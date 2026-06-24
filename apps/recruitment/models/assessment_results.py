from django.db import models


class AssessmentResult(models.Model):
    application_id = models.BigIntegerField()
    type = models.CharField(max_length=50)
    score = models.FloatField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'assessment_results'
        app_label = 'recruitment'
