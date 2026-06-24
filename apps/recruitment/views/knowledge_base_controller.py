import traceback

from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.knowledge_sync_service import sync_knowledge_base

VALID_CATEGORIES = {"job_description", "competency", "requirement", "evaluation_criteria"}


class KnowledgeBaseSyncController(APIView):
    """
    POST /api/knowledge-base/sync
    From Laravel: receive knowledge base content text → chunk → embed → upsert Qdrant.
    Updates knowledge_base_contents: sync_status, chunk_count, qdrant_point_ids, last_synced_at.
    """

    def post(self, request):
        data = request.data
        required = ["knowledge_base_content_id", "content_text", "position_id", "category"]
        missing = [f for f in required if not data.get(f)]
        if missing:
            return Response(
                {"success": False, "error": f'Field wajib: {", ".join(missing)}'},
                status=400,
            )

        category = data["category"]
        if category not in VALID_CATEGORIES:
            return Response(
                {
                    "success": False,
                    "error": (
                        f"category tidak valid. Pilihan: "
                        f"{', '.join(sorted(VALID_CATEGORIES))}"
                    ),
                },
                status=400,
            )

        try:
            result = sync_knowledge_base(
                kb_content_id=int(data["knowledge_base_content_id"]),
                content_text=str(data["content_text"]),
                position_id=int(data["position_id"]),
                category=category,
            )
            return Response({"success": True, **result}, status=200)
        except Exception as e:
            return Response(
                {
                    "success": False,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
                status=500,
            )
