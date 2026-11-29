"""Split normalised resume text into sections by heading lines.

Everything before the first recognised heading is "header" (name, contact).
A heading is a short line that, after lower-casing, dropping a trailing colon
and collapsing letter-spacing ("E X P E R I E N C E"), matches a known
synonym. "Contact" style headings map back into "header"; well-known headings
that are none of the main sections (Languages, Interests, Awards, ...) go to
"other". Repeated sections are concatenated in document order.

Inline headings ("Skills: Python, Go") are recognised for the main sections:
the rest of the line becomes section content. Inside experience/projects an
inline "Technologies: ..." / "Tools: ..." line is left in place, because tech
stack lines under a job belong to that job.
"""

from __future__ import annotations

import re

__all__ = ["SECTION_KEYS", "split_sections", "match_heading"]

SECTION_KEYS = ("header", "summary", "experience", "education", "skills", "projects", "certifications", "other")

_SYNONYMS: dict[str, tuple[str, ...]] = {
    "header": (
        "contact", "contacts", "contact info", "contact information", "contact details", "personal details",
        "personal information", "personal info",
    ),
    "summary": (
        "summary", "professional summary", "career summary", "executive summary", "summary of qualifications",
        "profile", "professional profile", "personal profile", "career profile", "objective", "career objective",
        "professional objective", "about", "about me", "overview", "introduction",
    ),
    "experience": (
        "experience", "work experience", "professional experience", "employment history", "employment",
        "work history", "career history", "relevant experience", "industry experience", "experience history",
        "professional background", "positions held",
    ),
    "education": (
        "education", "academic background", "academic history", "academics", "education and training",
        "educational background", "academic qualifications", "education history",
    ),
    "skills": (
        "skills", "technical skills", "core competencies", "competencies", "key skills", "core skills",
        "skills and tools", "skills and technologies", "skill set", "skillset", "technologies", "tech stack",
        "technical expertise", "areas of expertise", "expertise", "tools", "tools and technologies",
        "technical proficiencies", "proficiencies", "programming languages",
    ),
    "projects": (
        "projects", "personal projects", "selected projects", "side projects", "key projects", "academic projects",
        "notable projects", "project experience", "portfolio",
    ),
    "certifications": (
        "certifications", "certification", "certificates", "licenses", "licences", "licenses and certifications",
        "licences and certifications", "certifications and licenses", "certifications and licences",
        "professional certifications", "courses and certifications", "certifications and training",
    ),
    "other": (
        "languages", "spoken languages", "interests", "hobbies", "hobbies and interests", "awards", "honors",
        "honours", "awards and honors", "awards and honours", "achievements", "accomplishments", "publications",
        "references", "volunteer", "volunteering", "volunteer experience", "volunteer work", "activities",
        "extracurricular activities", "leadership", "leadership experience", "memberships",
        "professional affiliations", "affiliations", "patents", "conferences", "talks", "additional information",
    ),
}

_HEADING_TO_KEY: dict[str, str] = {syn: key for key, syns in _SYNONYMS.items() for syn in syns}
# Keys whose headings may carry content on the same line ("Skills: Python, Go").
_INLINE_KEYS = {"summary", "experience", "education", "skills", "projects", "certifications"}

_MAX_HEADING_CHARS = 50
_MAX_HEADING_WORDS = 6
_LETTER_SPACED = re.compile(r"^(?:\w ){2,}\w$")
_DECOR = re.compile(r"^[\s#=*_\-–—|:>•▪●]+|[\s#=*_\-–—|:.]+$")


def _canon(line: str) -> str:
    s = line.strip()
    if _LETTER_SPACED.match(s):
        s = s.replace(" ", "")
    s = _DECOR.sub("", s).lower().replace("&", " and ").replace("/", " and ")
    return re.sub(r"\s+", " ", s).strip()


def match_heading(line: str) -> tuple[str, str] | None:
    """Return (section_key, inline_content) if ``line`` is a section heading, else None."""
    stripped = line.strip()
    if not stripped or len(stripped) > 120:
        return None
    if len(stripped) <= _MAX_HEADING_CHARS and not stripped.startswith("- "):
        canon = _canon(stripped)
        key = _HEADING_TO_KEY.get(canon) if len(canon.split()) <= _MAX_HEADING_WORDS else None
        if key:
            return key, ""
    head, sep, rest = stripped.partition(":")
    if sep and rest.strip() and len(head) <= 40:
        key = _HEADING_TO_KEY.get(_canon(head))
        if key in _INLINE_KEYS:
            return key, rest.strip()
    return None


def split_sections(text: str) -> dict[str, str]:
    """Split resume text into {section_key: content}; only keys with content are returned."""
    parts: dict[str, list[str]] = {}
    current = "header"
    for line in text.splitlines():
        hit = match_heading(line)
        if hit:
            key, inline = hit
            if inline and key == "skills" and current in ("experience", "projects"):
                parts.setdefault(current, []).append(line.strip())  # tech-stack line under a job
                continue
            current = key
            if inline:
                parts.setdefault(current, []).append(inline)
            else:
                parts.setdefault(current, [])
            continue
        parts.setdefault(current, []).append(line.rstrip())

    out: dict[str, str] = {}
    for key in SECTION_KEYS:
        body = re.sub(r"\n{3,}", "\n\n", "\n".join(parts.get(key, []))).strip()
        if body:
            out[key] = body
    return out
