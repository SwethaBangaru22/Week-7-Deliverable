"""Skills gazetteer: canonical skill names, aliases, and a spaCy matcher over them.

The gazetteer lives in ``data/skills.jsonl`` (one JSON object per line)::

    {"name": "PostgreSQL", "aliases": ["postgres", "psql"], "category": "database",
     "case_sensitive": false}

Matching is built on ``spacy.blank("en")`` plus an ``entity_ruler`` whose token
patterns use ``LOWER`` for case-insensitive skills and ``ORTH`` for
case-sensitive ones (so "Go", "R", "Excel", "Spark" only match in that exact
capitalised form). Patterns are produced by running every alias through the
same tokenizer used at match time, which is what keeps punctuation-heavy names
such as "C++", "C#", ".NET", "Node.js" and "CI/CD" matching consistently.

A small set of context guards (see ``_GUARDS``) rejects the most common
English-word false positives that survive case sensitivity, e.g. "Go to",
"Excel at", "C-suite", "Ruby Chen".
"""

from __future__ import annotations

import json
import re
import threading
from collections.abc import Iterator
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

import spacy
from spacy.language import Language
from spacy.tokens import Span

DEFAULT_SKILLS_PATH = Path(__file__).resolve().parents[1] / "data" / "skills.jsonl"

_LABEL = "SKILL"

# Separators that glue skills together in resumes ("Node.js/React", "AWS(EC2,S3)",
# "Skills:Python", "Java|Go"). They are spaced out *before* tokenizing, both for
# patterns and for text, so every chunk goes through spaCy's normal prefix /
# suffix rules. (Splitting them as infixes instead is inconsistent: "C#" is one
# token inside "C#/.NET" but two tokens on its own.)
_SEPARATORS = re.compile(r"\s*([/|,;:()\[\]{}<>\"])\s*")

# Characters that are pure layout noise in resume text (bullets, check marks).
_LAYOUT_NOISE = re.compile(r"[•·▪●◦■□►▸✓✔➢❖‣⁃]")
_WHITESPACE = re.compile(r"\s+")
# URLs and e-mail addresses are dropped before matching ("https://..." is not HTTP).
_URLS_EMAILS = re.compile(r"(?:\bhttps?://|\bwww\.)\S+|\S+@\S+\.\w+", re.IGNORECASE)

# Stripped from both ends by canonicalize(); "+", "#" and "." are deliberately
# absent from the leading set so "C++", "C#" and ".NET" survive.
_EDGE_PUNCT = " \t\r\n,;:!?()[]{}\"'`*|•·–—_\\/"


# ---------------------------------------------------------------- data model


@dataclass(frozen=True)
class Skill:
    name: str
    aliases: tuple[str, ...]
    category: str
    case_sensitive: bool

    def surface_forms(self) -> tuple[str, ...]:
        """The canonical name followed by every alias."""
        return (self.name, *self.aliases)


@dataclass(frozen=True)
class _Guard:
    """Context rules for a single ambiguous surface token (matched exactly)."""

    next_words: frozenset[str] = frozenset()  # reject if the next word (lowercased) is one of these
    prev_words: frozenset[str] = frozenset()  # reject if the previous word (lowercased) is one of these
    hyphen: bool = False  # reject when glued to a hyphen ("C-suite", "Go-to", "R-squared")
    name_like: bool = False  # reject next to a Titlecase non-skill word ("Ruby Chen", "Head Chef")
    skip_slash: bool = False  # look past a "/" when checking next_words ("TS/SCI")


def _g(**kw: object) -> _Guard:
    for key in ("next_words", "prev_words"):
        if key in kw:
            kw[key] = frozenset(kw[key])  # type: ignore[arg-type]
    return _Guard(**kw)  # type: ignore[arg-type]


_LETTER_PREV = {
    "vitamin", "grade", "type", "class", "plan", "section", "level", "series", "category",
    "tier", "part", "appendix", "exhibit", "schedule", "form", "model", "building", "block",
    "unit", "phase", "round", "option", "group", "team", "zone", "wing", "floor", "row",
}
_HYPHEN_OK = {"based", "powered", "driven", "native", "first", "centric"}

