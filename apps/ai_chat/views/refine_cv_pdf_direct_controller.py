import os
import time
import traceback
from django.conf import settings
from apps.ai_chat.services.ai_service import refine_cv_pdf_direct
from rest_framework.views import APIView
from rest_framework.response import Response


class RefineCVPdfDirectController(APIView):
    """
    POST /api/ai/refine-cv-pdf-direct

    Kirim file PDF CV langsung ke Gemini (tanpa parsing terlebih dahulu).
    Gemini akan membaca PDF secara langsung dan mengekstrak data CV
    menggunakan struktur JSON yang sama dengan build_cv_refine_prompt.

    Response menyertakan:
    - refined: JSON hasil ekstraksi dari Gemini
    - token_info: informasi penggunaan token (prompt_tokens, candidates_tokens, total_tokens)
    - processing_time_seconds: waktu proses dalam detik
    """

    def post(self, request):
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

        # Gemini inline_data mendukung sampai 20MB
        max_size = 20 * 1024 * 1024
        if uploaded_file.size > max_size:
            return Response({
                'success': False,
                'error': 'Ukuran file maksimal 20MB untuk pengiriman langsung ke Gemini.',
            }, status=400)

        try:
            start_time = time.time()
            provider = request.GET.get('provider', 'gemini')

            # Baca file PDF sebagai bytes (tidak perlu simpan ke disk)
            pdf_bytes = uploaded_file.read()

            # Kirim langsung ke AI
            result = refine_cv_pdf_direct(pdf_bytes, provider=provider)

            processing_time = round(time.time() - start_time, 2)

            # Format token info agar lebih readable
            token_info = result.get("token_info", {})
            if provider == "9router":
                token_summary = {
                    "prompt_tokens": token_info.get("prompt_tokens", 0),
                    "candidates_tokens": token_info.get("completion_tokens", 0),
                    "total_tokens": token_info.get("total_tokens", 0),
                }
                model_used = settings.NINEROUTER_MODEL
            else:
                token_summary = {
                    "prompt_tokens": token_info.get("promptTokenCount", 0),
                    "candidates_tokens": token_info.get("candidatesTokenCount", 0),
                    "total_tokens": token_info.get("totalTokenCount", 0),
                    "prompt_tokens_detail": token_info.get("promptTokensDetails", []),
                    "candidates_tokens_detail": token_info.get("candidatesTokensDetails", []),
                }
                model_used = settings.GEMINI_MODEL


            return Response({
                'success': True,
                'method': 'pdf_direct_to_gemini',
                'provider': provider,
                'model': model_used,
                'filename': uploaded_file.name,
                'file_size_bytes': uploaded_file.size,
                'processing_time_seconds': processing_time,
                'token_info': token_summary,
                'refined': result.get("refined", {}),
            }, status=200)

        except Exception as e:
            return Response({
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc(),
            }, status=500)
