from django.db import models


class CvProfile(models.Model):
    application_id = models.BigIntegerField(unique=True)
    cv_refined = models.JSONField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'cv_profiles'
        app_label = 'recruitment'
