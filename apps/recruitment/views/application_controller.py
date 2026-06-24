import traceback

from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.application_service import process_application


class ApplicationController(APIView):
    """
    POST /api/applications
    From Next.js: receive candidate biodata + CV PDF.
    Runs initial screening: CV extraction → cv_profiles → RAG eval → initial_screening_results.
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
        if file.size > 20 * 1024 * 1024:
            return Response(
                {"success": False, "error": "Ukuran file maksimal 20MB."},
                status=400,
            )

        required = ["full_name", "email", "position_id"]
        missing = [f for f in required if not request.data.get(f)]
        if missing:
            return Response(
                {"success": False, "error": f'Field wajib: {", ".join(missing)}'},
                status=400,
            )

        try:
            position_id = int(request.data["position_id"])
        except (ValueError, TypeError):
            return Response(
                {"success": False, "error": "position_id harus integer."},
                status=400,
            )

        biodata = {
            "full_name": request.data["full_name"],
            "email": request.data["email"],
            "phone": request.data.get("phone", ""),
            "address": request.data.get("address", ""),
            "position_id": position_id,
        }

        try:
            pdf_bytes = file.read()
            result = process_application(biodata, pdf_bytes)
            return Response({"success": True, **result}, status=201)
        except Exception as e:
            return Response(
                {
                    "success": False,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
                status=500,
            )
