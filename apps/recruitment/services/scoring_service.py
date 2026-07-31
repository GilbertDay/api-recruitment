import logging
import uuid

from django.utils import timezone

from ..models import (
    Application, CvProfile, InitialScreeningResult,
    EvaluationWeight, AssessmentResult, FinalResult, Position, SystemSetting,
)
from .llm_service import call_llm_json
from .embedding_service import get_embedding
from .pgvector_service import search_knowledge_base
from .prompt_service import final_scoring_reasoning_prompt

logger = logging.getLogger(__name__)

EVAL_CATEGORIES = ["evaluation_criteria", "requirement"]


def calculate_final_score(application_id):
    """
    Final scoring dengan mekanisme threshold per komponen.

    Aturan:
    - Komponen berbobot 0 di-skip (tidak dicek threshold, tidak masuk rata-rata).
    - Jika ANY komponen aktif (bobot > 0) di bawah threshold → "Not Recommended",
      terlepas dari final score rata-rata berbobot.
    - Final score hanya dari komponen aktif; bobot dinormalisasi ulang agar total 100%.

    Reads: Application, InitialScreeningResult, AssessmentResult, EvaluationWeight, CvProfile
    Writes: FinalResult, updates Application.status
    Returns dict with final scoring details.
    """
    application = Application.objects.using("recruitment").get(pk=application_id)
    position_id = application.position_id

    try:
        weights = EvaluationWeight.objects.using("recruitment").get(position_id=position_id)
    except EvaluationWeight.DoesNotExist:
        raise ValueError(f"EvaluationWeight not found for position_id={position_id}")

    try:
        screening = InitialScreeningResult.objects.using("recruitment").get(
            application_id=application_id
        )
        cv_score = float(screening.cv_match_score)
    except InitialScreeningResult.DoesNotExist:
        raise ValueError("InitialScreeningResult not found — run initial screening first")

    try:
        assessment = AssessmentResult.objects.using("recruitment").get(
            application_id=application_id
        )
    except AssessmentResult.DoesNotExist:
        assessment = None

    w_cv = float(weights.cv_weight or 0)
    w_psy = float(weights.psychotest_weight or 0)
    w_tech = float(weights.technical_weight or 0)

    # Build active components only (weight > 0)
    components = {}
    if w_cv > 0:
        components["cv"] = {
            "weight": w_cv,
            "score": cv_score,
            "threshold": float(weights.cv_min_threshold or 0),
        }
    if w_psy > 0:
        if assessment is None or assessment.psychotest_score is None:
            raise ValueError("Psychotest score missing but psychotest_weight > 0")
        components["psychotest"] = {
            "weight": w_psy,
            "score": float(assessment.psychotest_score),
            "threshold": float(weights.psychotest_min_threshold or 0),
            "disc_type": assessment.disc_type or None,
        }
    if w_tech > 0:
        if assessment is None or assessment.technical_score is None:
            raise ValueError("Technical test score missing but technical_weight > 0")
        components["technical"] = {
            "weight": w_tech,
            "score": float(assessment.technical_score),
            "threshold": float(weights.technical_min_threshold or 0),
        }

    # Step 1 — threshold gate per komponen
    # Setiap komponen aktif dicek terhadap threshold-nya. Komponen berbobot 0 sudah di-skip.
    failing_components = [
        name for name, comp in components.items() if comp["score"] < comp["threshold"]
    ]

    # Step 2 — weighted final score (selalu dihitung; dicatat bahkan untuk Not Recommended)
    total_weight = sum(c["weight"] for c in components.values())
    if total_weight > 0:
        final_score = round(
            sum((c["weight"] / total_weight) * c["score"] for c in components.values()),
            2,
        )
    else:
        final_score = 0.0

    # Step 3 — determine recommendation category
    if failing_components:
        # Gagal ≥1 threshold gate → Not Recommended, terlepas dari final_score
        recommendation = "Not Recommended"
    else:
        threshold_hr = _get_highly_recommended_threshold(weights)
        recommendation = "Highly Recommended" if final_score >= threshold_hr else "Recommended"

    position_name = _get_position_name(position_id)
    rag_context = _retrieve_eval_context(position_id)
    candidate_summary = _build_candidate_summary(application_id)

    reasoning_result = call_llm_json(
        final_scoring_reasoning_prompt(
            candidate_summary,
            position_name,
            {
                "components": components,
                "final_score": final_score,
                "failing_components": failing_components,
            },
            recommendation,
            rag_context,
        )
    )
    reasoning = reasoning_result.get("reasoning", "")

    component_scores = {
        name: {
            "score": c["score"],
            "weight": c["weight"],
            "threshold": c["threshold"],
        }
        for name, c in components.items()
    }

    category_map = {
        "Not Recommended": "not_recommended",
        "Recommended": "recommended",
        "Highly Recommended": "highly_recommended",
    }
    system_category = category_map.get(recommendation, recommendation)

    existing = FinalResult.objects.using("recruitment").filter(application_id=application_id).first()
    if existing:
        existing.final_score = final_score
        existing.system_category = system_category
        existing.final_category = system_category
        existing.threshold_failed = bool(failing_components)
        existing.failed_components = failing_components
        existing.ai_final_reasoning = reasoning
        existing.component_score_breakdown = component_scores
        existing.evaluated_at = timezone.now()
        existing.status_active = True
        existing.save(using="recruitment", update_fields=[
            "final_score", "system_category", "final_category",
            "threshold_failed", "failed_components", "ai_final_reasoning",
            "component_score_breakdown", "evaluated_at", "status_active",
        ])
    else:
        FinalResult.objects.using("recruitment").create(
            id=uuid.uuid4(),
            application_id=application_id,
            final_score=final_score,
            system_category=system_category,
            final_category=system_category,
            threshold_failed=bool(failing_components),
            failed_components=failing_components,
            ai_final_reasoning=reasoning,
            component_score_breakdown=component_scores,
            evaluated_at=timezone.now(),
        )

    application.stage_status = "completed"
    application.save(using="recruitment", update_fields=["stage_status"])

    return {
        "application_id": application_id,
        "final_score": final_score,
        "recommendation": recommendation,
        "system_category": system_category,
        "component_scores": component_scores,
        "reasoning": reasoning,
        "failing_components": failing_components,
    }


