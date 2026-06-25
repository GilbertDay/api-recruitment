from django.db import models


class InitialScreeningResult(models.Model):
    id = models.UUIDField(primary_key=True)
    application_id = models.UUIDField(unique=True)
    cv_match_score = models.DecimalField(max_digits=5, decimal_places=2)
    initial_rank = models.IntegerField(null=True, blank=True)
    ai_reasoning = models.TextField()
    retrieval_context = models.JSONField()
    evaluated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'initial_screening_results'
        app_label = 'recruitment'
