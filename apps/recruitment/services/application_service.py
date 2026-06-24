import logging

from django.utils import timezone

from ..models import Candidate, Application, CvProfile, InitialScreeningResult, Position
from .llm_service import call_pdf_llm_json, call_llm_json
from .embedding_service import get_embedding
from .qdrant_service import search_knowledge_base
from .prompt_service import cv_extraction_prompt, cv_evaluation_prompt

logger = logging.getLogger(__name__)

ALL_KB_CATEGORIES = ["job_description", "competency", "requirement", "evaluation_criteria"]


def process_application(biodata, pdf_bytes):
    """
    Submit lamaran + initial screening pipeline.

    1. Create Candidate + Application records
    2. Extract CV from PDF via Gemini multimodal (fallback: text extraction → MiniMax)
    3. Save CvProfile with cv_refined JSON
    4. RAG retrieval for position context (all 4 categories)
    5. LLM evaluation → cv_match_score + reasoning
    6. Save InitialScreeningResult
    7. Update application status

    CV bytes are never embedded or upserted to Qdrant.
    Returns dict with application_id and screening results.
    """
    position_id = int(biodata["position_id"])

    candidate = Candidate.objects.using("recruitment").create(
        full_name=biodata["full_name"],
        email=biodata["email"],
        phone=biodata.get("phone", ""),
        address=biodata.get("address", ""),
    )

    application = Application.objects.using("recruitment").create(
        candidate_id=candidate.id,
        position_id=position_id,
        status="pending",
        applied_at=timezone.now(),
    )

    try:
        # Extract CV — PDF goes to Gemini directly, never to Qdrant
        cv_refined = call_pdf_llm_json(pdf_bytes, cv_extraction_prompt())

        CvProfile.objects.using("recruitment").create(
            application_id=application.id,
            cv_refined=cv_refined,
        )

        position_name = _get_position_name(position_id)
        rag_context = _retrieve_rag_context(cv_refined, position_id)

        eval_result = call_llm_json(
            cv_evaluation_prompt(cv_refined, position_name, rag_context)
        )

        initial_score = float(eval_result.get("cv_match_score", 0))

        InitialScreeningResult.objects.using("recruitment").create(
            application_id=application.id,
            initial_score=initial_score,
            reasoning=eval_result.get("reasoning", ""),
            strengths=eval_result.get("strengths", []),
            areas_of_concern=eval_result.get("areas_of_concern", []),
        )

        application.status = "screened"
        application.save(using="recruitment")

        return {
            "application_id": application.id,
            "candidate_id": candidate.id,
            "cv_match_score": initial_score,
            "reasoning": eval_result.get("reasoning", ""),
            "strengths": eval_result.get("strengths", []),
            "areas_of_concern": eval_result.get("areas_of_concern", []),
        }

    except Exception:
        application.status = "failed"
        application.save(using="recruitment")
        raise


def _get_position_name(position_id):
    try:
        return Position.objects.using("recruitment").get(pk=position_id).name
    except Position.DoesNotExist:
        return f"Position {position_id}"


def _retrieve_rag_context(cv_refined, position_id):
    """
    Embed a short CV summary to retrieve relevant knowledge base context.
    The embedding is ephemeral — used for search only, never upserted.
    """
    profile = cv_refined.get("profile", {})
    skills = cv_refined.get("skills", {})
    query_text = " ".join([
        profile.get("summary", ""),
        " ".join(skills.get("hard_skills", [])),
        " ".join(skills.get("tools_and_technologies", [])),
    ]).strip()

    if not query_text:
        return ""

    try:
        vector = get_embedding(query_text)
        if not vector:
            return ""
        results = search_knowledge_base(
            vector, position_id, categories=ALL_KB_CATEGORIES, limit=10
        )
        return "\n---\n".join(r["payload"].get("text", "") for r in results)
    except Exception as e:
        logger.warning("RAG retrieval failed: %s", e)
        return ""
