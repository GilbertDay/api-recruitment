from django.db import models


class Application(models.Model):
    id = models.UUIDField(primary_key=True)
    candidate_id = models.UUIDField()
    position_id = models.UUIDField()
    cv_file_path = models.CharField(max_length=255)
    stage_status = models.CharField(max_length=30, default='screening')
    applied_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'applications'
        app_label = 'recruitment'
