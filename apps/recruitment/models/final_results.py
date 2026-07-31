from django.db import models


class FinalResult(models.Model):
    id = models.UUIDField(primary_key=True)
    application_id = models.UUIDField(unique=True)
    final_score = models.DecimalField(max_digits=5, decimal_places=2)
    final_rank = models.IntegerField(null=True, blank=True)
    system_category = models.CharField(max_length=30)
    final_category = models.CharField(max_length=30)
    threshold_failed = models.BooleanField(default=False)
    failed_components = models.JSONField(null=True, blank=True)
    ai_final_reasoning = models.TextField()
    component_score_breakdown = models.JSONField()
    status_active = models.BooleanField(default=True)
    is_overridden = models.BooleanField(default=False)
    overridden_by_hr_id = models.UUIDField(null=True, blank=True)
    override_reason = models.TextField(null=True, blank=True)
    evaluated_at = models.DateTimeField()
    overridden_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        managed = False
        db_table = 'final_results'
        app_label = 'recruitment'
