import traceback

from django.conf import settings
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.application_service import extract_cv


class CvExtractController(APIView):
    """
    POST /api/cv/extract
    Terima PDF CV dari FE → kirim ke LLM → return structured JSON untuk autocomplete form.
    Tidak simpan ke DB.
    """

    def post(self, request):
        file = request.FILES.get("file")
        if not file:
            return Response(
                {"success": False, "error": 'Field "file" (PDF CV) diperlukan.'},
                status=400,
            )
        if not file.name.lower().endswith(".pdf"):
            return Response(
                {"success": False, "error": "File harus berformat PDF."},
                status=400,
            )
        if file.size > 10 * 1024 * 1024:
            return Response(
                {"success": False, "error": "Ukuran file maksimal 10MB."},
                status=400,
            )

        try:
            cv_data = extract_cv(file.read())
            return Response({"success": True, "cv_data": cv_data}, status=200)
        except Exception as e:
            return Response(
                {
                    "success": False,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
                status=500,
            )
