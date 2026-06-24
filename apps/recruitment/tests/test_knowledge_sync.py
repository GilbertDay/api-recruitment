import json
from unittest.mock import patch, MagicMock

from django.test import TestCase, Client


class KnowledgeSyncEndpointValidationTest(TestCase):
    """Tests for POST /api/knowledge-base/sync — input validation."""

    def setUp(self):
        self.client = Client()
        self.url = "/api/knowledge-base/sync"

    def _post(self, data):
        return self.client.post(
            self.url,
            data=json.dumps(data),
            content_type="application/json",
        )

    def test_missing_fields_returns_400(self):
        resp = self._post({"content_text": "some text"})
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["success"])

    def test_invalid_category_returns_400(self):
        resp = self._post({
            "knowledge_base_content_id": 1,
            "content_text": "some text",
            "position_id": 1,
            "category": "invalid_category",
        })
        self.assertEqual(resp.status_code, 400)
        self.assertIn("category", resp.json()["error"].lower())

    def test_all_valid_categories_accepted(self):
        valid_categories = [
            "job_description", "competency", "requirement", "evaluation_criteria"
        ]
        for cat in valid_categories:
            with patch("apps.recruitment.views.knowledge_base_controller.sync_knowledge_base") as mock_sync:
                mock_sync.return_value = {"chunks_created": 3, "qdrant_point_ids": ["a", "b", "c"]}
                resp = self._post({
                    "knowledge_base_content_id": 1,
                    "content_text": "text content here",
                    "position_id": 1,
                    "category": cat,
                })
                self.assertEqual(resp.status_code, 200, f"Failed for category: {cat}")
                self.assertTrue(resp.json()["success"])


class KnowledgeSyncServiceTest(TestCase):
    """Unit tests for knowledge_sync_service.sync_knowledge_base."""

    @patch("apps.recruitment.services.knowledge_sync_service.upsert_knowledge_base")
    @patch("apps.recruitment.services.knowledge_sync_service.delete_points_by_ids")
    @patch("apps.recruitment.services.knowledge_sync_service.get_embedding")
    @patch("apps.recruitment.services.knowledge_sync_service.KnowledgeBaseContent.objects")
    def test_happy_path_creates_chunks(self, mock_kb_obj, mock_embed, mock_delete, mock_upsert):
        kb_mock = MagicMock()
        kb_mock.qdrant_point_ids = None
        mock_kb_obj.using.return_value.get.return_value = kb_mock

        mock_embed.return_value = [0.1] * 768
        mock_upsert.return_value = ["id1", "id2", "id3"]

        from apps.recruitment.services.knowledge_sync_service import sync_knowledge_base
        result = sync_knowledge_base(1, "Some content text for the knowledge base", 1, "job_description")

        self.assertEqual(result["chunks_created"], 3)
        self.assertEqual(result["qdrant_point_ids"], ["id1", "id2", "id3"])
        self.assertEqual(kb_mock.sync_status, "synced")
        self.assertEqual(kb_mock.chunk_count, 3)
        mock_delete.assert_not_called()  # No old IDs to delete

    @patch("apps.recruitment.services.knowledge_sync_service.upsert_knowledge_base")
    @patch("apps.recruitment.services.knowledge_sync_service.delete_points_by_ids")
    @patch("apps.recruitment.services.knowledge_sync_service.get_embedding")
    @patch("apps.recruitment.services.knowledge_sync_service.KnowledgeBaseContent.objects")
    def test_resync_deletes_old_points(self, mock_kb_obj, mock_embed, mock_delete, mock_upsert):
        kb_mock = MagicMock()
        kb_mock.qdrant_point_ids = ["old-id-1", "old-id-2"]
        mock_kb_obj.using.return_value.get.return_value = kb_mock

        mock_embed.return_value = [0.1] * 768
        mock_upsert.return_value = ["new-id-1"]

        from apps.recruitment.services.knowledge_sync_service import sync_knowledge_base
        sync_knowledge_base(1, "Updated content", 1, "competency")

        mock_delete.assert_called_once_with(["old-id-1", "old-id-2"])

    @patch("apps.recruitment.services.knowledge_sync_service.get_embedding")
    @patch("apps.recruitment.services.knowledge_sync_service.KnowledgeBaseContent.objects")
    def test_failed_sync_sets_status(self, mock_kb_obj, mock_embed):
        kb_mock = MagicMock()
        kb_mock.qdrant_point_ids = None
        mock_kb_obj.using.return_value.get.return_value = kb_mock

        mock_embed.side_effect = Exception("Ollama down")

        from apps.recruitment.services.knowledge_sync_service import sync_knowledge_base
        with self.assertRaises(Exception):
            sync_knowledge_base(1, "content", 1, "job_description")

        self.assertEqual(kb_mock.sync_status, "failed")

    def test_chunk_text_splits_correctly(self):
        from apps.recruitment.services.knowledge_sync_service import chunk_text
        text = "word " * 200  # 1000 chars
        chunks = chunk_text(text, size=500)
        self.assertGreater(len(chunks), 1)
        for chunk in chunks:
            self.assertLessEqual(len(chunk), 500)

    def test_chunk_text_empty_input(self):
        from apps.recruitment.services.knowledge_sync_service import chunk_text
        self.assertEqual(chunk_text(""), [])
        self.assertEqual(chunk_text("   "), [])