_GUARDS: dict[str, _Guard] = {
    "Go": _g(
        next_words={
            "to", "ahead", "back", "live", "for", "through", "out", "beyond", "on", "over",
            "into", "with", "the", "a", "an", "get", "above", "after", "down", "up",
            "home", "far", "further", "forward", "green", "global", "public",
        },
        prev_words={"to", "let's", "lets", "on", "the", "a", "will", "can", "must", "should"},
        hyphen=True,
    ),
    "C": _g(prev_words=_LETTER_PREV, next_words={"level", "suite"}, hyphen=True),
    "R": _g(prev_words=_LETTER_PREV, next_words={"&"}, hyphen=True),
    "Excel": _g(
        next_words={"at", "in", "as", "beyond", "with", "under", "when", "while", "through", "by"},
        prev_words={"to", "will", "can", "must"},
    ),
    "Spark": _g(
        next_words={"of", "joy", "interest", "curiosity", "conversations", "innovation", "change", "growth", "plug", "plugs"},
        prev_words={"the", "a", "to", "will", "can"},
    ),
    "Swift": _g(next_words={"delivery", "response", "action", "turnaround", "resolution"}),
    "Rust": _g(next_words={"belt", "removal", "prevention", "proofing"}),
    "TS": _g(next_words={"sci"}, skip_slash=True),
    "RAG": _g(next_words={"status", "statuses", "rating", "ratings", "report", "reports", "reporting", "dashboard"}),
    "Express": _g(
        next_words={"delivery", "mail", "shipping", "entry", "lane", "consent", "written", "interest", "train", "checkout"},
        name_like=True,
    ),
    "Ruby": _g(name_like=True),
    "Julia": _g(name_like=True),
    "Jenkins": _g(name_like=True),
    "Chef": _g(name_like=True),
    "Cassandra": _g(name_like=True),
    "Luigi": _g(name_like=True),
    "Jasmine": _g(name_like=True),
    "SOAP": _g(next_words={"notes", "note", "format", "documentation", "charting"}),
    "Bootstrap": _g(next_words={"funding", "a", "the", "startup", "startups"}),
}

# Titlecase neighbours that do not make "Ruby" / "Julia" look like a person's name.
_ROLE_WORDS = {
    "developer", "developers", "engineer", "engineers", "programmer", "programming",
    "consultant", "architect", "lead", "expert", "specialist", "development", "experience",
    "skills", "stack", "team", "senior", "junior", "principal", "staff", "certified",
    "certification", "pipelines", "pipeline", "server", "jobs", "and", "or", "with",
    "framework", "gems", "gem", "language", "scripting", "cookbooks", "recipes",
}


# ---------------------------------------------------------------- catalog


