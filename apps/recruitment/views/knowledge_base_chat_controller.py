from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from apps.recruitment.services.knowledge_base_chat_service import answer_from_knowledge_base


class KnowledgeBaseChatController(APIView):

    def post(self, request):
        message = request.data.get("message")
        position_id = request.data.get("position_id")

        if not message or not position_id:
            return Response(
                {"error": "message dan position_id wajib diisi"},
                status=status.HTTP_400_BAD_REQUEST
            )

        reply, context_found, chunks_count = answer_from_knowledge_base(message, position_id)

        return Response({
            "reply": reply,
            "context_found": context_found,
            "chunks_count": chunks_count,
        })
