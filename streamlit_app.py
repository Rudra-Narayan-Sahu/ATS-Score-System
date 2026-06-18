import os
import sys
import json
from pathlib import Path

import streamlit as st
import requests

# ---------------------------------------------------------------------------
# Page config
# ---------------------------------------------------------------------------
st.set_page_config(
    page_title="ATS Resume Scorer",
    page_icon="📄",
    layout="wide",
    initial_sidebar_state="expanded",
)

API_BASE = os.getenv("API_BASE_URL", "http://localhost:8000/api/v1")

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def call_api(endpoint: str, files=None, data=None) -> dict:
    url = f"{API_BASE}/{endpoint.lstrip('/')}"
    try:
        resp = requests.post(url, files=files, data=data, timeout=120)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.ConnectionError:
        st.error("Cannot connect to backend. Make sure the FastAPI server is running on port 8000.")
        st.info("Run: `uvicorn backend.main:app --reload`")
        return None
    except requests.exceptions.RequestException as e:
        st.error(f"API error: {e}")
        return None


def score_color(s: float) -> str:
    if s >= 80:
        return "#16a34a"
    if s >= 60:
        return "#ca8a04"
    return "#dc2626"


def score_label(s: float) -> str:
    if s >= 90:
        return "Excellent"
    if s >= 80:
        return "Great"
    if s >= 70:
        return "Good"
    if s >= 60:
        return "Fair"
    if s >= 50:
        return "Below Average"
    return "Poor"


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------
st.sidebar.title("📄 ATS Resume Scorer")
st.sidebar.markdown("Upload a resume (PDF/DOCX) and optionally provide a job description to get an ATS compatibility analysis.")

uploaded_file = st.sidebar.file_uploader(
    "Upload Resume",
    type=["pdf", "docx"],
    help="PDF or DOCX file (max 5 MB)",
)

jd_text = st.sidebar.text_area(
    "Job Description (optional)",
    height=200,
    placeholder="Paste the job description here for JD matching analysis...",
)

analyze_btn = st.sidebar.button("Analyze Resume", type="primary", use_container_width=True)

st.sidebar.markdown("---")
st.sidebar.markdown("**How it works**")
st.sidebar.markdown(
    "1. Upload your resume\n"
    "2. Optionally paste a job description\n"
    "3. Click Analyze\n"
    "4. Get ATS score, keyword match, skill validation & detailed feedback"
)

# ---------------------------------------------------------------------------
# Main area
# ---------------------------------------------------------------------------
st.title("ATS Resume Analysis")
st.markdown("Get detailed ATS compatibility scoring, keyword matching, skill validation, and actionable feedback.")

if not uploaded_file:
    st.info("👈 Upload a resume from the sidebar to get started.")

