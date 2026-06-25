from django.db import models


class AlternativePosition(models.Model):
    id = models.UUIDField(primary_key=True)
    application_id = models.UUIDField()
    position_id = models.UUIDField()
    similarity_score = models.DecimalField(max_digits=5, decimal_places=2)
    recommendation_reason = models.TextField()

    class Meta:
        managed = False
        db_table = 'alternative_positions'
        app_label = 'recruitment'
