import os
import json
import traceback

from django.http import JsonResponse
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.conf import settings

from apps.pdf_parser.services import CVParserService


@method_decorator(csrf_exempt, name='dispatch')
class PDFParserController(View):
    """
    API Controller untuk upload dan parsing PDF CV.

    POST /api/pdf-parser/upload/
        - Menerima file PDF via multipart form-data (field: 'file')
        - Mengembalikan hasil parsing dalam format JSON

    POST /api/pdf-parser/parse-text/
        - Menerima raw text CV (field: 'text' di JSON body)
        - Mengembalikan hasil parsing dalam format JSON
    """

    def post(self, request, *args, **kwargs):
        """Handle upload file PDF dan parsing."""
        action = kwargs.get('action', 'upload')

        if action == 'upload':
            return self._handle_upload(request)
        elif action == 'parse-text':
            return self._handle_parse_text(request)
        else:
            return JsonResponse({
                'success': False,
                'error': f'Unknown action: {action}',
            }, status=400)

    def _handle_upload(self, request):
        """Parse file PDF yang diupload."""
        uploaded_file = request.FILES.get('file')

        if not uploaded_file:
            return JsonResponse({
                'success': False,
                'error': 'Field "file" diperlukan. Upload file PDF menggunakan multipart/form-data.',
            }, status=400)

        # Validasi tipe file
        if not uploaded_file.name.lower().endswith('.pdf'):
            return JsonResponse({
                'success': False,
                'error': 'File harus berformat PDF.',
            }, status=400)

        # Validasi ukuran file (max 10MB)
        max_size = 10 * 1024 * 1024
        if uploaded_file.size > max_size:
            return JsonResponse({
                'success': False,
                'error': 'Ukuran file maksimal 10MB.',
            }, status=400)

        try:
            # Simpan file sementara
            upload_dir = os.path.join(settings.MEDIA_ROOT, 'cv_uploads')
            os.makedirs(upload_dir, exist_ok=True)

            file_path = os.path.join(upload_dir, uploaded_file.name)

            with open(file_path, 'wb+') as destination:
                for chunk in uploaded_file.chunks():
                    destination.write(chunk)

            # Step 1: Parse CV
            parser = CVParserService()
            parsed = parser.parse(file_path)

            # Hapus raw_text dari response untuk ringkas (opsional via query param)
            include_raw = request.GET.get('include_raw', 'false').lower() == 'true'
            if not include_raw:
                parsed.pop('raw_text', None)

            # Step 2: Kirim ke LLM untuk refinement
            from apps.ai_chat.services.ai_service import refine_cv
            refined = refine_cv(parsed)

            return JsonResponse({
                'success': True,
                'filename': uploaded_file.name,
                'file_size_bytes': uploaded_file.size,
                'parsed': parsed,
                'refined': refined,
            }, status=200, json_dumps_params={'ensure_ascii': False, 'indent': 2})

        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc(),
            }, status=500)

        finally:
            # Bersihkan file sementara
            if 'file_path' in locals() and os.path.exists(file_path):
                os.remove(file_path)

    def _handle_parse_text(self, request):
        """Parse raw text CV (tanpa PDF)."""
        try:
            body = json.loads(request.body)
            text = body.get('text', '')
        except (json.JSONDecodeError, ValueError):
            return JsonResponse({
                'success': False,
                'error': 'Request body harus berupa JSON valid dengan field "text".',
            }, status=400)

        if not text.strip():
            return JsonResponse({
                'success': False,
                'error': 'Field "text" tidak boleh kosong.',
            }, status=400)

        try:
            parser = CVParserService()
            # Set raw text langsung tanpa PDF
            parser.raw_text = text
            parser.lines = [
                line.strip()
                for line in text.split('\n')
                if line.strip()
            ]
            parser.tables = []

            sections = parser._identify_sections()
            result = parser._build_structured_data(sections)

            include_raw = request.GET.get('include_raw', 'false').lower() == 'true'
            if not include_raw:
                result.pop('raw_text', None)

            return JsonResponse({
                'success': True,
                'data': result,
            }, status=200, json_dumps_params={'ensure_ascii': False, 'indent': 2})

        except Exception as e:
            return JsonResponse({
                'success': False,
                'error': str(e),
                'traceback': traceback.format_exc(),
            }, status=500)
