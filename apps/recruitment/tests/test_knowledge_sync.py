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
                mock_sync.return_value = {"chunks_created": 3}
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
    @patch("apps.recruitment.services.knowledge_sync_service.get_embedding")
    def test_happy_path_creates_chunks(self, mock_embed, mock_upsert):
        mock_embed.return_value = [0.1] * 768
        mock_upsert.return_value = 3

        from apps.recruitment.services.knowledge_sync_service import sync_knowledge_base
        result = sync_knowledge_base(1, "Some content text for the knowledge base", 1, "job_description")

        self.assertEqual(result["chunks_created"], 3)
        mock_upsert.assert_called_once()

    @patch("apps.recruitment.services.knowledge_sync_service.upsert_knowledge_base")
    @patch("apps.recruitment.services.knowledge_sync_service.get_embedding")
    def test_resync_calls_upsert_with_content_id(self, mock_embed, mock_upsert):
        mock_embed.return_value = [0.1] * 768
        mock_upsert.return_value = 1

        from apps.recruitment.services.knowledge_sync_service import sync_knowledge_base
        sync_knowledge_base("content-uuid-123", "Updated content", "pos-uuid-456", "competency")

        mock_upsert.assert_called_once()
        call_kwargs = mock_upsert.call_args[1]
        self.assertEqual(call_kwargs["content_id"], "content-uuid-123")
        self.assertEqual(call_kwargs["position_id"], "pos-uuid-456")
        self.assertEqual(call_kwargs["category"], "competency")

    @patch("apps.recruitment.services.knowledge_sync_service.get_embedding")
    def test_failed_embed_raises_exception(self, mock_embed):
        mock_embed.side_effect = Exception("Ollama down")

        from apps.recruitment.services.knowledge_sync_service import sync_knowledge_base
        with self.assertRaises(Exception):
            sync_knowledge_base(1, "content", 1, "job_description")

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
