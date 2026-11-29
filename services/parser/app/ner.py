"""Named-entity extraction for resumes.

* ``EntityExtractor`` wraps GLiNER (zero-shot NER) for people, job titles,
  organisations, degrees, universities and locations. Skills are NOT handled
  here (see the spaCy gazetteer) and neither are dates (see ``normalize.py``).
* ``extract_email`` / ``extract_phone`` / ``extract_links`` are plain regex
  helpers: contact details are far more reliable from patterns than from a model.

GLiNER has a hard input limit (``config.max_len`` words as produced by its own
word splitter, 384 for ``gliner_medium-v2.1``); anything longer is silently
truncated with a warning. Resumes routinely exceed that, so ``extract`` splits
the text on line boundaries into windows that fit with headroom, runs them as
one batch, and maps spans back to offsets in the original text.
"""

from __future__ import annotations

import re
import threading
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from functools import lru_cache
from typing import Any

from app.config import get_settings

LABELS: tuple[str, ...] = ("person", "job title", "organization", "degree", "university", "location")

# Same pattern as gliner.data_processing.tokenizer.WhitespaceTokenSplitter; used
# to count words when the loaded model does not expose its own splitter (stubs).
_WORD_RE = re.compile(r"\w+(?:[-_]\w+)*|\S")

# Fraction of the model's word limit a window may use. The rest is headroom for
# splitter differences and keeps windows comfortably inside the trained length.
_WORD_BUDGET_RATIO = 0.85
# DeBERTa-v3 (GLiNER medium's backbone) was pre-trained on 512 sub-word tokens;
# the GLiNER tokenizer does not truncate on its own, so we cap sub-words too.
_MAX_SUBWORDS = 512
_SUBWORD_MARGIN = 16
_OVERLAP_LINES = 2
_BATCH_SIZE = 8


@dataclass(frozen=True)
class Entity:
    label: str
    text: str
    start: int  # character offset into the ORIGINAL text passed to extract()
    end: int
    score: float


@dataclass(frozen=True)
class _Segment:
    start: int
    end: int
    words: int
    subwords: int


