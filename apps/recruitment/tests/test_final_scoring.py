import json
from unittest.mock import patch, MagicMock

from django.test import TestCase, Client


class FinalScoringEndpointTest(TestCase):
    """Tests for POST /api/final-scoring/<application_id>."""

    def setUp(self):
        self.client = Client()

    @patch("apps.recruitment.views.final_scoring_controller.recommend_alternative_positions")
    @patch("apps.recruitment.views.final_scoring_controller.calculate_final_score")
    def test_recommended_no_alt_positions(self, mock_score, mock_alt):
        mock_score.return_value = {
            "application_id": 1,
            "final_score": 82.0,
            "recommendation": "Recommended",
            "component_scores": {
                "cv": {"score": 80.0, "weight": 40, "threshold": 60},
                "psychotest": {"score": 85.0, "weight": 30, "threshold": 60},
                "technical": {"score": 80.0, "weight": 30, "threshold": 60},
            },
            "reasoning": "Kandidat memenuhi semua kriteria.",
            "failing_component": None,
        }

        resp = self.client.post("/api/final-scoring/1")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["recommendation"], "Recommended")
        self.assertEqual(data["alternative_positions"], [])
        mock_alt.assert_not_called()

    @patch("apps.recruitment.views.final_scoring_controller.recommend_alternative_positions")
    @patch("apps.recruitment.views.final_scoring_controller.calculate_final_score")
    def test_not_recommended_triggers_alt_positions(self, mock_score, mock_alt):
        mock_score.return_value = {
            "application_id": 2,
            "final_score": 45.0,
            "recommendation": "Not Recommended",
            "component_scores": {
                "cv": {"score": 45.0, "weight": 40, "threshold": 60},
            },
            "reasoning": "CV score di bawah threshold.",
            "failing_component": "cv",
        }
        mock_alt.return_value = [
            {
                "position_id": 5,
                "position_name": "Junior Dev",
                "similarity_score": 0.78,
                "reasoning": "Cocok untuk posisi entry level.",
                "rank": 1,
            }
        ]

        resp = self.client.post("/api/final-scoring/2")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["recommendation"], "Not Recommended")
        self.assertEqual(len(data["alternative_positions"]), 1)
        self.assertEqual(data["alternative_positions"][0]["position_id"], 5)
        mock_alt.assert_called_once_with(2)

    @patch("apps.recruitment.views.final_scoring_controller.recommend_alternative_positions")
    @patch("apps.recruitment.views.final_scoring_controller.calculate_final_score")
    def test_alt_pos_failure_does_not_fail_main_response(self, mock_score, mock_alt):
        mock_score.return_value = {
            "application_id": 3,
            "final_score": 40.0,
            "recommendation": "Not Recommended",
            "component_scores": {},
            "reasoning": "",
            "failing_component": "psychotest",
        }
        mock_alt.side_effect = Exception("Qdrant unavailable")

        resp = self.client.post("/api/final-scoring/3")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["alternative_positions"], [])

    @patch("apps.recruitment.views.final_scoring_controller.calculate_final_score")
    def test_application_not_found_returns_500(self, mock_score):
        mock_score.side_effect = Exception("Application not found")
        resp = self.client.post("/api/final-scoring/9999")
        self.assertEqual(resp.status_code, 500)
        self.assertFalse(resp.json()["success"])


