from django.db import models


class KnowledgeBaseContent(models.Model):
    id = models.UUIDField(primary_key=True)
    position_id = models.UUIDField()
    category = models.CharField(max_length=50)
    title = models.CharField(max_length=255)
    content = models.TextField()
    sync_status = models.CharField(max_length=20, default='pending')
    chunk_count = models.IntegerField(null=True, blank=True)
    qdrant_point_ids = models.JSONField(null=True, blank=True)
    last_synced_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'knowledge_base_contents'
        app_label = 'recruitment'
