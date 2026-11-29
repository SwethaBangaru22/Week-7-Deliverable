"""PDF -> clean plain text, in natural reading order.

PyMuPDF is the primary engine; pdfplumber is the fallback when PyMuPDF fails
or returns suspiciously little text. Both engines feed the same layout step:

1. words -> rows (words whose vertical extents overlap) -> fragments (a row
   split wherever the horizontal gap is much wider than a space), so text
   from two columns that shares a baseline never fuses into one line;
2. find a vertical gutter (an x position that few fragments cross, with
   real content on both sides). Fragments crossing it (a banner/name line
   across the page) are separators. Between separators the left column is
   emitted top-to-bottom, then the right column. Two-column resumes come out
   column by column instead of interleaved line by line, whatever order the
   PDF's content stream draws them in.

No OCR is performed; image-only PDFs come back with ``needs_ocr=True``.
"""

from __future__ import annotations

import io
import re
import statistics
import unicodedata
from dataclasses import dataclass
from typing import Literal

import pymupdf

__all__ = ["ExtractResult", "extract_text", "normalize_text"]

# Below this many meaningful (non-space, non-U+FFFD) characters per page read,
# PyMuPDF's output is "suspiciously little" and pdfplumber gets a try.
_FALLBACK_CHARS_PER_PAGE = 100
# Below this many per page (best of both engines) the PDF is treated as a scan.
_OCR_CHARS_PER_PAGE = 30

Word = tuple[float, float, float, float, str]  # x0, y0, x1, y1, text


@dataclass(frozen=True)
class ExtractResult:
    text: str
    pages: int  # total pages in the document (only the first max_pages are read)
    method: Literal["pymupdf", "pdfplumber"]
    needs_ocr: bool


class _EncryptedPDF(Exception):
    pass


# ---------------------------------------------------------------- public API


def extract_text(pdf_bytes: bytes, max_pages: int = 10) -> ExtractResult:
    """Extract normalised reading-order text from the first ``max_pages`` pages.

    Raises ``ValueError("not a PDF")`` for anything that is not a readable PDF
    and ``ValueError("encrypted PDF")`` when a password is required to open it.
    """
    if isinstance(pdf_bytes, (bytearray, memoryview)):
        pdf_bytes = bytes(pdf_bytes)
    if not isinstance(pdf_bytes, bytes) or b"%PDF-" not in pdf_bytes[:1024]:
        raise ValueError("not a PDF")
    max_pages = max(1, int(max_pages))

    pages: int | None = None
    candidates: list[tuple[str, Literal["pymupdf", "pdfplumber"]]] = []

    try:
        pages, text = _pymupdf_extract(pdf_bytes, max_pages)
        candidates.append((normalize_text(text), "pymupdf"))
    except _EncryptedPDF:
        raise ValueError("encrypted PDF") from None
    except Exception:  # noqa: BLE001 - any PyMuPDF failure -> try the fallback
        pass

    pages_read = min(pages, max_pages) if pages else 1
    if not candidates or _score(candidates[0][0]) < _FALLBACK_CHARS_PER_PAGE * pages_read:
        try:
            plumber_pages, text = _pdfplumber_extract(pdf_bytes, max_pages)
            if pages is None:
                pages = plumber_pages
                pages_read = max(1, min(pages, max_pages))
            candidates.append((normalize_text(text), "pdfplumber"))
        except _EncryptedPDF:
            raise ValueError("encrypted PDF") from None
        except Exception:  # noqa: BLE001
            pass

    if not candidates or pages is None:
        raise ValueError("not a PDF")

    # Prefer PyMuPDF unless the fallback found clearly more text.
    best_text, best_method = candidates[0]
    for text, method in candidates[1:]:
        if _score(text) > _score(best_text) * 1.2:
            best_text, best_method = text, method

    needs_ocr = pages > 0 and _score(best_text) < _OCR_CHARS_PER_PAGE * pages_read
    return ExtractResult(text=best_text, pages=pages, method=best_method, needs_ocr=needs_ocr)


# ---------------------------------------------------------------- normalisation

_LIGATURES = {
    "ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl",
    "ﬅ": "st", "ﬆ": "st", "Ꜳ": "AA", "ꜳ": "aa", "Ĳ": "IJ", "ĳ": "ij",
}
_SPACES = dict.fromkeys(map(ord, "            "
                                  "   　\t\f\v"), " ")
_INVISIBLE = dict.fromkeys(map(ord, "​‌‍⁠﻿­"), None)
_CONTROL = dict.fromkeys([c for c in range(32) if c not in (9, 10, 13)] + [127], None)
_TRANSLATE = {**_SPACES, **_INVISIBLE, **_CONTROL, **{ord(k): v for k, v in _LIGATURES.items()}}