class WeightZeroSkipTest(TestCase):
    """Unit tests untuk mekanisme threshold per komponen — skip komponen berbobot 0."""

    def _run_scoring(self, weight_cv, weight_psy, weight_tech,
                     thr_cv, thr_psy, thr_tech,
                     cv_score, psy_score=None, tech_score=None,
                     threshold_highly_recommended=80):
        from apps.recruitment.services.scoring_service import calculate_final_score

        weights = MagicMock()
        weights.weight_cv = weight_cv
        weights.weight_psychotest = weight_psy
        weights.weight_technical = weight_tech
        weights.threshold_cv = thr_cv
        weights.threshold_psychotest = thr_psy
        weights.threshold_technical = thr_tech
        # None = field is null → triggers system_settings fallback
        weights.threshold_highly_recommended = threshold_highly_recommended

        screening = MagicMock()
        screening.initial_score = cv_score

        assessment_list = []
        if psy_score is not None:
            assessment_list.append(MagicMock(type="psychotest", score=psy_score))
        if tech_score is not None:
            assessment_list.append(MagicMock(type="technical", score=tech_score))

        with patch("apps.recruitment.services.scoring_service.Application.objects") as m_app, \
             patch("apps.recruitment.services.scoring_service.EvaluationWeight.objects") as m_w, \
             patch("apps.recruitment.services.scoring_service.InitialScreeningResult.objects") as m_s, \
             patch("apps.recruitment.services.scoring_service.AssessmentResult.objects") as m_a, \
             patch("apps.recruitment.services.scoring_service.FinalResult.objects") as m_fr, \
             patch("apps.recruitment.services.scoring_service._get_position_name", return_value="Pos"), \
             patch("apps.recruitment.services.scoring_service._retrieve_eval_context", return_value=""), \
             patch("apps.recruitment.services.scoring_service._build_candidate_summary", return_value=""), \
             patch("apps.recruitment.services.scoring_service.call_llm_json", return_value={"reasoning": ""}):

            m_app.using.return_value.get.return_value = MagicMock(position_id=1, save=MagicMock())
            m_w.using.return_value.get.return_value = weights
            m_s.using.return_value.get.return_value = screening
            m_a.using.return_value.filter.return_value = assessment_list
            m_fr.using.return_value.create.return_value = MagicMock()

            return calculate_final_score(1)

    def test_technical_weight_zero_skips_technical_threshold(self):
        """Posisi tanpa tes teknis: weight_technical=0, cv+psy saja dinilai."""
        result = self._run_scoring(
            weight_cv=60, weight_psy=40, weight_tech=0,
            thr_cv=60, thr_psy=60, thr_tech=90,
            cv_score=70, psy_score=65, tech_score=None,
        )
        self.assertEqual(result["recommendation"], "Recommended")
        self.assertNotIn("technical", result["component_scores"])

    def test_zero_weight_below_threshold_does_not_trigger_not_recommended(self):
        """Komponen berbobot 0 tidak boleh trigger Not Recommended meskipun skornya 0."""
        result = self._run_scoring(
            weight_cv=100, weight_psy=0, weight_tech=0,
            thr_cv=60, thr_psy=90, thr_tech=90,
            cv_score=75, psy_score=0, tech_score=0,
        )
        self.assertEqual(result["recommendation"], "Recommended")
        self.assertEqual(list(result["component_scores"].keys()), ["cv"])

    def test_final_score_renormalizes_active_weights(self):
        """Final score = weighted sum of active components, renormalized."""
        # Only cv (40) and psychotest (30) active; technical (0) skipped
        # Renormalized: cv = 40/70, psy = 30/70
        result = self._run_scoring(
            weight_cv=40, weight_psy=30, weight_tech=0,
            thr_cv=50, thr_psy=50, thr_tech=0,
            cv_score=80, psy_score=60,
        )
        expected = round((40 / 70) * 80 + (30 / 70) * 60, 2)
        self.assertAlmostEqual(result["final_score"], expected, places=1)

    def test_highly_recommended_when_final_score_above_threshold(self):
        """All pass threshold + final_score >= threshold_highly_recommended → Highly Recommended."""
        result = self._run_scoring(
            weight_cv=40, weight_psy=30, weight_tech=30,
            thr_cv=60, thr_psy=60, thr_tech=60,
            cv_score=90, psy_score=85, tech_score=88,
            threshold_highly_recommended=80,
        )
        # final_score = 0.4*90 + 0.3*85 + 0.3*88 = 36+25.5+26.4 = 87.9 ≥ 80
        self.assertEqual(result["recommendation"], "Highly Recommended")
        self.assertIsNone(result["failing_component"])

    def test_recommended_when_final_score_below_hr_threshold(self):
        """All pass threshold + final_score < threshold_highly_recommended → Recommended."""
        result = self._run_scoring(
            weight_cv=40, weight_psy=30, weight_tech=30,
            thr_cv=60, thr_psy=60, thr_tech=60,
            cv_score=70, psy_score=65, tech_score=68,
            threshold_highly_recommended=80,
        )
        # final_score = 0.4*70 + 0.3*65 + 0.3*68 = 28+19.5+20.4 = 67.9 < 80
        self.assertEqual(result["recommendation"], "Recommended")
        self.assertIsNone(result["failing_component"])

    def test_not_recommended_even_if_final_score_high(self):
        """Failing threshold → Not Recommended even if weighted score would be high."""
        result = self._run_scoring(
            weight_cv=40, weight_psy=30, weight_tech=30,
            thr_cv=70, thr_psy=60, thr_tech=60,
            cv_score=65,  # below threshold_cv=70
            psy_score=95, tech_score=95,
            threshold_highly_recommended=80,
        )
        # weighted score ≈ 0.4*65 + 0.3*95 + 0.3*95 = 26+28.5+28.5 = 83 (would be HR)
        # but cv_score < threshold_cv → Not Recommended
        self.assertEqual(result["recommendation"], "Not Recommended")
        self.assertEqual(result["failing_component"], "cv")

    def test_fallback_to_system_settings_when_field_null(self):
        """threshold_highly_recommended=None → falls back to system_settings."""
        from apps.recruitment.services import scoring_service

        with patch.object(scoring_service, "SystemSetting") as mock_ss:
            mock_ss.objects.using.return_value.get.return_value = MagicMock(value="75")
            result = self._run_scoring(
                weight_cv=40, weight_psy=30, weight_tech=30,
                thr_cv=60, thr_psy=60, thr_tech=60,
                cv_score=80, psy_score=78, tech_score=82,
                threshold_highly_recommended=None,  # null → read from system_settings
            )
        # final_score ≈ 0.4*80 + 0.3*78 + 0.3*82 = 32+23.4+24.6 = 80.0 ≥ 75
        self.assertEqual(result["recommendation"], "Highly Recommended")
        mock_ss.objects.using.return_value.get.assert_called_once_with(
            key="threshold_highly_recommended"
        )


