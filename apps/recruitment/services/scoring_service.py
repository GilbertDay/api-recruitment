import logging
import uuid

from django.utils import timezone

from ..models import (
    Application, CvProfile, InitialScreeningResult,
    EvaluationWeight, AssessmentResult, FinalResult, Position, SystemSetting,
)
from .llm_service import call_llm_json
from .embedding_service import get_embedding
from .qdrant_service import search_knowledge_base
from .prompt_service import final_scoring_reasoning_prompt

logger = logging.getLogger(__name__)

EVAL_CATEGORIES = ["evaluation_criteria", "requirement"]


def calculate_final_score(application_id):
    """
    Final scoring with Option B threshold check.

    Option B rules:
    - Components with weight == 0 are SKIPPED entirely (not checked against threshold).
    - If ANY active (weight > 0) component scores below its threshold → "Not Recommended",
      regardless of the weighted final score.
    - Final score uses only active components; weights are renormalized so they sum to 100%.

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
        }
    if w_tech > 0:
        if assessment is None or assessment.technical_score is None:
            raise ValueError("Technical test score missing but technical_weight > 0")
        components["technical"] = {
            "weight": w_tech,
            "score": float(assessment.technical_score),
            "threshold": float(weights.technical_min_threshold or 0),
        }

    # Step 1 — threshold check
    # Any active component below its minimum threshold → Not Recommended.
    # Zero-weight components are already excluded from `components`.
    failing_component = None
    for name, comp in components.items():
        if comp["score"] < comp["threshold"]:
            failing_component = name
            break

    # Step 2 — weighted final score (always calculated; recorded even for Not Recommended)
    total_weight = sum(c["weight"] for c in components.values())
    if total_weight > 0:
        final_score = round(
            sum((c["weight"] / total_weight) * c["score"] for c in components.values()),
            2,
        )
    else:
        final_score = 0.0

    # Step 3 — determine recommendation category
    if failing_component is not None:
        # A component failed its threshold → Not Recommended regardless of final_score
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
                "failing_component": failing_component,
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

    FinalResult.objects.using("recruitment").create(
        id=uuid.uuid4(),
        application_id=application_id,
        final_score=final_score,
        system_category=system_category,
        final_category=system_category,
        threshold_failed=failing_component is not None,
        failed_components=[failing_component] if failing_component else [],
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
        "failing_component": failing_component,
    }


def _get_highly_recommended_threshold(weights):
    """
    Priority:
    1. evaluation_weights.threshold_highly_recommended (per-position)
    2. system_settings.default_threshold_highly_recommended (global)
    3. Hard-coded fallback: 80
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
    return 80.0


def _get_position_name(position_id):
    try:
        return Position.objects.using("recruitment").get(pk=position_id).name
    except Position.DoesNotExist:
        return f"Position {position_id}"


def _retrieve_eval_context(position_id):
    try:
        vector = get_embedding("evaluation criteria scoring requirements threshold")
        if not vector:
            return ""
        results = search_knowledge_base(
            vector, position_id, categories=EVAL_CATEGORIES, limit=5
        )
        return "\n---\n".join(r["payload"].get("text", "") for r in results)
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
