"""Recruiting Swarm parser service.

Stateless: it never touches the database. The web app (Inngest agents) sends
resumes / JD text in and receives structured JSON + embeddings back.

Phase 1 ships the service shell (health, auth, contracts). Phase 2 implements
extraction (PyMuPDF), NER (GLiNER + spaCy EntityRuler) and embeddings
(bge-small-en-v1.5) behind the same endpoints.
"""

import hmac
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field, HttpUrl

from app.config import Settings, get_settings

app = FastAPI(title="Recruiting Swarm Parser", version="0.1.0")


def require_api_key(
    settings: Annotated[Settings, Depends(get_settings)],
    x_api_key: Annotated[str | None, Header()] = None,
) -> None:
    if not settings.parser_api_key:
        return  # auth disabled for local dev
    if not x_api_key or not hmac.compare_digest(x_api_key, settings.parser_api_key):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid or missing x-api-key")


# ------------------------------------------------------------------ contracts


class ParseRequest(BaseModel):
    resume_url: HttpUrl = Field(description="Blob URL of the uploaded PDF")


class ExperienceEntry(BaseModel):
    title: str | None = None
    company: str | None = None
    start: str | None = None  # yyyy-mm
    end: str | None = None  # yyyy-mm, null = present


class EducationEntry(BaseModel):
    degree: str | None = None
    institution: str | None = None
    year: str | None = None


class ParseResponse(BaseModel):
    name: str | None
    email: str | None
    phone: str | None
    location: str | None
    skills: list[str]
    experience: list[ExperienceEntry]
    education: list[EducationEntry]
    total_years: float | None
    summary_text: str
    raw_text: str
    embedding: list[float]
    parse_confidence: float = Field(ge=0, le=1)


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


class EmbedResponse(BaseModel):
    model: str
    dimensions: int
    embeddings: list[list[float]]


# ------------------------------------------------------------------ routes


@app.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    return {
        "status": "ok",
        "embedding_model": settings.embedding_model,
        "embedding_dimensions": settings.embedding_dimensions,
        "auth": "enabled" if settings.parser_api_key else "disabled",
    }


@app.post("/parse", response_model=ParseResponse, dependencies=[Depends(require_api_key)])
def parse(_: ParseRequest) -> ParseResponse:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "resume parsing lands in phase 2")


@app.post("/embed", response_model=EmbedResponse, dependencies=[Depends(require_api_key)])
def embed(_: EmbedRequest) -> EmbedResponse:
    raise HTTPException(status.HTTP_501_NOT_IMPLEMENTED, "embeddings land in phase 2")
