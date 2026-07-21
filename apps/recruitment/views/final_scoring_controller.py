import traceback

from rest_framework.response import Response
from rest_framework.views import APIView

from ..services.scoring_service import calculate_final_score
from ..services.alternative_position_service import recommend_alternative_positions


class FinalScoringController(APIView):
    """
    POST /api/final-scoring/<application_id>
    From Laravel: trigger final scoring.
    - Reads: initial_screening_results, assessment_results, evaluation_weights
    - Jalankan mekanisme threshold per komponen (skip komponen berbobot 0)
    - Writes: final_results, updates application.status
    - If Not Recommended: runs alternative position recommendation → alternative_positions
    """

    def post(self, request, application_id):
        try:
            result = calculate_final_score(application_id)

            alternative_positions = []
            if result["system_category"] == "not_recommended":
                try:
                    alternative_positions = recommend_alternative_positions(application_id)
                except Exception as e:
                    # Alt pos failure does not fail the main response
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
                {
                    "success": False,
                    "error": str(e),
                    "traceback": traceback.format_exc(),
                },
                status=500,
            )