def _get_highly_recommended_threshold(weights):
    """
    Priority:
    1. evaluation_weights.threshold_highly_recommended (per-position)
    2. system_settings.default_threshold_highly_recommended (global)
    3. Hard-coded fallback: 85
    """
    thr = getattr(weights, "threshold_highly_recommended", None)
    if thr is not None:
        return float(thr)

    try:
        setting = SystemSetting.objects.using("recruitment").first()
        if setting:
            return float(setting.default_threshold_highly_recommended)
    except Exception:
        pass
    return 85.0


def _get_position_name(position_id):
    try:
        return Position.objects.using("recruitment").get(pk=position_id).name
    except Position.DoesNotExist:
        return f"Position {position_id}"


_EVAL_CATEGORY_LABELS = {
    "evaluation_criteria": "Kriteria Evaluasi Psikotes/DISC",
    "requirement": "Persyaratan Posisi",
}


def _retrieve_eval_context(position_id):
    try:
        vector = get_embedding("evaluation criteria DISC psychotest scoring requirements")
        if not vector:
            return ""
        results = search_knowledge_base(
            vector, position_id, categories=EVAL_CATEGORIES, limit=5
        )

        grouped = {}
        for r in results:
            cat = r["payload"].get("category", "")
            grouped.setdefault(cat, []).append(r["payload"].get("text", ""))

        sections = []
        for cat in EVAL_CATEGORIES:
            if cat in grouped:
                label = _EVAL_CATEGORY_LABELS.get(cat, cat)
                sections.append(f"[{label}]\n" + "\n".join(grouped[cat]))

        return "\n\n".join(sections)
    except Exception as e:
        logger.warning("RAG eval context retrieval failed: %s", e)
        return ""


def _build_candidate_summary(application_id):
    try:
        cv = CvProfile.objects.using("recruitment").get(application_id=application_id)
        data = cv.structured_data or {}
        return "\n".join(filter(None, [
            f"Nama: {data.get('full_name', '')}",
            f"Summary: {data.get('summary', '')}",
            f"Skills: {cv.skills}" if cv.skills else "",
            f"Pengalaman:\n{cv.work_history}" if cv.work_history else "",
        ]))
    except Exception:
        return f"Kandidat application_id={application_id}"