if analyze_btn:
    if not uploaded_file:
        st.warning("Please upload a resume file first.")
    else:
        with st.spinner("Analyzing your resume... This may take a moment."):
            file_bytes = uploaded_file.getvalue()
            files = {"file": (uploaded_file.name, file_bytes, uploaded_file.type)}
            data = {}
            if jd_text and jd_text.strip():
                data["job_description"] = jd_text.strip()

            result = call_api("analyze", files=files, data=data)

        if result is None:
            st.stop()

        # ------------------------------------------------------------------
        # Score card
        # ------------------------------------------------------------------
        ats_score = result.get("ats_score", 0)
        col1, col2, col3 = st.columns([1, 2, 1])
        with col2:
            st.markdown(
                f"""
                <div style="text-align:center; padding:2rem; border-radius:12px; border:2px solid #e2e8f0;">
                    <div style="font-size:4rem; font-weight:900; color:{score_color(ats_score)};">
                        {ats_score:.0f}
                    </div>
                    <div style="font-size:1.2rem; font-weight:600; color:#475569;">
                        {score_label(ats_score)}
                    </div>
                    <div style="font-size:0.9rem; color:#94a3b8; margin-top:0.5rem;">
                        Overall ATS Score
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        st.markdown("---")

        # ------------------------------------------------------------------
        # Component scores
        # ------------------------------------------------------------------
        comp = result.get("component_scores", {})
        st.subheader("Score Breakdown")
        sc1, sc2, sc3, sc4, sc5 = st.columns(5)

        def _gauge(label, score, max_score, col):
            pct = (score / max_score) * 100 if max_score else 0
            col.markdown(
                f"""
                <div style="text-align:center; padding:1rem; border-radius:8px; border:1px solid #e2e8f0;">
                    <div style="font-size:1.8rem; font-weight:800; color:{score_color(pct)};">
                        {score:.0f}/{max_score}
                    </div>
                    <div style="font-size:0.75rem; font-weight:600; color:#64748b; text-transform:uppercase;">
                        {label}
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        _gauge("Formatting", comp.get("formatting", 0), 20, sc1)
        _gauge("Keywords", comp.get("keywords", 0), 25, sc2)
        _gauge("Content", comp.get("content", 0), 25, sc3)
        _gauge("Skill Validation", comp.get("skill_validation", 0), 15, sc4)
        _gauge("ATS Compat", comp.get("ats_compatibility", 0), 15, sc5)

        st.markdown("---")

        # ------------------------------------------------------------------
        # Tabs for detailed sections
        # ------------------------------------------------------------------
        tab_names = ["Interpretation", "Strengths", "Issues", "Suggestions", "Critical Issues"]
        if jd_text and result.get("jd_match_analysis"):
            tab_names.insert(0, "JD Match")

        tabs = st.tabs(tab_names)

        tab_idx = 0

        # JD Match tab
        if "JD Match" in tab_names:
            with tabs[tab_idx]:
                jd = result.get("jd_match_analysis", {})
                if jd:
                    mc1, mc2 = st.columns(2)
                    mc1.metric("Match Percentage", f'{jd.get("match_percentage", 0):.1f}%')
                    mc2.metric("Semantic Similarity", f'{jd.get("semantic_similarity", 0):.2f}')

                    st.markdown("**Matched Keywords**")
                    matched = jd.get("matched_keywords", [])
                    if matched:
                        st.write(", ".join(matched))
                    else:
                        st.info("No keywords matched.")

                    st.markdown("**Missing Keywords**")
                    missing = jd.get("missing_keywords", [])
                    if missing:
                        st.warning(", ".join(missing))
                    else:
                        st.success("No missing keywords!")

                    st.markdown("**Skills Gap**")
                    gap = jd.get("skills_gap", [])
                    if gap:
                        st.error(", ".join(gap))
                    else:
                        st.success("No skills gap detected.")
                else:
                    st.info("JD comparison not available.")
            tab_idx += 1

        # Interpretation tab
        with tabs[tab_idx]:
            st.markdown(result.get("interpretation", ""))
            tab_idx += 1

        # Strengths tab
        with tabs[tab_idx]:
            strengths = result.get("strengths", [])
            if strengths:
                for s in strengths:
                    st.markdown(f"✅ {s}")
            else:
                st.info("No specific strengths detected.")
            tab_idx += 1

        # Issues tab
        with tabs[tab_idx]:
            feedback = result.get("detailed_feedback", [])
            if feedback:
                for issue in feedback:
                    sev = issue.get("severity_level", "Medium")
                    emoji = {"High": "🔴", "Moderate": "🟡", "Low": "🟢"}.get(sev, "⚪")
                    with st.expander(f"{emoji} {issue.get('issue_title', '')} ({sev})"):
                        st.markdown(f"**Explanation:** {issue.get('explanation', '')}")
                        st.markdown(f"**Where:** {issue.get('where_it_appears', '')}")
                        st.markdown(f"**How to fix:** {issue.get('how_to_fix', '')}")
                        actions = issue.get("action_items", [])
                        if actions:
                            st.markdown("**Action items:**")
                            for a in actions:
                                st.markdown(f"- {a}")
                        if issue.get("example_improvement"):
                            st.markdown("**Example:**")
                            st.code(issue["example_improvement"])
            else:
                st.success("No issues found! Your resume looks good.")
            tab_idx += 1

        # Suggestions tab
        with tabs[tab_idx]:
            suggestions = result.get("suggestions", [])
            if suggestions:
                for s in suggestions:
                    st.markdown(f"💡 {s}")
            else:
                st.info("No suggestions at this time.")
            tab_idx += 1

        # Critical Issues tab
        with tabs[tab_idx]:
            critical = result.get("critical_issues", [])
            if critical:
                for c in critical:
                    st.markdown(f"🚨 {c}")
            else:
                st.success("No critical issues detected!")
            tab_idx += 1

        st.markdown("---")

        # ------------------------------------------------------------------
        # Skill Validation Details
        # ------------------------------------------------------------------
        sv = result.get("skill_validation_details")
        if sv:
            st.subheader("Skill Validation Details")
            svc1, svc2, svc3 = st.columns(3)
            svc1.metric("Total Skills", sv.get("total", 0))
            svc2.metric("Validated", sv.get("validated_count", 0))
            svc3.metric("Validation %", f'{sv.get("validation_pct", 0):.1f}%')

            validated = sv.get("validated", [])
            unvalidated = sv.get("unvalidated", [])

            if validated:
                st.markdown("**✅ Validated Skills** (supported by projects/experience)")
                for v in validated:
                    skill_name = v.get("skill", "")
                    projects = v.get("projects", [])
                    proj_str = ", ".join(projects) if projects else "General experience"
                    st.markdown(f"- **{skill_name}** — {proj_str}")

            if unvalidated:
                st.markdown("**❌ Unvalidated Skills** (no supporting evidence)")
                st.warning(", ".join(unvalidated))

        st.markdown("---")

        # ------------------------------------------------------------------
        # Raw JSON (debug)
        # ------------------------------------------------------------------
        with st.expander("View raw API response (debug)"):
            st.json(result)

elif uploaded_file and not analyze_btn:
    st.info("Click **Analyze Resume** in the sidebar to start.")

# ---------------------------------------------------------------------------
# Footer
# ---------------------------------------------------------------------------
st.markdown("---")
st.caption("ATS Resume Scorer — Built with FastAPI + Streamlit")
