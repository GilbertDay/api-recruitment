import logging
from collections import defaultdict

from ..models import AlternativePosition, CvProfile, Position, Application
from .embedding_service import get_embedding
from .qdrant_service import search_alternative_positions
from .llm_service import call_llm_json
from .prompt_service import alternative_position_prompt

logger = logging.getLogger(__name__)

TOP_N = 3


def recommend_alternative_positions(application_id):
    """
    Alternative position recommendation for Not Recommended candidates.

    1. Serialize cv_refined → narrative text
    2. Embed (ephemeral — vector is computed, used for search, then discarded; never stored in Qdrant)
    3. Qdrant search WITHOUT position_id filter; filter category IN [job_description, competency]
    4. Aggregate similarity per position_id → max (unweighted)
    5. Exclude current application's position
    6. Top-N positions → LLM reasoning
    7. Save to alternative_positions table

    Returns list of dicts with position details and reasoning.
    """
    try:
        cv_profile = CvProfile.objects.using("recruitment").get(application_id=application_id)
    except CvProfile.DoesNotExist:
        logger.warning("CvProfile not found for application_id=%s", application_id)
        return []

    cv_text = _serialize_cv(cv_profile.cv_refined or {})
    if not cv_text.strip():
        return []

    # Ephemeral embedding — NOT stored in Qdrant
    vector = get_embedding(cv_text)
    if not vector:
        return []

    results = search_alternative_positions(vector, limit=50, score_threshold=0.2)
    if not results:
        return []

    # Aggregate per position_id → max similarity score
    position_scores = defaultdict(float)
    for r in results:
        pos_id = r["payload"].get("position_id")
        if pos_id is not None:
            position_scores[pos_id] = max(position_scores[pos_id], r["score"])

    # Exclude the candidate's own applied position
    try:
        app = Application.objects.using("recruitment").get(pk=application_id)
        position_scores.pop(app.position_id, None)
    except Application.DoesNotExist:
        pass

    if not position_scores:
        return []

    top_positions = sorted(
        position_scores.items(), key=lambda x: x[1], reverse=True
    )[:TOP_N]

    positions_context = [
        {
            "position_id": pos_id,
            "position_name": _get_position_name(pos_id),
            "similarity_score": round(sim, 4),
        }
        for pos_id, sim in top_positions
    ]

    llm_result = call_llm_json(alternative_position_prompt(cv_text, positions_context))
    llm_alts = llm_result.get("alternative_positions", [])

    saved = []
    for rank, item in enumerate(llm_alts[:TOP_N], start=1):
        pos_id = item.get("position_id")
        if pos_id is None:
            continue
        sim_score = position_scores.get(pos_id, 0.0)
        AlternativePosition.objects.using("recruitment").create(
            application_id=application_id,
            position_id=pos_id,
            similarity_score=round(sim_score, 4),
            reasoning=item.get("fit_reasoning", ""),
            rank=rank,
        )
        saved.append({
            "position_id": pos_id,
            "position_name": _get_position_name(pos_id),
            "similarity_score": round(sim_score, 4),
            "reasoning": item.get("fit_reasoning", ""),
            "rank": rank,
        })

    return saved


def _serialize_cv(cv_refined):
    """Convert cv_refined to narrative text for embedding query."""
    profile = cv_refined.get("profile", {})
    skills = cv_refined.get("skills", {})
    experience = cv_refined.get("experience", [])
    education = cv_refined.get("education", [])

    parts = []
    if profile.get("summary"):
        parts.append(f"Summary: {profile['summary']}")

    hard = skills.get("hard_skills", []) + skills.get("tools_and_technologies", [])
    if hard:
        parts.append(f"Technical Skills: {', '.join(hard)}")

    soft = skills.get("soft_skills", [])
    if soft:
        parts.append(f"Soft Skills: {', '.join(soft)}")

    for exp in experience[:3]:
        parts.append(f"Experience: {exp.get('title', '')} at {exp.get('company', '')}")

    for edu in education[:2]:
        parts.append(
            f"Education: {edu.get('degree', '')} {edu.get('field_of_study', '')} "
            f"from {edu.get('institution', '')}"
        )

    return "\n".join(parts)


def _get_position_name(position_id):
    try:
        return Position.objects.using("recruitment").get(pk=position_id).name
    except Exception:
        return f"Position {position_id}"
