import logging
import asyncio
from typing import Optional
from fastapi import APIRouter, File, UploadFile, Form, HTTPException, Request
from backend.model.schema import AnalysisResponse, ComponentScores, JDComparison, IssueDetail, SkillValidationDetails
from backend.services.resume_parse import parse_resume_file, FileValidationError, FileParsingError
from backend.services.groq_parser import parse_resume, parse_job_description
from backend.services.ats_score import (
    calculate_overall_score, detect_location_info, validate_skills_with_projects,
    generate_strengths, generate_critical_issues, generate_improvements,
    _generate_score_interpretation
)
from backend.services.feedback_engine import analyze_issues, generate_issues_summary
from backend.services.jd_match import compare_resume_with_jd
from backend.utils.file_utils import (
    get_default_grammar_results, get_default_location_results,
    get_default_skill_validation_results, get_default_jd_comparison_results
)
from concurrent.futures import ThreadPoolExecutor

logger = logging.getLogger('ats_resume_score')
router = APIRouter()
_executor = ThreadPoolExecutor(max_workers=2)


def get_spacy_model(request: Request):
    return request.app.state.spacy_model


def get_embedder(request: Request):
    return request.app.state.embeder


EMPTY_PARSE = {
    "name": "", "email": None, "phone": None, "linkedin": None, "github": None,
    "professional_summary": "", "skills": [], "experience": [], "education": [],
    "certifications": [], "projects": [], "action_verbs": [], "keywords": [],
}


@router.get("/health")
async def health_check():
    return {"status": "ok"}


@router.post("/analyze")
async def analyze_resume(
    request: Request,
    file: UploadFile = File(...),
    job_description: Optional[str] = Form(None),
):
    nlp = get_spacy_model(request)
    embedder = get_embedder(request)

    file_data = await file.read()

    try:
        text, metadata = parse_resume_file(file_data, file.filename)
    except (FileValidationError, FileParsingError) as e:
        raise HTTPException(status_code=400, detail=str(e))

    parsed = EMPTY_PARSE.copy()
    try:
        loop = asyncio.get_event_loop()
        parsed = await loop.run_in_executor(_executor, parse_resume, text)
    except Exception as e:
        logger.warning(f"Groq parsing failed: {e}")

    skills = parsed.get("skills", [])
    keywords = parsed.get("keywords", [])
    action_verbs = parsed.get("action_verbs", [])
    projects = parsed.get("projects", [])
    experience = parsed.get("experience", [])

    contact_info = {
        "email": parsed.get("email"),
        "phone": parsed.get("phone"),
        "linkedin": parsed.get("linkedin"),
        "github": parsed.get("github"),
    }

    grammar_results = get_default_grammar_results()
    location_results = detect_location_info(text, nlp)

    skill_validation_results = get_default_skill_validation_results()
    if skills:
        try:
            skill_validation_results = validate_skills_with_projects(
                skills, projects, experience, embedder, threshold=0.6
            )
        except Exception as e:
            logger.warning(f"Skill validation failed: {e}")

    jd_parsed = None
    jd_comparison = None
    jd_keywords = None

    if job_description and job_description.strip():
        try:
            loop = asyncio.get_event_loop()
            jd_parsed = await loop.run_in_executor(_executor, parse_job_description, job_description)
            jd_keywords = jd_parsed.get("keywords", [])
        except Exception as e:
            logger.warning(f"JD parsing failed: {e}")

        if jd_parsed:
            try:
                jd_raw = compare_resume_with_jd(
                    resume_text=text,
                    resume_keywords=keywords,
                    resume_skills=skills,
                    jd_text=job_description,
                    jd_keywords=jd_keywords or [],
                    embedder=embedder,
                    nlp=nlp,
                )
                jd_comparison = JDComparison(
                    match_percentage=jd_raw["match_percentage"],
                    semantic_similarity=jd_raw["semantic_similarity"],
                    matched_keywords=jd_raw["matched_keywords"],
                    missing_keywords=jd_raw["missing_keywords"],
                    skills_gap=jd_raw["skills_gap"],
                )
            except Exception as e:
                logger.warning(f"JD comparison failed: {e}")

    score_results = calculate_overall_score(
        text=text,
        parsed_resume=parsed,
        skills=skills,
        keywords=keywords,
        action_verbs=action_verbs,
        skill_validation_results=skill_validation_results,
        grammar_results=grammar_results,
        location_results=location_results,
        jd_keywords=jd_keywords,
    )

    detected_issues = analyze_issues(
        resume_text=text,
        parsed_resume=parsed,
        skills=skills,
        projects=projects,
        action_verbs=action_verbs,
        skill_validation=skill_validation_results,
        scores=score_results,
        contact_info=contact_info,
    )

    issues_summary = generate_issues_summary(detected_issues)
    strengths = generate_strengths(score_results, skill_validation_results, grammar_results)
    critical_issues = generate_critical_issues(score_results, grammar_results, location_results)
    improvements = generate_improvements(score_results, skill_validation_results)
    interpretation = _generate_score_interpretation(score_results["overall_score"])

    matched_kw = []
    missing_kw = []
    if jd_comparison:
        matched_kw = jd_comparison.matched_keywords
        missing_kw = jd_comparison.missing_keywords

    component_scores = ComponentScores(
        formatting=score_results["formatting_score"],
        keywords=score_results["keywords_score"],
        content=score_results["content_score"],
        skill_validation=score_results["skill_validation_score"],
        ats_compatibility=score_results["ats_compatibility_score"],
    )

    validated_list = []
    for vs in skill_validation_results.get("validated_skills", []):
        validated_list.append({
            "skill": vs.get("skill", ""),
            "projects": vs.get("projects", []),
        })

    skill_val_details = SkillValidationDetails(
        validated=validated_list,
        unvalidated=skill_validation_results.get("unvalidated_skills", []),
        total=len(skills),
        validated_count=len(skill_validation_results.get("validated_skills", [])),
        validation_pct=skill_validation_results.get("validation_percentage", 0.0) * 100,
    )

    return AnalysisResponse(
        ats_score=score_results["overall_score"],
        component_scores=component_scores,
        issues_summary=issues_summary,
        detailed_feedback=detected_issues,
        jd_match_analysis=jd_comparison,
        skill_validation_details=skill_val_details,
        keyword_match=score_results["keywords_score"],
        missing_keywords=missing_kw,
        matched_keywords=matched_kw,
        suggestions=improvements,
        strengths=strengths,
        critical_issues=critical_issues,
        skills=skills,
        jd_comparison=jd_comparison,
        warnings=[],
        interpretation=interpretation,
    )
