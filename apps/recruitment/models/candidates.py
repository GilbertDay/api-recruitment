from django.db import models


class Candidate(models.Model):
    id = models.UUIDField(primary_key=True)
    full_name = models.CharField(max_length=150)
    email = models.CharField(max_length=150, unique=True)
    phone = models.CharField(max_length=30, null=True, blank=True)
    social_media_links = models.JSONField(null=True, blank=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'candidates'
        app_label = 'recruitment'
