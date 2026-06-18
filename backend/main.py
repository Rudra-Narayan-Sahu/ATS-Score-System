import os
import ssl

try:
    _create_unverified_https_context = ssl._create_unverified_context
except AttributeError:
    pass
else:
    ssl._create_default_https_context = _create_unverified_https_context

os.environ["CURL_CA_BUNDLE"] = ""
os.environ["REQUESTS_CA_BUNDLE"] = ""
os.environ["HF_HUB_DISABLE_SSL_VERIFY"] = "1"
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from backend.api.routes import router

from backend.core.config import(
    APP_TITLE,
    APP_VERSION,
    APP_DESCRIPTION,
    ALLOWED_ORIGINS,
    SPACY_MODEL,
    SPACY_MODEL_SEC,
    SENTENCE_TRANSFORMER_MODEL,
)

logger = logging.getLogger('ats_resume_score')
@asynccontextmanager

async def lifespan(app: FastAPI):
    logger.info("Starting up the application...")
    logger.info(f"Loading spaCy model: {SPACY_MODEL}")
    import spacy
    try:
        app.state.spacy_model = spacy.load(SPACY_MODEL)
        logger.info(f"Successfully loaded spaCy model: {SPACY_MODEL}")

    except OSError as e:
        logger.error(f"Error loading spaCy model '{SPACY_MODEL}': {e}")
        app.state.spacy_model = spacy.load(SPACY_MODEL_SEC)
        logger.info(f"Loaded fallback spaCy model: {SPACY_MODEL_SEC}")
    logger.info(f"Loading sentence transformer model: {SENTENCE_TRANSFORMER_MODEL}")
    from sentence_transformers import SentenceTransformer
    try:
        app.state.embeder = SentenceTransformer(SENTENCE_TRANSFORMER_MODEL)
        logger.info(f"Successfully loaded sentence transformer")
        logger.info("all model loaded successfully...")
    except Exception as e:
        logger.error(f"Error loading sentence transformer model '{SENTENCE_TRANSFORMER_MODEL}': {e}")
        raise RuntimeError(f"Failed to load sentence transformer model '{SENTENCE_TRANSFORMER_MODEL}'") from e
    yield
    logger.info("Shutting down the application...")

app=FastAPI(
    title=APP_TITLE,
    version=APP_VERSION,
    description=APP_DESCRIPTION,
    lifespan=lifespan,
    docs_url="/docs",
    redoc_url="/redoc"
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_methods=["*"],
    allow_headers=["*"],
    allow_credentials=True
)
app.include_router(router=router, prefix="/api/v1")

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "backend.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )


