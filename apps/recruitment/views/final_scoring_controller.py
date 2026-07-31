import logging
import threading
import traceback

from rest_framework.response import Response
from rest_framework.views import APIView

from ..models import Application
from ..services.scoring_service import calculate_final_score
from ..services.alternative_position_service import recommend_alternative_positions

logger = logging.getLogger(__name__)


def _set_stage(app_id, status):
    Application.objects.using("recruitment").filter(pk=app_id).update(stage_status=status)


class FinalScoringController(APIView):
    """
    POST /api/final-scoring/<application_id>
    Trigger final scoring untuk satu kandidat.
    """

    def post(self, request, application_id):
        try:
            result = calculate_final_score(application_id)

            alternative_positions = []
            if result["system_category"] == "not_recommended":
                try:
                    alternative_positions = recommend_alternative_positions(application_id)
                except Exception:
                    alternative_positions = []

            return Response(
                {
                    "success": True,
                    **result,
                    "alternative_positions": alternative_positions,
                },
                status=200,
            )
        except Exception as e:
            return Response(
                {"success": False, "error": str(e), "traceback": traceback.format_exc()},
                status=500,
            )


class FinalScoringByPositionController(APIView):
    """
    POST /api/final-scoring/position/<position_id>
    Trigger final scoring untuk semua kandidat di posisi (stage_status='assessment').
    Return 202 langsung; proses jalan di background thread.
    stage_status: assessment → final_scoring → completed (sukses) | assessment (gagal)
    """

    def post(self, request, position_id):
        application_ids = list(
            Application.objects.using("recruitment").filter(
                position_id=position_id,
                stage_status="assessment",
            ).values_list("id", flat=True)
        )

        if not application_ids:
            return Response(
                {"success": False, "error": "Tidak ada kandidat dengan stage_status=assessment untuk posisi ini."},
                status=404,
            )

        # Tandai semua sebagai sedang diproses sebelum return 202
        Application.objects.using("recruitment").filter(
            id__in=application_ids
        ).update(stage_status="final_scoring")

        thread = threading.Thread(
            target=_process_position_batch,
            args=(application_ids,),
            daemon=True,
        )
        thread.start()

        return Response(
            {
                "success": True,
                "message": "Final scoring sedang diproses di background.",
                "position_id": str(position_id),
                "total_candidates": len(application_ids),
            },
            status=202,
        )


def _process_position_batch(application_ids):
    for app_id in application_ids:
        try:
            result = calculate_final_score(app_id)
            if result["system_category"] == "not_recommended":
                try:
                    recommend_alternative_positions(app_id)
                except Exception as e:
                    logger.warning("Alt pos failed for %s: %s", app_id, e)
            # calculate_final_score sudah set stage_status="completed" jika sukses
        except Exception as e:
            logger.error("Final scoring failed for %s: %s", app_id, e)
            _set_stage(app_id, "assessment")
