import traceback

from django.db import IntegrityError
from rest_framework.parsers import JSONParser, MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.application_service import process_application


class ApplicationController(APIView):
    """
    POST /api/applicants
    Terima biodata + cv_data (structured JSON) dari FE → simpan ke DB → RAG eval → initial_screening_results.
    cv_data sudah diisi FE (dari hasil /api/applicants/parse-cv atau input manual).
    """

    parser_classes = [JSONParser, MultiPartParser]

    def post(self, request):
        required = ["full_name", "email", "position_id", "cv_data"]
        missing = [f for f in required if not request.data.get(f)]
        if missing:
            return Response(
                {"success": False, "error": f'Field wajib: {", ".join(missing)}'},
                status=400,
            )

        cv_data = request.data["cv_data"]
        if not isinstance(cv_data, dict):
            return Response(
                {"success": False, "error": '"cv_data" harus berupa JSON object.'},
                status=400,
            )

        biodata = {
            "full_name": request.data["full_name"],
            "email": request.data["email"],
            "phone": request.data.get("phone") or None,
            "position_id": request.data["position_id"],
            "cv_file_path": request.data.get("cv_file_path", ""),
            "social_media_links": request.data.get("social_media_links"),
        }

        try:
            result = process_application(biodata, cv_data)
            return Response({"success": True, **result}, status=201)
        except ValueError as e:
            return Response({"success": False, "error": str(e)}, status=409)
        except Exception as e:
            return Response(
                {
                    "success": False,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
                status=500,
            )