# Symbol bullets may touch the text ("▪React"); ASCII/dash bullets need a space
# after them so "-5%" or "*nix" are left alone.
_SYMBOL_BULLETS = "•▪●◦‣∙·○■□◆◇♦➢➤►▸▹▶✓✔❖"
_BULLET_RE = re.compile(rf"^\s*(?:[{_SYMBOL_BULLETS}]\s*|[-*–—]\s+)")
_LONE_BULLET_RE = re.compile(rf"^\s*[{_SYMBOL_BULLETS}\-*–—]\s*$")
_CID_RE = re.compile(r"\(cid:\d+\)")
_MULTISPACE_RE = re.compile(r" {2,}")
_BLANK_RUN_RE = re.compile(r"\n{4,}")  # more than 2 consecutive empty lines


def normalize_text(text: str) -> str:
    """Clean extracted text while keeping its line structure.

    Unifies bullets to "- ", expands ligatures, turns exotic spaces into plain
    spaces, drops invisible/control characters and pdfminer ``(cid:N)`` junk,
    collapses runs of spaces, strips each line, and limits blank-line runs to 2.
    """
    text = unicodedata.normalize("NFC", text.replace("\r\n", "\n").replace("\r", "\n"))
    text = _CID_RE.sub("", text.translate(_TRANSLATE))
    out: list[str] = []
    pending_bullet = False
    for raw in text.split("\n"):
        line = _MULTISPACE_RE.sub(" ", raw).strip()
        if _LONE_BULLET_RE.match(line):  # bullet glyph on its own line: attach to the next line
            pending_bullet = True
            continue
        if line:
            if _BULLET_RE.match(line):
                line = "- " + _BULLET_RE.sub("", line, count=1).strip()
            elif pending_bullet:
                line = "- " + line
            pending_bullet = False
        out.append(line)
    return _BLANK_RUN_RE.sub("\n\n\n", "\n".join(out)).strip()


def _score(text: str) -> int:
    """Meaningful character count: no whitespace, no replacement characters."""
    return sum(1 for c in text if not c.isspace() and c != "�")


# ---------------------------------------------------------------- engines


def _pymupdf_extract(pdf_bytes: bytes, max_pages: int) -> tuple[int, str]:
    doc = pymupdf.open(stream=pdf_bytes, filetype="pdf")
    try:
        if doc.needs_pass:
            raise _EncryptedPDF
        if not doc.is_pdf:
            raise ValueError("not a PDF")
        flags = pymupdf.TEXT_MEDIABOX_CLIP | pymupdf.TEXT_PRESERVE_WHITESPACE
        texts = []
        for page in doc.pages(0, min(doc.page_count, max_pages)):
            words = [w[:5] for w in page.get_text("words", flags=flags)]
            texts.append(_layout_text(words, page.rect.width))
        return doc.page_count, "\n\n".join(texts)
    finally:
        doc.close()


def _pdfplumber_extract(pdf_bytes: bytes, max_pages: int) -> tuple[int, str]:
    import pdfplumber
    from pdfminer.pdfdocument import PDFEncryptionError, PDFPasswordIncorrect

    try:
        pdf = pdfplumber.open(io.BytesIO(pdf_bytes))
    except (PDFPasswordIncorrect, PDFEncryptionError) as exc:
        raise _EncryptedPDF from exc
    except Exception as exc:
        # pdfplumber wraps pdfminer errors in its own PdfminerException
        if any(isinstance(a, (PDFPasswordIncorrect, PDFEncryptionError)) for a in getattr(exc, "args", ())):
            raise _EncryptedPDF from exc
        raise
    with pdf:
        texts = []
        for page in pdf.pages[:max_pages]:
            words = [(w["x0"], w["top"], w["x1"], w["bottom"], w["text"]) for w in page.extract_words()]
            texts.append(_layout_text(words, float(page.width)))
        return len(pdf.pages), "\n\n".join(texts)


# ---------------------------------------------------------------- reading order


@dataclass
class _Frag:
    x0: float
    y0: float
    x1: float
    y1: float
    text: str

    @property
    def h(self) -> float:
        return max(self.y1 - self.y0, 0.1)


