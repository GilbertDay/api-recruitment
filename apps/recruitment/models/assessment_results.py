from django.db import models


class AssessmentResult(models.Model):
    id = models.UUIDField(primary_key=True)
    application_id = models.UUIDField(unique=True)
    input_by_hr_id = models.UUIDField()
    psychotest_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    disc_type = models.CharField(max_length=10, null=True, blank=True)
    technical_score = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    hr_notes = models.TextField(null=True, blank=True)
    test_date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'assessment_results'
        app_label = 'recruitment'
