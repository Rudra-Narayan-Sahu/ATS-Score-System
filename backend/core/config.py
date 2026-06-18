from pathlib import Path
import os
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

APP_TITLE = "ATS System"
APP_VERSION = "1.0.0"
APP_DESCRIPTION = "An Applicant Tracking System (ATS) for managing job applications and candidate information."

ALLOWED_ORIGINS = ["http://localhost:3000", "http://127.0.0.1:8000/", "http://localhost:8000/"]
MAX_FILESIZE = 5
MAX_FILE_SIZE_BYTE = MAX_FILESIZE * 1024 * 1024  # 5 MB

SUPPORTED_FILE_TYPES = ["application/pdf", "application/msword", "application/msword", "application/vnd.openxmlformats-officedocument.wordprocessingml.document"]

SUPPORTED_FILE_EXTENSIONS = [".pdf", ".doc", ".docx"]

SPACY_MODEL = "en_core_web_md"
SPACY_MODEL_SEC="en_core_web_sm"
SENTENCE_TRANSFORMER_MODEL = os.getenv("SENTENCE_TRANSFORMER_MODEL", "all-MiniLM-L6-v2")

SCORE_WEIGHT={
    "formating":20,
    "keyword":25,
    "content":25,
    "skill_validation":15,
    "ats_compatibility":15
}

JD_KEYWORD_WEIGHT=0.6
JD_SYMENTRIC_WEIGHT=0.4

GROQ_API_URL = os.getenv("GROQ_API_URL")

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_KEY")