class AlternativePositionEphemeralTest(TestCase):
    """Ensures alternative position embedding is ephemeral (not upserted to Qdrant)."""

    @patch("apps.recruitment.services.alternative_position_service.AlternativePosition.objects")
    @patch("apps.recruitment.services.alternative_position_service.call_llm_json")
    @patch("apps.recruitment.services.alternative_position_service.search_alternative_positions")
    @patch("apps.recruitment.services.alternative_position_service.get_embedding")
    @patch("apps.recruitment.services.alternative_position_service.Application.objects")
    @patch("apps.recruitment.services.alternative_position_service.CvProfile.objects")
    def test_embedding_never_upserted_to_qdrant(
        self, mock_cv, mock_app, mock_embed, mock_search, mock_llm, mock_alt_obj
    ):
        mock_cv.using.return_value.get.return_value = MagicMock(
            cv_refined={
                "profile": {"summary": "Experienced developer"},
                "skills": {"hard_skills": ["Python"], "tools_and_technologies": []},
                "experience": [],
                "education": [],
            }
        )
        mock_app.using.return_value.get.return_value = MagicMock(position_id=1)
        mock_embed.return_value = [0.1] * 768
        mock_search.return_value = [
            {"score": 0.85, "payload": {"position_id": 2, "text": "job desc"}}
        ]
        mock_llm.return_value = {
            "alternative_positions": [
                {"position_id": 2, "fit_reasoning": "Good fit", "fit_score": 80}
            ]
        }
        mock_alt_obj.using.return_value.create.return_value = MagicMock()

        from apps.recruitment.services.alternative_position_service import recommend_alternative_positions
        from apps.recruitment.services import pgvector_service

        with patch.object(pgvector_service, "upsert_knowledge_base") as mock_upsert:
            recommend_alternative_positions(10)
            mock_upsert.assert_not_called()