@dataclass
class SkillCatalog:
    skills: tuple[Skill, ...]
    _by_name: dict[str, Skill] = field(init=False, repr=False)
    _exact: dict[str, str] = field(init=False, repr=False)  # case-sensitive surface -> name
    _lower: dict[str, str] = field(init=False, repr=False)  # lowercased surface -> name
    _nlp: Language | None = field(init=False, default=None, repr=False)
    _single_token_forms: set[str] = field(init=False, default_factory=set, repr=False)
    _lock: threading.Lock = field(init=False, default_factory=threading.Lock, repr=False)

    def __post_init__(self) -> None:
        _validate(self.skills)
        self._by_name = {s.name: s for s in self.skills}
        self._exact, self._lower = {}, {}
        for s in self.skills:
            for form in s.surface_forms():
                if s.case_sensitive:
                    self._exact[form] = s.name
                else:
                    self._lower[form.lower()] = s.name

    # ------------------------------------------------------------ loading

    @classmethod
    def load(cls, path: Path | None = None) -> SkillCatalog:
        """Read and validate a skills.jsonl file (defaults to the shipped gazetteer).

        Raises ``ValueError`` for malformed lines, duplicate names, or an alias
        (compared case-insensitively) claimed by more than one skill.
        """
        path = Path(path) if path is not None else DEFAULT_SKILLS_PATH
        skills: list[Skill] = []
        with path.open(encoding="utf-8") as fh:
            for lineno, line in enumerate(fh, 1):
                line = line.strip()
                if not line:
                    continue
                try:
                    obj = json.loads(line)
                except json.JSONDecodeError as exc:
                    raise ValueError(f"{path.name}:{lineno}: invalid JSON ({exc.msg})") from exc
                skills.append(_skill_from_obj(obj, f"{path.name}:{lineno}"))
        return cls(tuple(skills))

    # ------------------------------------------------------------ lookups

    def __len__(self) -> int:
        return len(self.skills)

    def __contains__(self, name: object) -> bool:
        """True if ``name`` is a canonical skill name (exact spelling). Use
        ``canonicalize`` to resolve aliases."""
        return isinstance(name, str) and name in self._by_name

    def __iter__(self) -> Iterator[Skill]:
        return iter(self.skills)

    def get(self, name: str) -> Skill | None:
        return self._by_name.get(name)

    def categories(self) -> dict[str, list[str]]:
        """Category -> canonical names, both in gazetteer order."""
        out: dict[str, list[str]] = {}
        for s in self.skills:
            out.setdefault(s.category, []).append(s.name)
        return out

    def canonicalize(self, raw: str) -> str | None:
        """Map a single skill mention (name or alias) to its canonical name.

        Honours case sensitivity ("go" -> None, "Go" / "golang" -> "Go") and
        tolerates surrounding punctuation/whitespace ("  postgres, " ->
        "PostgreSQL", "(C++)" -> "C++", "CI / CD" -> "CI/CD").
        """
        if not raw or not isinstance(raw, str):
            return None
        collapsed = _WHITESPACE.sub(" ", raw).strip()
        stripped = collapsed.strip(_EDGE_PUNCT)
        for cand in dict.fromkeys((collapsed, stripped, stripped.rstrip("."), stripped.rstrip(".").strip(_EDGE_PUNCT))):
            if not cand:
                continue
            if cand in self._exact:
                return self._exact[cand]
            hit = self._lower.get(cand.lower())
            if hit:
                return hit
        # Fall back to the tokenizer: accepts spacing variants such as "CI / CD"
        # or "Spring  Boot", but only when one skill covers the whole string.
        if not stripped:
            return None
        doc = self._run(stripped)
        content = [t for t in doc if not t.is_punct]
        if len(doc.ents) == 1 and content:
            ent = doc.ents[0]
            if all(ent.start <= t.i < ent.end for t in content):
                return ent.ent_id_
        return None

    def match(self, text: str) -> list[str]:
        """Canonical skills mentioned anywhere in ``text``: deduped, ordered by first occurrence."""
        if not text:
            return []
        doc = self._run(_URLS_EMAILS.sub(" ", text))
        found: dict[str, None] = {}
        for ent in doc.ents:
            if ent.label_ != _LABEL or self._rejected(ent):
                continue
            found.setdefault(ent.ent_id_, None)
        return list(found)

    # ------------------------------------------------------------ spaCy plumbing

    def _run(self, text: str):
        nlp = self._pipeline()
        text = _prep(text)
        if len(text) >= nlp.max_length:
            nlp.max_length = len(text) + 1
        return nlp(text)

    def _pipeline(self) -> Language:
        if self._nlp is None:
            with self._lock:
                if self._nlp is None:
                    self._nlp = self._build_pipeline()
        return self._nlp

    def _build_pipeline(self) -> Language:
        nlp = spacy.blank("en")
        nlp.max_length = 2_000_000

        patterns: list[dict] = []
        seen: set[tuple] = set()
        for s in self.skills:
            attr = "ORTH" if s.case_sensitive else "LOWER"
            for form in s.surface_forms():
                tokens = [t.text for t in nlp.make_doc(_prep(form)) if not t.is_space]
                if not tokens:
                    continue
                if not s.case_sensitive:
                    tokens = [t.lower() for t in tokens]
                key = (attr, tuple(tokens))
                if key in seen:
                    continue
                seen.add(key)
                patterns.append({"label": _LABEL, "id": s.name, "pattern": [{attr: t} for t in tokens]})

        ruler = nlp.add_pipe("entity_ruler", config={"overwrite_ents": True})
        ruler.add_patterns(patterns)
        self._single_token_forms = {
            key[1][0].lower() for key in seen if len(key[1]) == 1
        }
        return nlp

    def _rejected(self, ent: Span) -> bool:
        if len(ent) != 1:
            return False
        guard = _GUARDS.get(ent.text)
        if guard is None:
            return False
        doc, tok = ent.doc, ent[0]
        prev = doc[tok.i - 1] if tok.i > 0 else None
        nxt = doc[tok.i + 1] if tok.i + 1 < len(doc) else None

        if guard.hyphen:
            if nxt is not None and nxt.text == "-" and not tok.whitespace_:
                after = doc[nxt.i + 1] if nxt.i + 1 < len(doc) else None
                if not (after is not None and not nxt.whitespace_ and after.lower_ in _HYPHEN_OK):
                    return True
            if prev is not None and prev.text == "-" and not prev.whitespace_:
                return True

        if guard.next_words and nxt is not None:
            probe = nxt
            if guard.skip_slash and probe.text == "/" and probe.i + 1 < len(doc):
                probe = doc[probe.i + 1]
            if probe.lower_ in guard.next_words:
                return True

        if guard.prev_words and prev is not None and prev.lower_ in guard.prev_words:
            return True

        if guard.name_like:
            for nb in (prev, nxt):
                if (
                    nb is not None
                    and nb.is_alpha
                    and nb.text[:1].isupper()
                    and nb.lower_ not in _ROLE_WORDS
                    and nb.lower_ not in self._single_token_forms
                ):
                    return True
        return False


