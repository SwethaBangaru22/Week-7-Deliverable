"""Resume -> structured profile + embedding.

    extract_text -> split_sections -> regex contacts
                 -> GLiNER per section (header / experience / education)
                 -> date ranges -> experience entries + total_years
                 -> skills gazetteer over the whole text
                 -> canonical profile text -> bge-small embedding

Everything model-backed is injectable so the pipeline can be tested with stubs.
"""

from __future__ import annotations

import re
import threading
from dataclasses import dataclass, field
from datetime import date
from typing import Protocol, Sequence

from app.extract import extract_text
from app.ner import Entity, extract_email, extract_phone, get_entity_extractor
from app.normalize import DateRange, find_date_ranges, normalize_phone, total_years
from app.sections import split_sections
from app.skills import SkillCatalog, get_skill_catalog
from app.embed import get_embedder


class Extractor(Protocol):
    def extract(self, text: str, labels: Sequence[str] = ...) -> list[Entity]: ...


class EmbedderLike(Protocol):
    def embed(self, texts: Sequence[str]) -> list[list[float]]: ...


@dataclass
class Experience:
    title: str | None
    company: str | None
    start: str | None
    end: str | None


@dataclass
class Education:
    degree: str | None
    institution: str | None
    year: str | None


@dataclass
class ParsedResume:
    name: str | None = None
    email: str | None = None
    phone: str | None = None
    location: str | None = None
    skills: list[str] = field(default_factory=list)
    experience: list[Experience] = field(default_factory=list)
    education: list[Education] = field(default_factory=list)
    total_years: float | None = None
    summary_text: str = ""
    raw_text: str = ""
    embedding: list[float] = field(default_factory=list)
    parse_confidence: float = 0.0
    needs_ocr: bool = False


# Torch models are shared process-wide; serialise inference to bound memory and
# avoid thread-safety surprises under concurrent requests.
_model_lock = threading.Lock()

_YEAR = re.compile(r"\b(19[5-9]\d|20\d\d)\b")
_NAME_LINE = re.compile(r"^[A-ZÀ-ɏ][\wÀ-ɏ'.-]+(?:\s+[A-ZÀ-ɏ][\wÀ-ɏ'.-]+){1,3}$")


def _best(entities: list[Entity], label: str) -> Entity | None:
    cands = [e for e in entities if e.label == label]
    return max(cands, key=lambda e: e.score) if cands else None


def _line_bounds(text: str, pos: int) -> tuple[int, int]:
    start = text.rfind("\n", 0, pos) + 1
    end = text.find("\n", pos)
    return start, len(text) if end == -1 else end


def _window(text: str, pos: int, lines_before: int, lines_after: int) -> tuple[int, int]:
    """Character window covering `lines_before` lines above and `lines_after` below pos's line."""
    start, end = _line_bounds(text, pos)
    for _ in range(lines_before):
        if start == 0:
            break
        start, _ = _line_bounds(text, start - 1)
    for _ in range(lines_after):
        if end >= len(text):
            break
        _, end = _line_bounds(text, end + 1)
    return start, end


def _first_in(entities: list[Entity], label: str, lo: int, hi: int, near: int) -> Entity | None:
    cands = [e for e in entities if e.label == label and lo <= e.start < hi]
    # Closest to the date line wins; ties go to the higher score.
    return min(cands, key=lambda e: (abs(e.start - near), -e.score)) if cands else None


def _clean(s: str | None) -> str | None:
    if s is None:
        return None
    s = s.strip(" \t,;|-–—:•")
    return s or None


# ", CA" / ", UK" / ", Ontario" / ", United Kingdom" directly after a city.
_REGION_TAIL = re.compile(r"\s*,\s*(?:[A-Z]{2,3}\b|[A-Z][a-z]+(?:\s[A-Z][a-z]+)?)")


def _location(header: str, entities: list[Entity]) -> str | None:
    """GLiNER tends to return the city alone; extend it with the region that follows on the same line."""
    loc = _best(entities, "location")
    if not loc:
        return None
    end = loc.end
    line_end = _line_bounds(header, loc.start)[1]
    tail = _REGION_TAIL.match(header, end, line_end)
    if tail and "," not in loc.text:
        end = tail.end()
    return _clean(header[loc.start:end])


def _name(header: str, entities: list[Entity]) -> str | None:
    top = [e for e in entities if e.label == "person" and e.start < 300]
    if top:
        return _clean(max(top, key=lambda e: e.score).text)
    for line in header.splitlines()[:5]:  # fallback: a short, capitalised first line
        line = line.strip()
        if _NAME_LINE.match(line) and "@" not in line:
            return line
    return None