class EntityExtractor:
    """Lazy-loading GLiNER wrapper. Thread-safe load; inference runs under no_grad inside GLiNER."""

    def __init__(self, model_name: str | None = None, threshold: float | None = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.gliner_model
        self.threshold = settings.gliner_threshold if threshold is None else threshold
        self.overlap_lines = _OVERLAP_LINES
        self.batch_size = _BATCH_SIZE
        self._model: Any = None
        self._lock = threading.Lock()

    # ------------------------------------------------------------- model

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from gliner import GLiNER  # heavy import, keep it lazy

                    model = GLiNER.from_pretrained(self.model_name, map_location="cpu")
                    model.eval()
                    self._model = model
        return self._model

    # ------------------------------------------------------------- public API

    def extract(self, text: str, labels: Sequence[str] = LABELS) -> list[Entity]:
        if not text or not text.strip():
            return []
        labels = list(labels)
        if not labels:
            return []
        model = self.load()

        windows = self._windows(text, model, labels)
        window_texts = [text[s:e] for s, e in windows]
        raw = self._predict(model, window_texts, labels)

        # GLiNER happily tags "priya.raman" inside an email as a person; contact
        # strings are handled by the regex helpers, so drop spans that touch them.
        blocked = [(m.start(), m.end()) for rx in (_EMAIL_RE, _ANY_URL_RE) for m in rx.finditer(text)]

        candidates: list[Entity] = []
        for (w_start, _), preds in zip(windows, raw, strict=True):
            for p in preds:
                start = w_start + int(p["start"])
                end = w_start + int(p["end"])
                if end <= start or any(s < end and start < e for s, e in blocked):
                    continue
                candidates.append(
                    Entity(
                        label=str(p["label"]),
                        text=text[start:end],
                        start=start,
                        end=end,
                        score=float(p["score"]),
                    )
                )
        return _dedupe(candidates)

    # ------------------------------------------------------------- inference

    def _predict(self, model: Any, texts: list[str], labels: list[str]) -> list[list[dict]]:
        kwargs = {"threshold": self.threshold, "flat_ner": True}
        # gliner >= 0.2.2x: `inference` is the batched entry point (batch_predict_entities
        # is deprecated and forwards to it). Fall back for older/stub models.
        if hasattr(model, "inference"):
            return model.inference(texts, labels, batch_size=self.batch_size, **kwargs)
        if hasattr(model, "batch_predict_entities"):
            return model.batch_predict_entities(texts, labels, **kwargs)
        return [model.predict_entities(t, labels, **kwargs) for t in texts]

    # ------------------------------------------------------------- chunking

    def _limits(self, model: Any, labels: list[str]) -> tuple[int, int | None]:
        """(max words per window, max sub-words per window or None if no tokenizer)."""
        max_len = int(getattr(getattr(model, "config", None), "max_len", 384) or 384)
        max_words = max(8, int(max_len * _WORD_BUDGET_RATIO))

        tokenizer = self._tokenizer(model)
        if tokenizer is None:
            return max_words, None
        # The prompt is "<<ENT>> label ... <<SEP>>" plus [CLS]/[SEP].
        prompt = sum(len(tokenizer.tokenize(label)) + 1 for label in labels) + 1 + 2
        return max_words, max(16, _MAX_SUBWORDS - prompt - _SUBWORD_MARGIN)

    @staticmethod
    def _tokenizer(model: Any) -> Any:
        return getattr(getattr(model, "data_processor", None), "transformer_tokenizer", None)

    @staticmethod
    def _word_spans(model: Any, text: str) -> list[tuple[str, int, int]]:
        splitter = getattr(getattr(model, "data_processor", None), "words_splitter", None)
        if splitter is not None:
            return [(w, s, e) for w, s, e in splitter(text)]
        return [(m.group(), m.start(), m.end()) for m in _WORD_RE.finditer(text)]

    def _subword_count(self, model: Any, words: list[str]) -> int:
        tokenizer = self._tokenizer(model)
        if tokenizer is None or not words:
            return 0
        enc = tokenizer(words, is_split_into_words=True, add_special_tokens=False)
        return len(enc["input_ids"])

    def _segments(self, text: str, model: Any, max_words: int, max_sub: int | None) -> list[_Segment]:
        """Non-empty lines (offsets into text); over-long lines are split on word boundaries."""
        segments: list[_Segment] = []
        for m in re.finditer(r"[^\n]+", text):
            words = self._word_spans(model, m.group())
            if not words:
                continue
            line_start = m.start()
            # Greedily cut the line into word pieces that fit the budget.
            i = 0
            while i < len(words):
                j = min(len(words), i + max_words)
                while True:
                    sub = self._subword_count(model, [w for w, _, _ in words[i:j]])
                    if max_sub is None or sub <= max_sub or j - i == 1:
                        break
                    j = i + max(1, (j - i) * 3 // 4)
                segments.append(
                    _Segment(line_start + words[i][1], line_start + words[j - 1][2], j - i, sub)
                )
                i = j
        return segments

    def _windows(self, text: str, model: Any, labels: list[str]) -> list[tuple[int, int]]:
        max_words, max_sub = self._limits(model, labels)
        segs = self._segments(text, model, max_words, max_sub)
        if not segs:
            return []

        def fits(words: int, sub: int) -> bool:
            return words <= max_words and (max_sub is None or sub <= max_sub)

        windows: list[tuple[int, int]] = []
        i = 0
        while i < len(segs):
            j = i
            words = sub = 0
            while j < len(segs) and fits(words + segs[j].words, sub + segs[j].subwords + 1):
                words += segs[j].words
                sub += segs[j].subwords + 1  # +1 approximates the newline joining lines
                j += 1
            if j == i:  # a single segment always fits by construction; be defensive
                j = i + 1
            windows.append((segs[i].start, segs[j - 1].end))
            if j >= len(segs):
                break
            # Start the next window a few lines back so entities near a cut are seen whole.
            i = max(i + 1, j - self.overlap_lines)
        return windows


def _dedupe(entities: Iterable[Entity]) -> list[Entity]:
    """Drop overlapping same-label spans, keeping the highest score; sort by start."""
    kept: list[Entity] = []
    for ent in sorted(entities, key=lambda e: (-e.score, e.start, -(e.end - e.start))):
        if any(k.label == ent.label and k.start < ent.end and ent.start < k.end for k in kept):
            continue
        kept.append(ent)
    kept.sort(key=lambda e: (e.start, e.end, e.label))
    return kept


@lru_cache(maxsize=1)
def get_entity_extractor() -> EntityExtractor:
    return EntityExtractor()


# ===================================================================== regex contact helpers

_EMAIL_RE = re.compile(
    r"(?<![\w.%+-])[A-Za-z0-9](?:[A-Za-z0-9._%+-]{0,62}[A-Za-z0-9_%+-])?"
    r"@(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)+[A-Za-z]{2,24}(?![A-Za-z0-9-])"
)


def extract_email(text: str) -> str | None:
    """First valid-looking email address, lower-cased."""
    for m in _EMAIL_RE.finditer(text or ""):
        local = m.group().split("@", 1)[0]
        if ".." in local:
            continue
        return m.group().lower()
    return None


# Candidate phone run: optional +CC, optional (area), then digit groups joined by a
# single space / dot / dash. Slashes are not separators (they appear in dates), and a
# spaced dash " - " never joins groups (that is how date ranges are written).
_PHONE_RE = re.compile(
    r"(?<![\w+/.-])"
    r"(?:\+\d{1,3}[ .-]?)?"
    r"(?:\(\d{1,5}\)[ .-]?)?"
    r"\d{1,15}(?:[ .-]\d{1,6}){0,5}"
    r"(?![\w/]|[.-]\d)"
)
_YEAR_RE = re.compile(r"(?:19|20)\d\d")


def extract_phone(text: str) -> str | None:
    """First phone-number-looking run, returned as printed (trimmed).

    Accepts e.g. "+44 20 7946 0958", "(415) 555-0142", "415.555.0199", "+1-415-555-0142".
    Rejects date ranges ("2018 - 2021", "03/2019 - 06/2022"), years and ZIP codes
    (5 or 5+4 digits) via digit-count and shape checks.
    """
    for m in _PHONE_RE.finditer(text or ""):
        cand = m.group().strip(" .-")
        digits = re.sub(r"\D", "", cand)
        has_plus = cand.startswith("+")
        has_parens = "(" in cand
        groups = re.findall(r"\d+", cand)
        if has_plus:
            if not 8 <= len(digits) <= 15:
                continue
        elif not 10 <= len(digits) <= 13:
            continue
        # Without + or (area) we need explicit grouping, or a plain 10-digit run.
        if not has_plus and not has_parens and len(groups) == 1 and len(digits) != 10:
            continue
        # Runs made only of years ("2018 2019 2020") are not phones.
        if len(groups) > 1 and all(len(g) == 4 and _YEAR_RE.fullmatch(g) for g in groups):
            continue
        # A dotted run like 2019.03.15 or 15.03.2019 is a date.
        if not has_plus and re.fullmatch(r"\d{1,4}([./-])\d{1,2}\1\d{2,4}", cand):
            continue
        return cand
    return None


_URL_TAIL = r"[^\s<>()\[\]{},;\"'|]*"
_LINKEDIN_RE = re.compile(
    r"(?:https?://)?(?:[a-z]{2,3}\.)?linkedin\.com/(?:in|pub|company)/[A-Za-z0-9_%\-.]+/?", re.I
)
_GITHUB_RE = re.compile(r"(?:https?://)?(?:www\.)?github\.com/[A-Za-z0-9](?:[A-Za-z0-9-]{0,38})(?:/[A-Za-z0-9_.-]+)?/?", re.I)
_SCHEME_URL_RE = re.compile(r"(?<![@\w])(?:https?://|www\.)" + r"[A-Za-z0-9]" + _URL_TAIL, re.I)
# Bare personal-site domains: only TLDs / hosts that are typical for portfolios, so we
# do not grab "socket.io", "ASP.NET" or the domain half of an email address.
_BARE_SITE_RE = re.compile(
    r"(?<![@\w.\-/])(?:[a-z0-9](?:[a-z0-9-]*[a-z0-9])?\.)+"
    r"(?:dev|me|site|page|tech|xyz|design|portfolio|github\.io|vercel\.app|netlify\.app|pages\.dev)"
    r"(?:/" + _URL_TAIL + r")?(?![\w@-])",
    re.I,
)
# Any URL-ish token (used only to mask contact strings out of NER results).
_ANY_URL_RE = re.compile(r"(?:https?://|www\.)\S+|\b[\w.-]+\.(?:com|org|net|io|dev|me|app)/\S*", re.I)
_SOCIAL_HOSTS = ("linkedin.com", "github.com", "twitter.com", "x.com", "facebook.com", "instagram.com")


def _clean_url(url: str) -> str:
    url = url.rstrip(".,:;!?)/")
    if not re.match(r"https?://", url, re.I):
        url = "https://" + url
    return url


def extract_links(text: str) -> dict[str, str]:
    """{"linkedin": ..., "github": ..., "website": ...} for whichever are present.

    URLs are normalised to start with https:// and lose trailing punctuation/slash.
    """
    text = text or ""
    links: dict[str, str] = {}
    if m := _LINKEDIN_RE.search(text):
        links["linkedin"] = _clean_url(m.group())
    if m := _GITHUB_RE.search(text):
        links["github"] = _clean_url(m.group())

    for rx in (_SCHEME_URL_RE, _BARE_SITE_RE):
        for m in rx.finditer(text):
            url = _clean_url(m.group())
            host = re.sub(r"^https?://(?:www\.)?", "", url, flags=re.I).split("/", 1)[0].lower()
            if any(host == h or host.endswith("." + h) for h in _SOCIAL_HOSTS):
                continue
            # Skip the domain of an email address ("jane@janedoe.dev").
            if m.start() > 0 and text[m.start() - 1] == "@":
                continue
            links["website"] = url
            break
        if "website" in links:
            break
    return links