# ---------------------------------------------------------------- helpers


def _prep(text: str) -> str:
    """Normalise text identically for patterns and input before tokenizing."""
    text = _LAYOUT_NOISE.sub(" ", text)
    text = _SEPARATORS.sub(lambda m: f" {m.group(1)} ", text)
    return _WHITESPACE.sub(" ", text).strip()


def _skill_from_obj(obj: object, where: str) -> Skill:
    if not isinstance(obj, dict):
        raise ValueError(f"{where}: expected a JSON object")
    name, aliases = obj.get("name"), obj.get("aliases", [])
    category, cs = obj.get("category"), obj.get("case_sensitive", False)
    if not isinstance(name, str) or not name.strip():
        raise ValueError(f"{where}: 'name' must be a non-empty string")
    if not isinstance(aliases, list) or not all(isinstance(a, str) and a.strip() for a in aliases):
        raise ValueError(f"{where}: 'aliases' must be a list of non-empty strings")
    if not isinstance(category, str) or not category.strip():
        raise ValueError(f"{where}: 'category' must be a non-empty string")
    if not isinstance(cs, bool):
        raise ValueError(f"{where}: 'case_sensitive' must be a boolean")
    return Skill(name=name.strip(), aliases=tuple(a.strip() for a in aliases), category=category.strip(), case_sensitive=cs)


def _validate(skills: tuple[Skill, ...]) -> None:
    names: dict[str, list[str]] = {}
    for s in skills:
        names.setdefault(s.name.lower(), []).append(s.name)
    dup_names = sorted(v[0] for v in names.values() if len(v) > 1)
    if dup_names:
        raise ValueError(f"duplicate skill names: {', '.join(dup_names)}")

    owners: dict[str, set[str]] = {}
    for s in skills:
        for form in s.surface_forms():
            owners.setdefault(form.lower(), set()).add(s.name)
    clashes = sorted(
        f"{form!r} -> {sorted(who)}" for form, who in owners.items() if len(who) > 1
    )
    if clashes:
        raise ValueError(f"alias collisions (same alias on several skills): {'; '.join(clashes)}")


@lru_cache(maxsize=1)
def get_skill_catalog() -> SkillCatalog:
    """Process-wide catalog loaded from ``DEFAULT_SKILLS_PATH``."""
    return SkillCatalog.load()
