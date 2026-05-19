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
        ttl = 3600 # 1 hour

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


class RefineCVController(APIView):
    """
    POST /api/ai/refine-cv
    Terima file PDF CV, parse dengan CVParserService,
    lalu kirim ke LLM untuk diperbaiki/distrukturisasi.
    Tanpa caching (Redis/Qdrant).
    """

    def post(self, request):
        import os
        import traceback
        from django.conf import settings as django_settings
        from apps.pdf_parser.services import CVParserService
        from apps.ai_chat.services.ai_service import refine_cv

        uploaded_file = request.FILES.get('file')

        if not uploaded_file:
            return Response({
                'success': False,
                'error': 'Field "file" diperlukan. Upload file PDF.',
            }, status=400)

        if not uploaded_file.name.lower().endswith('.pdf'):
            return Response({
                'success': False,
                'error': 'File harus berformat PDF.',
            }, status=400)

        max_size = 10 * 1024 * 1024
        if uploaded_file.size > max_size:
            return Response({
                'success': False,
                'error': 'Ukuran file maksimal 10MB.',
            }, status=400)

        try:
            # Simpan file sementara
            upload_dir = os.path.join(django_settings.MEDIA_ROOT, 'cv_uploads')
            os.makedirs(upload_dir, exist_ok=True)
            file_path = os.path.join(upload_dir, uploaded_file.name)

            with open(file_path, 'wb+') as dest:
                for chunk in uploaded_file.chunks():
                    dest.write(chunk)

            # Step 1: Parse PDF
            parser = CVParserService()
            parsed = parser.parse(file_path)
            parsed.pop('raw_text', None)

            # Step 2: Kirim ke LLM untuk refinement
            refined = refine_cv(parsed)

            # Cleanup file
            if os.path.exists(file_path):
                os.remove(file_path)

            return Response({
                'success': True,
                'filename': uploaded_file.name,
                'parsed': parsed,
                'refined': refined,
            }, status=200)

        except Exception as e:
            return Response({
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc(),
            }, status=500)