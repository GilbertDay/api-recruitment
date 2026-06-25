from django.db import models


class CvProfile(models.Model):
    id = models.UUIDField(primary_key=True)
    application_id = models.UUIDField(unique=True)
    structured_data = models.JSONField()
    education_history = models.TextField(null=True, blank=True)
    work_history = models.TextField(null=True, blank=True)
    skills = models.TextField(null=True, blank=True)
    processed_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'cv_profiles'
        app_label = 'recruitment'
