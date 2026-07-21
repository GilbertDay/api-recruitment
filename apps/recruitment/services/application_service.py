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


def extract_cv(pdf_bytes):
    """
    Kirim PDF ke Gemini → return structured JSON.
    Tidak simpan ke DB — hanya untuk autocomplete form di FE.
    """
    return call_pdf_llm_json(pdf_bytes, cv_extraction_prompt())


def process_application(biodata, cv_data):
    """
    Submit lamaran + initial screening pipeline.

    1. Create Candidate + Application records
    2. Save CvProfile dari cv_data (structured JSON dari FE)
    3. RAG retrieval for position context (all 4 categories)
    4. LLM evaluation → cv_match_score + reasoning
    5. Save InitialScreeningResult
    6. Update application stage_status

    cv_data: structured JSON matching skema LLM output (dikirim FE, bukan diproses ulang).
    CV bytes tidak pernah di-embed atau di-upsert ke Qdrant.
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
        transformed = _transform_cv_data(cv_data)

        CvProfile.objects.using("recruitment").create(
            id=uuid.uuid4(),
            application_id=application.id,
            structured_data=cv_data,
            education_history=transformed["education_history"],
            work_history=transformed["work_history"],
            skills=transformed["skills"],
            processed_at=timezone.now(),
        )

        position_name = _get_position_name(position_id)
        rag_context = _retrieve_rag_context(cv_data, transformed, position_id)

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


def _transform_cv_data(cv_data):
    """Convert LLM output (profile/education/experience/skills keys) to CvProfile text fields."""
    edu_lines = []
    for e in cv_data.get("education", []):
        header = " — ".join(filter(None, [e.get("institution"), e.get("field_of_study"), e.get("degree")]))
        period = e.get("period", "")
        line = f"{header} | {period}" if period else header
        details = "\n".join(f"  - {d}" for d in (e.get("details") or []))
        edu_lines.append(f"{line}\n{details}".strip())

    work_lines = []
    for w in cv_data.get("experience", []):
        header = " — ".join(filter(None, [w.get("title"), w.get("company"), w.get("location")]))
        period = w.get("period", "")
        line = f"{header} | {period}" if period else header
        details = "\n".join(f"  - {d}" for d in (w.get("details") or []))
        work_lines.append(f"{line}\n{details}".strip())

    skills_dict = cv_data.get("skills", {})
    all_skills = (
        skills_dict.get("hard_skills", [])
        + skills_dict.get("tools_and_technologies", [])
        + skills_dict.get("soft_skills", [])
    )

    return {
        "education_history": "\n\n".join(edu_lines) or None,
        "work_history": "\n\n".join(work_lines) or None,
        "skills": ", ".join(filter(None, all_skills)) or None,
    }


def _get_position_name(position_id):
    try:
        return Position.objects.using("recruitment").get(pk=position_id).name
    except Position.DoesNotExist:
        return f"Position {position_id}"


def _retrieve_rag_context(cv_data, transformed, position_id):
    query_parts = filter(None, [
        cv_data.get("profile", {}).get("summary", ""),
        transformed["skills"],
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
