from django.db import models


class Position(models.Model):
    id = models.UUIDField(primary_key=True)
    slug = models.CharField(max_length=100, unique=True)
    name = models.CharField(max_length=150)
    department = models.CharField(max_length=100)
    job_description = models.TextField()
    minimum_requirements = models.TextField(null=True, blank=True)
    skills = models.JSONField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'positions'
        app_label = 'recruitment'