def _experience(section: str, entities: list[Entity]) -> tuple[list[Experience], list[DateRange]]:
    ranges = find_date_ranges(section)
    entries: list[Experience] = []
    for i, r in enumerate(ranges):
        lo, hi = _window(section, r.span[0], lines_before=2, lines_after=1)
        if i > 0:  # never reach back into the previous entry's date line
            lo = max(lo, _line_bounds(section, ranges[i - 1].span[0])[1])
        if i + 1 < len(ranges):
            hi = min(hi, _line_bounds(section, ranges[i + 1].span[0])[0])
        title = _first_in(entities, "job title", lo, hi, r.span[0])
        company = _first_in(entities, "organization", lo, hi, r.span[0])
        entries.append(
            Experience(
                title=_clean(title.text) if title else None,
                company=_clean(company.text) if company else None,
                start=r.start,
                end=r.end,
            )
        )
    return entries, ranges


def _education(section: str, entities: list[Entity]) -> list[Education]:
    degrees = [e for e in entities if e.label == "degree"]
    schools = [e for e in entities if e.label in ("university", "organization")]
    anchors = degrees or [e for e in schools if e.label == "university"]
    out: list[Education] = []
    used: set[int] = set()
    for d in anchors:
        lo, hi = _window(section, d.start, lines_before=1, lines_after=1)
        line_lo, line_hi = _line_bounds(section, d.start)
        school = None
        if d.label == "degree":
            near = [s for s in schools if lo <= s.start < hi and id(s) not in used]
            # Same line as the degree beats any neighbouring line; then prefer a
            # "university" label over a generic organization; then the closest.
            near.sort(
                key=lambda s: (
                    not (line_lo <= s.start < line_hi),
                    s.label != "university",
                    abs(s.start - d.start),
                )
            )
            school = near[0] if near else None
            if school:
                used.add(id(school))
        years = _YEAR.findall(section[line_lo:line_hi]) or _YEAR.findall(section[lo:hi])
        out.append(
            Education(
                degree=_clean(d.text) if d.label == "degree" else None,
                institution=_clean((school or d).text) if (school or d.label == "university") else None,
                year=max(years) if years else None,
            )
        )
    return out


def build_profile_text(p: ParsedResume) -> str:
    """Canonical text that gets embedded. Name/contact are left out on purpose:
    they carry no job-fit signal and would only add noise (and bias) to the vector."""
    parts: list[str] = []
    if p.experience and p.experience[0].title:
        parts.append(f"Current role: {p.experience[0].title}.")
    if p.skills:
        parts.append("Skills: " + ", ".join(p.skills) + ".")
    roles = [
        f"{e.title or 'Role'}" + (f" at {e.company}" if e.company else "") + f" ({e.start or '?'} to {e.end or 'present'})"
        for e in p.experience
    ]
    if roles:
        parts.append("Experience: " + "; ".join(roles) + ".")
    if p.total_years is not None:
        parts.append(f"Total experience: {p.total_years} years.")
    edu = [", ".join(x for x in (e.degree, e.institution) if x) for e in p.education]
    edu = [e for e in edu if e]
    if edu:
        parts.append("Education: " + "; ".join(edu) + ".")
    return " ".join(parts)


def _confidence(p: ParsedResume) -> float:
    checks = [
        (0.2, bool(p.name)),
        (0.2, bool(p.email)),
        (0.2, len(p.skills) >= 3),
        (0.25, any(e.title for e in p.experience)),
        (0.15, bool(p.education)),
    ]
    return round(sum(w for w, ok in checks if ok), 2)


def parse_resume(
    pdf_bytes: bytes,
    *,
    today: date | None = None,
    extractor: Extractor | None = None,
    embedder: EmbedderLike | None = None,
    catalog: SkillCatalog | None = None,
) -> ParsedResume:
    today = today or date.today()
    ex = extract_text(pdf_bytes)
    result = ParsedResume(raw_text=ex.text, needs_ocr=ex.needs_ocr)
    if ex.needs_ocr or not ex.text.strip():
        result.needs_ocr = True
        return result

    extractor = extractor or get_entity_extractor()
    embedder = embedder or get_embedder()
    catalog = catalog or get_skill_catalog()

    sections = split_sections(ex.text)
    header = sections.get("header", ex.text[:600])

    with _model_lock:
        header_ents = extractor.extract(header, labels=("person", "location"))
        exp_text = sections.get("experience", "")
        exp_ents = extractor.extract(exp_text, labels=("job title", "organization")) if exp_text else []
        edu_text = sections.get("education", "")
        edu_ents = (
            extractor.extract(edu_text, labels=("degree", "university", "organization")) if edu_text else []
        )

    result.name = _name(header, header_ents)
    result.email = extract_email(ex.text)
    phone = extract_phone(header) or extract_phone(ex.text)
    result.phone = normalize_phone(phone) if phone else None
    result.location = _location(header, header_ents)

    result.experience, ranges = _experience(exp_text, exp_ents)
    result.total_years = total_years([(r.start, r.end) for r in ranges], today)
    result.education = _education(edu_text, edu_ents)
    result.skills = catalog.match(ex.text)

    result.summary_text = build_profile_text(result)
    with _model_lock:
        result.embedding = embedder.embed([result.summary_text or ex.text[:2000]])[0]
    result.parse_confidence = _confidence(result)
    return result
