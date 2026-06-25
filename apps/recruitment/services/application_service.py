import logging
import uuid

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
    2. Extract CV from PDF via Gemini multimodal
    3. Save CvProfile (structured_data, education_history, work_history, skills)
    4. RAG retrieval for position context (all 4 categories)
    5. LLM evaluation → cv_match_score + reasoning
    6. Save InitialScreeningResult
    7. Update application stage_status

    CV bytes are never embedded or upserted to Qdrant.
    Returns dict with application_id and screening results.
    """
    position_id = biodata["position_id"]

    candidate = Candidate.objects.using("recruitment").create(
        id=uuid.uuid4(),
        full_name=biodata["full_name"],
        email=biodata["email"],
        phone=biodata.get("phone"),
        social_media_links=biodata.get("social_media_links"),
        created_at=timezone.now(),
    )

    application = Application.objects.using("recruitment").create(
        id=uuid.uuid4(),
        candidate_id=candidate.id,
        position_id=position_id,
        cv_file_path=biodata.get("cv_file_path", ""),
        stage_status="screening",
        applied_at=timezone.now(),
    )

    try:
        # Extract CV — PDF goes to Gemini directly, never to Qdrant
        cv_data = call_pdf_llm_json(pdf_bytes, cv_extraction_prompt())

        CvProfile.objects.using("recruitment").create(
            id=uuid.uuid4(),
            application_id=application.id,
            structured_data=cv_data.get("structured_data", {}),
            education_history=cv_data.get("education_history"),
            work_history=cv_data.get("work_history"),
            skills=cv_data.get("skills"),
            processed_at=timezone.now(),
        )

        position_name = _get_position_name(position_id)
        rag_context = _retrieve_rag_context(cv_data, position_id)

        eval_result = call_llm_json(
            cv_evaluation_prompt(cv_data, position_name, rag_context)
        )

        cv_match_score = float(eval_result.get("cv_match_score", 0))

        InitialScreeningResult.objects.using("recruitment").create(
            id=uuid.uuid4(),
            application_id=application.id,
            cv_match_score=cv_match_score,
            ai_reasoning=eval_result.get("reasoning", ""),
            retrieval_context=eval_result.get("retrieval_context", {}),
            evaluated_at=timezone.now(),
        )

        application.stage_status = "assessment"
        application.save(using="recruitment", update_fields=["stage_status"])

        return {
            "application_id": application.id,
            "candidate_id": candidate.id,
            "cv_match_score": cv_match_score,
            "reasoning": eval_result.get("reasoning", ""),
        }

    except Exception:
        application.stage_status = "rejected"
        application.save(using="recruitment", update_fields=["stage_status"])
        raise


def _get_position_name(position_id):
    try:
        return Position.objects.using("recruitment").get(pk=position_id).name
    except Position.DoesNotExist:
        return f"Position {position_id}"


def _retrieve_rag_context(cv_data, position_id):
    """
    Embed a short CV summary to retrieve relevant knowledge base context.
    The embedding is ephemeral — used for search only, never upserted.
    """
    structured = cv_data.get("structured_data", {})
    query_parts = filter(None, [
        structured.get("summary", ""),
        cv_data.get("skills", ""),
    ])
    query_text = " ".join(query_parts).strip()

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
