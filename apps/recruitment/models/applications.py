from django.db import models


class Application(models.Model):
    candidate_id = models.BigIntegerField()
    position_id = models.BigIntegerField()
    status = models.CharField(max_length=50, default='pending')
    applied_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'applications'
        app_label = 'recruitment'
