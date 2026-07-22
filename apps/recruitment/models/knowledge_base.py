import uuid

from django.db import models


class KnowledgeBaseContent(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    position_id = models.UUIDField()
    category = models.CharField(max_length=32)
    title = models.CharField(max_length=255, null=True, blank=True)
    content = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        managed = False
        db_table = 'knowledge_base_contents'
        app_label = 'recruitment'
