from rest_framework.views import APIView
from rest_framework.response import Response
from apps.ai_chat.services.cache_service import get_exact, set_exact
from apps.ai_chat.services.embedding_service import get_embedding
from apps.ai_chat.services.qdrant_service import search_rag, search_cache, store_cache
from apps.ai_chat.services.ai_service import route, final_answer
from apps.ai_chat.services.tool_service import get_product_stock


from django.conf import settings


class AIController(APIView):

    def post(self, request):
        message = request.data.get("message")
        ttl = settings.SEMANTIC_CACHE_THRESHOLD

        # 1. Exact cache (Redis)
        cached = get_exact(message)
        if cached:
            return Response({
                "reply": cached,
                "cached": True,
                "type": "exact"
            })

        # 2. Embedding
        embedding = get_embedding(message)

        # 3. Semantic cache (Qdrant)
        semantic = search_cache(embedding)
        if semantic:
            set_exact(message, semantic, ttl)
            return Response({
                "reply": semantic,
                "cached": True,
                "type": "semantic"
            })

        # 4. RAG context
        context = search_rag(embedding)

        # 5. Router LLM
        decision = route(message, context)

        # 6. TOOL execution
        if decision.get("type") == "action":
            if decision.get("action") == "getProductStock":
                tool_result = get_product_stock(decision.get("name"))

                reply = final_answer(message, context, tool_result)

                set_exact(message, reply, ttl)

                return Response({
                    "reply": reply,
                    "cached": False
                })

        # 7. normal flow
        reply = final_answer(message, context, {})

        set_exact(message, reply, ttl)
        store_cache(message, reply, embedding)

        return Response({
            "reply": reply,
            "cached": False
        })