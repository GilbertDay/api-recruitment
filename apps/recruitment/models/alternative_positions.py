from django.db import models


class AlternativePosition(models.Model):
    application_id = models.BigIntegerField()
    position_id = models.BigIntegerField()
    similarity_score = models.FloatField()
    reasoning = models.TextField(blank=True, default='')
    rank = models.IntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        managed = False
        db_table = 'alternative_positions'
        app_label = 'recruitment'