def _layout_text(words: list[Word], page_width: float) -> str:
    """Words of one page -> text in reading order (column-aware)."""
    words = [w for w in words if w[4].strip()]
    if not words:
        return ""
    frags = _fragments(words)
    gutter = _find_gutter(frags, page_width)
    if gutter is None:
        return _rows_text(frags)

    out: list[str] = []
    segment: list[_Frag] = []

    def flush() -> None:
        left = [f for f in segment if f.x1 <= gutter]
        right = [f for f in segment if f.x1 > gutter]
        for part in (left, right):
            if part:
                out.append(_rows_text(part))
        segment.clear()

    for frag in sorted(frags, key=lambda f: (f.y0, f.x0)):
        if frag.x0 < gutter < frag.x1:  # crosses the gutter: banner / full-width line
            flush()
            out.append(frag.text)
        else:
            segment.append(frag)
    flush()
    return "\n\n".join(out)


def _rows(items: list, y0, y1) -> list[list]:
    """Group items into rows whose vertical extents overlap by >= half the smaller height."""
    rows: list[list] = []
    bounds: list[list[float]] = []
    for it in sorted(items, key=lambda i: ((y0(i) + y1(i)) / 2, i[0] if isinstance(i, tuple) else i.x0)):
        a, b = y0(it), y1(it)
        if rows:
            ra, rb = bounds[-1]
            overlap = min(b, rb) - max(a, ra)
            if overlap >= 0.5 * max(min(b - a, rb - ra), 0.1):
                rows[-1].append(it)
                bounds[-1] = [min(a, ra), max(b, rb)]
                continue
        rows.append([it])
        bounds.append([a, b])
    return rows


def _fragments(words: list[Word]) -> list[_Frag]:
    """Words -> horizontal fragments: a row is cut wherever the gap is far wider than a space."""
    frags: list[_Frag] = []
    for row in _rows(words, lambda w: w[1], lambda w: w[3]):
        row.sort(key=lambda w: w[0])
        height = statistics.median(w[3] - w[1] for w in row)
        cur = [row[0]]
        for w in row[1:]:
            if w[0] - cur[-1][2] > max(0.9 * height, 6.0):
                frags.append(_merge_words(cur))
                cur = [w]
            else:
                cur.append(w)
        frags.append(_merge_words(cur))
    return frags


def _merge_words(words: list[Word]) -> _Frag:
    return _Frag(min(w[0] for w in words), min(w[1] for w in words), max(w[2] for w in words),
                 max(w[3] for w in words), " ".join(w[4] for w in words))


def _find_gutter(frags: list[_Frag], page_width: float) -> float | None:
    """Return the x of a column gutter, or None for single-column pages.

    A gutter is an x position crossed by few fragments (at most 15% of them;
    those are treated as full-width separators) with at least 3 fragments and
    5% of the text entirely on each side. Among the best positions the middle
    of the widest uncrossed band wins.
    """
    n = len(frags)
    if n < 6:
        return None
    total_chars = sum(len(f.text) for f in frags)
    best: tuple[int, float] | None = None  # (crossings, x)
    runs: dict[int, list[list[float]]] = {}
    x = page_width * 0.15
    step = 2.0
    while x <= page_width * 0.85:
        crossing = left = right = lchars = rchars = 0
        for f in frags:
            if f.x0 < x < f.x1:
                crossing += 1
            elif f.x1 <= x:
                left += 1
                lchars += len(f.text)
            else:
                right += 1
                rchars += len(f.text)
        ok = (crossing <= 0.15 * n and left >= 3 and right >= 3
              and min(lchars, rchars) >= 0.05 * total_chars)
        if ok:
            bucket = runs.setdefault(crossing, [])
            if bucket and abs(bucket[-1][1] - (x - step)) < 1e-6:
                bucket[-1][1] = x
            else:
                bucket.append([x, x])
            if best is None or crossing < best[0]:
                best = (crossing, x)
        x += step
    if best is None:
        return None
    start, end = max(runs[best[0]], key=lambda r: r[1] - r[0])
    return (start + end) / 2


def _rows_text(frags: list[_Frag]) -> str:
    """Fragments of one column -> lines top-to-bottom; a blank line marks a large vertical gap."""
    rows = _rows(frags, lambda f: f.y0, lambda f: f.y1)
    if not rows:
        return ""
    heights = [max(f.h for f in r) for r in rows]
    typical = statistics.median(heights)
    lines: list[str] = []
    prev_bottom: float | None = None
    for row in rows:
        row.sort(key=lambda f: f.x0)
        top = min(f.y0 for f in row)
        if prev_bottom is not None and top - prev_bottom > 0.8 * typical:
            lines.append("")
        lines.append(" ".join(f.text for f in row))
        prev_bottom = max(f.y1 for f in row)
    return "\n".join(lines)
