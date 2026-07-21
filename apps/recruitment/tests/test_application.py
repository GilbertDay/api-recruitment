from unittest.mock import patch, MagicMock

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, Client


class ApplicationEndpointValidationTest(TestCase):
    """Tests for POST /api/applications — input validation (no external calls)."""

    def setUp(self):
        self.client = Client()
        self.url = "/api/applications"
        self.valid_pdf = SimpleUploadedFile(
            "cv.pdf", b"%PDF-1.4 test content", content_type="application/pdf"
        )

    def test_missing_file_returns_400(self):
        resp = self.client.post(
            self.url,
            data={"full_name": "Budi", "email": "budi@test.com", "position_id": "1"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["success"])
        self.assertIn("file", resp.json()["error"])

    def test_non_pdf_file_returns_400(self):
        txt_file = SimpleUploadedFile("cv.txt", b"not a pdf", content_type="text/plain")
        resp = self.client.post(
            self.url,
            data={
                "file": txt_file,
                "full_name": "Budi",
                "email": "budi@test.com",
                "position_id": "1",
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("PDF", resp.json()["error"])

    def test_missing_required_fields_returns_400(self):
        pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4", content_type="application/pdf")
        resp = self.client.post(
            self.url,
            data={"file": pdf, "position_id": "1"},
        )
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(resp.json()["success"])

    def test_invalid_position_id_returns_400(self):
        pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4", content_type="application/pdf")
        resp = self.client.post(
            self.url,
            data={
                "file": pdf,
                "full_name": "Budi",
                "email": "budi@test.com",
                "position_id": "not-a-number",
            },
        )
        self.assertEqual(resp.status_code, 400)
        self.assertIn("integer", resp.json()["error"])


class ApplicationEndpointHappyPathTest(TestCase):
    """Tests for POST /api/applications — happy path with mocked services."""

    def setUp(self):
        self.client = Client()
        self.url = "/api/applications"

    @patch("apps.recruitment.views.application_controller.process_application")
    def test_happy_path_returns_201(self, mock_run):
        mock_run.return_value = {
            "application_id": 42,
            "candidate_id": 7,
            "cv_match_score": 78.5,
            "reasoning": "Kandidat memiliki skill yang relevan.",
            "strengths": ["Python", "Django"],
            "areas_of_concern": ["Kurang pengalaman industri"],
        }
        pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4 test", content_type="application/pdf")
        resp = self.client.post(
            self.url,
            data={
                "file": pdf,
                "full_name": "Budi Santoso",
                "email": "budi@test.com",
                "phone": "08123456789",
                "position_id": "1",
            },
        )
        self.assertEqual(resp.status_code, 201)
        data = resp.json()
        self.assertTrue(data["success"])
        self.assertEqual(data["application_id"], 42)
        self.assertEqual(data["cv_match_score"], 78.5)
        mock_run.assert_called_once()
        call_kwargs = mock_run.call_args[0]
        self.assertEqual(call_kwargs[0]["position_id"], 1)
        self.assertIsInstance(call_kwargs[1], bytes)

    @patch("apps.recruitment.views.application_controller.process_application")
    def test_service_exception_returns_500(self, mock_run):
        mock_run.side_effect = Exception("Gemini API unreachable")
        pdf = SimpleUploadedFile("cv.pdf", b"%PDF-1.4", content_type="application/pdf")
        resp = self.client.post(
            self.url,
            data={
                "file": pdf,
                "full_name": "Budi",
                "email": "budi@test.com",
                "position_id": "1",
            },
        )
        self.assertEqual(resp.status_code, 500)
        self.assertFalse(resp.json()["success"])
        self.assertIn("Gemini API unreachable", resp.json()["error"])


class ThresholdPerKomponenTest(TestCase):
    """Unit tests untuk mekanisme threshold per komponen di scoring_service."""

    def _make_weights(self, **kwargs):
        m = MagicMock()
        m.weight_cv = kwargs.get("weight_cv", 40)
        m.weight_psychotest = kwargs.get("weight_psychotest", 30)
        m.weight_technical = kwargs.get("weight_technical", 30)
        m.threshold_cv = kwargs.get("threshold_cv", 60)
        m.threshold_psychotest = kwargs.get("threshold_psychotest", 60)
        m.threshold_technical = kwargs.get("threshold_technical", 60)
        m.threshold_highly_recommended = kwargs.get("threshold_highly_recommended", 80)
        return m

    def _setup_scoring_mocks(self, m_app, m_w, m_s, m_a, m_fr,
                             weights, screening, assessment_list):
        """Helper: set up the .using('recruitment').get/filter chain mocks."""
        app_obj = MagicMock(position_id=1, save=MagicMock())
        m_app.using.return_value.get.return_value = app_obj
        m_w.using.return_value.get.return_value = weights
        m_s.using.return_value.get.return_value = screening
        m_a.using.return_value.filter.return_value = assessment_list
        m_fr.using.return_value.create.return_value = MagicMock()

    def test_all_above_threshold_recommended(self):
        from apps.recruitment.services.scoring_service import calculate_final_score
        weights = self._make_weights()
        screening = MagicMock()
        screening.initial_score = 70.0

        with patch("apps.recruitment.services.scoring_service.Application.objects") as m_app, \
             patch("apps.recruitment.services.scoring_service.EvaluationWeight.objects") as m_w, \
             patch("apps.recruitment.services.scoring_service.InitialScreeningResult.objects") as m_s, \
             patch("apps.recruitment.services.scoring_service.AssessmentResult.objects") as m_a, \
             patch("apps.recruitment.services.scoring_service.FinalResult.objects") as m_fr, \
             patch("apps.recruitment.services.scoring_service._get_position_name", return_value="Dev"), \
             patch("apps.recruitment.services.scoring_service._retrieve_eval_context", return_value=""), \
             patch("apps.recruitment.services.scoring_service._build_candidate_summary", return_value=""), \
             patch("apps.recruitment.services.scoring_service.call_llm_json", return_value={"reasoning": "Good"}):

            self._setup_scoring_mocks(m_app, m_w, m_s, m_a, m_fr, weights, screening, [
                MagicMock(type="psychotest", score=75.0),
                MagicMock(type="technical", score=80.0),
            ])
            result = calculate_final_score(1)

        self.assertEqual(result["recommendation"], "Recommended")
        self.assertIsNone(result["failing_component"])

    def test_one_component_below_threshold_not_recommended(self):
        from apps.recruitment.services.scoring_service import calculate_final_score
        weights = self._make_weights(threshold_cv=80)
        screening = MagicMock()
        screening.initial_score = 55.0  # below threshold_cv=80

        with patch("apps.recruitment.services.scoring_service.Application.objects") as m_app, \
             patch("apps.recruitment.services.scoring_service.EvaluationWeight.objects") as m_w, \
             patch("apps.recruitment.services.scoring_service.InitialScreeningResult.objects") as m_s, \
             patch("apps.recruitment.services.scoring_service.AssessmentResult.objects") as m_a, \
             patch("apps.recruitment.services.scoring_service.FinalResult.objects") as m_fr, \
             patch("apps.recruitment.services.scoring_service._get_position_name", return_value="Dev"), \
             patch("apps.recruitment.services.scoring_service._retrieve_eval_context", return_value=""), \
             patch("apps.recruitment.services.scoring_service._build_candidate_summary", return_value=""), \
             patch("apps.recruitment.services.scoring_service.call_llm_json", return_value={"reasoning": "Fail"}):

            self._setup_scoring_mocks(m_app, m_w, m_s, m_a, m_fr, weights, screening, [
                MagicMock(type="psychotest", score=80.0),
                MagicMock(type="technical", score=85.0),
            ])
            result = calculate_final_score(1)

        self.assertEqual(result["recommendation"], "Not Recommended")
        self.assertEqual(result["failing_component"], "cv")

    def test_zero_weight_component_skipped(self):
        """Components with weight=0 must not be checked against threshold."""
        from apps.recruitment.services.scoring_service import calculate_final_score
        weights = self._make_weights(weight_technical=0)
        screening = MagicMock()
        screening.initial_score = 75.0

        with patch("apps.recruitment.services.scoring_service.Application.objects") as m_app, \
             patch("apps.recruitment.services.scoring_service.EvaluationWeight.objects") as m_w, \
             patch("apps.recruitment.services.scoring_service.InitialScreeningResult.objects") as m_s, \
             patch("apps.recruitment.services.scoring_service.AssessmentResult.objects") as m_a, \
             patch("apps.recruitment.services.scoring_service.FinalResult.objects") as m_fr, \
             patch("apps.recruitment.services.scoring_service._get_position_name", return_value="Dev"), \
             patch("apps.recruitment.services.scoring_service._retrieve_eval_context", return_value=""), \
             patch("apps.recruitment.services.scoring_service._build_candidate_summary", return_value=""), \
             patch("apps.recruitment.services.scoring_service.call_llm_json", return_value={"reasoning": "OK"}):

            self._setup_scoring_mocks(m_app, m_w, m_s, m_a, m_fr, weights, screening, [
                MagicMock(type="psychotest", score=70.0),
            ])
            result = calculate_final_score(1)

        self.assertEqual(result["recommendation"], "Recommended")
        self.assertNotIn("technical", result["component_scores"])
