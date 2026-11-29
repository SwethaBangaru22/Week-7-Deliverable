"""Recruiting Swarm parser service.

Stateless: it never touches the database. The web app (Inngest agents) sends
resume URLs / JD text in and receives structured JSON + embeddings back.

    POST /parse  {resume_url}  -> profile fields + 384-d embedding
    POST /embed  {texts: [..]} -> 384-d embeddings (JDs, re-embeds)
    GET  /health               -> liveness + model contract
"""

import hmac
import logging
from contextlib import asynccontextmanager
from datetime import date
from typing import Annotated

from fastapi import Depends, FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field, HttpUrl

from app.config import Settings, get_settings
from app.fetch import FetchError, fetch_resume

log = logging.getLogger("parser")


@asynccontextmanager
async def lifespan(_: FastAPI):
    if get_settings().warmup_on_start:
        from app.embed import warmup  # heavy import; keep it out of module import time
        from app.skills import get_skill_catalog

        log.info("warming up models")
        warmup()  # GLiNER + bge-small
        get_skill_catalog().match("warmup: Python")  # builds the spaCy matcher (non-empty text required)
    yield


app = FastAPI(title="Recruiting Swarm Parser", version="0.2.0", lifespan=lifespan)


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
    embedding: list[float]  # empty when needs_ocr
    parse_confidence: float = Field(ge=0, le=1)
    needs_ocr: bool = False  # image-only PDF; recruiter must fill fields manually


class EmbedRequest(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


class EmbedResponse(BaseModel):
    model: str
    dimensions: int
    embeddings: list[list[float]]


# ------------------------------------------------------------------ routes
# Sync handlers: FastAPI runs them in its threadpool, so CPU-bound model work
# does not block the event loop.


@app.get("/health")
def health(settings: Annotated[Settings, Depends(get_settings)]) -> dict:
    return {
        "status": "ok",
        "embedding_model": settings.embedding_model,
        "embedding_dimensions": settings.embedding_dimensions,
        "ner_model": settings.gliner_model,
        "auth": "enabled" if settings.parser_api_key else "disabled",
    }


@app.post("/parse", response_model=ParseResponse, dependencies=[Depends(require_api_key)])
def parse(req: ParseRequest, settings: Annotated[Settings, Depends(get_settings)]) -> ParseResponse:
    from app.pipeline import parse_resume

    try:
        pdf = fetch_resume(str(req.resume_url), settings)
        parsed = parse_resume(pdf, today=date.today())
    except FetchError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc
    except ValueError as exc:  # not a PDF / encrypted, raised by extract_text
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc)) from exc

    return ParseResponse(
        name=parsed.name,
        email=parsed.email,
        phone=parsed.phone,
        location=parsed.location,
        skills=parsed.skills,
        experience=[ExperienceEntry(**vars(e)) for e in parsed.experience],
        education=[EducationEntry(**vars(e)) for e in parsed.education],
        total_years=parsed.total_years,
        summary_text=parsed.summary_text,
        raw_text=parsed.raw_text,
        embedding=parsed.embedding,
        parse_confidence=parsed.parse_confidence,
        needs_ocr=parsed.needs_ocr,
    )


@app.post("/embed", response_model=EmbedResponse, dependencies=[Depends(require_api_key)])
def embed(req: EmbedRequest, settings: Annotated[Settings, Depends(get_settings)]) -> EmbedResponse:
    from app.embed import get_embedder

    vectors = get_embedder().embed(req.texts)
    return EmbedResponse(
        model=settings.embedding_model,
        dimensions=settings.embedding_dimensions,
        embeddings=vectors,
    )
