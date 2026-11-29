"""Deterministic normalisation helpers (no ML): resume dates, experience totals, phones.

Dates are normalised to ``"yyyy-mm"``. An end of ``None`` means "present".
"""

from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date
from typing import Literal

__all__ = ["DateRange", "find_date_ranges", "normalize_phone", "parse_month_year", "total_years"]

Role = Literal["start", "end"]

# Two-digit years ("'19") at or below this pivot are 20xx, above it 19xx.
_TWO_DIGIT_PIVOT = 40
_MIN_YEAR, _MAX_YEAR = 1950, 2049

_MONTHS = {
    "jan": 1, "january": 1, "feb": 2, "february": 2, "mar": 3, "march": 3, "apr": 4, "april": 4,
    "may": 5, "jun": 6, "june": 6, "jul": 7, "july": 7, "aug": 8, "august": 8,
    "sep": 9, "sept": 9, "september": 9, "oct": 10, "october": 10, "nov": 11, "november": 11,
    "dec": 12, "december": 12,
}
_SEASONS = {"spring": 3, "summer": 6, "fall": 9, "autumn": 9, "winter": 12}

# ------------------------------------------------------------------ regex pieces
# Built without named groups so they can be embedded several times in the range regex.

_MONTH = (
    r"(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|june?|july?|aug(?:ust)?"
    r"|sept(?:ember)?|sep|oct(?:ober)?|nov(?:ember)?|dec(?:ember)?)"
)
_SEASON = r"(?:spring|summer|fall|autumn|winter)"
_YEAR4 = r"(?:19|20)\d{2}"
_APOS = r"['’‘`]"
_YEAR = rf"(?:{_YEAR4}|{_APOS}\s?\d{{2}})"  # 2020 or '20
_DAY = r"(?:0?[1-9]|[12]\d|3[01])(?:st|nd|rd|th)?"
_MM = r"(?:0?[1-9]|1[0-2])"

_DATE_ALTS = [
    # Jan 2020 / January, 2020 / Sept. 2019 / Jan '19 / Jan-2020 / Jan 15, 2020 / 15 Jan 2020
    rf"(?:{_DAY}\s+)?\b{_MONTH}\b\.?(?:\s+{_DAY})?[\s,\-/]*{_YEAR}(?!\d)",
    # Summer 2017 / Fall '19
    rf"\b{_SEASON}\b[\s,]*{_YEAR}(?!\d)",
    # 01/15/2020 (US month/day/year)
    rf"(?<![\d/.\-]){_MM}/{_DAY}/{_YEAR4}(?!\d)",
    # 01/2020, 1/2020, 01-2020, 01.2020
    rf"(?<![\d/.\-]){_MM}[/.\-]{_YEAR4}(?![\d])",
    # 2020-01, 2020/01, 2020.01, 2020-01-15
    rf"(?<![\d/.\-]){_YEAR4}[/.\-]{_MM}(?:[/.\-]{_DAY})?(?![\d])",
    # 2020
    rf"(?<![\d/.\-]){_YEAR4}(?!\d)",
    # '19
    rf"{_APOS}\d{{2}}(?!\d)",
]
_DATE = "(?:" + "|".join(_DATE_ALTS) + ")"
_MONTH_ONLY = rf"\b{_MONTH}\b\.?"

_PRESENT = (
    r"(?:present|current(?:ly)?|now|today|ongoing|till\s+(?:date|now)|to\s+date|until\s+now)\b"
)
_SEP = r"(?:-{1,2}|‐|‑|‒|–|—|―|−|~|\bto\b|\buntil\b|\bthrough\b|\bthru\b|\btill\b)"
_OPEN_TAIL = r"(?:(?:till|to|until)\s+(?:date|now)|onwards?)\b"

_RANGE_RE = re.compile(
    # not glued to a preceding digit run or word (phone numbers, ids)
    r"(?<![\w+])(?<!\d[\-./])"
    rf"(?P<start>{_DATE}|{_MONTH_ONLY})"
    r"\s*(?:"
    rf"{_SEP}\s*(?:(?P<present>{_PRESENT})|(?P<end>{_DATE}))"
    rf"|(?P<tail>{_OPEN_TAIL})"
    r")"
    # not followed by more digits ("2019-2020-1234" is not a range)
    r"(?![\-./]?\d)",
    re.IGNORECASE,
)

# Standalone parsers for parse_month_year (fullmatch, with groups).
_P_MONTH_YEAR = re.compile(
    rf"(?:{_DAY}\s+)?(?P<mon>{_MONTH})\.?(?:\s+{_DAY})?[\s,\-/]*(?P<year>{_YEAR4}|{_APOS}\s?\d{{2}})",
    re.IGNORECASE,
)
_P_SEASON = re.compile(rf"(?P<season>{_SEASON})[\s,]*(?P<year>{_YEAR4}|{_APOS}\s?\d{{2}})", re.IGNORECASE)
_P_MDY = re.compile(rf"(?P<mm>{_MM})/{_DAY}/(?P<year>{_YEAR4})")
_P_MM_YYYY = re.compile(rf"(?P<mm>{_MM})\s?[/.\-]\s?(?P<year>{_YEAR4})")
_P_YYYY_MM = re.compile(rf"(?P<year>{_YEAR4})[/.\-](?P<mm>{_MM})(?:[/.\-]{_DAY})?")
_P_YYYY = re.compile(rf"(?P<year>{_YEAR4})")
_P_YY = re.compile(rf"{_APOS}(?P<yy>\d{{2}})")
_P_MONTH_ONLY = re.compile(rf"(?P<mon>{_MONTH})\.?", re.IGNORECASE)

_STRIP = " \t\r\n,;:()[]{}\"|"


# ------------------------------------------------------------------ public API


@dataclass(frozen=True)
class DateRange:
    start: str  # yyyy-mm
    end: str | None  # yyyy-mm, None = present
    is_current: bool
    span: tuple[int, int]  # character offsets into the searched text


def parse_month_year(s: str, role: Role = "start") -> str | None:
    """Parse one resume date into ``"yyyy-mm"``.

    Accepts "Jan 2020", "January 2020", "Sept. 2019", "Jan '19", "01/2020",
    "1/2020", "2020-01", "2020/01", "2020" (start -> "2020-01", end ->
    "2020-12"), and seasons: Spring -> 03, Summer -> 06, Fall/Autumn -> 09,
    Winter -> 12. Returns None for anything else (including "Present").
    """
    if not s:
        return None
    text = " ".join(s.split()).strip(_STRIP).rstrip(".")
    if not text:
        return None

    if m := _P_MONTH_YEAR.fullmatch(text):
        return _ym(_year(m["year"]), _MONTHS[m["mon"].lower()])
    if m := _P_SEASON.fullmatch(text):
        return _ym(_year(m["year"]), _SEASONS[m["season"].lower()])
    if m := _P_MDY.fullmatch(text):
        return _ym(int(m["year"]), int(m["mm"]))
    if m := _P_MM_YYYY.fullmatch(text):
        return _ym(int(m["year"]), int(m["mm"]))
    if m := _P_YYYY_MM.fullmatch(text):
        return _ym(int(m["year"]), int(m["mm"]))
    if m := _P_YYYY.fullmatch(text):
        return _ym(int(m["year"]), 1 if role == "start" else 12)
    if m := _P_YY.fullmatch(text):
        return _ym(_year(m.group(0)), 1 if role == "start" else 12)
    return None


def find_date_ranges(text: str) -> list[DateRange]:
    """Find date ranges ("Jan 2020 - Present", "2018 – 2021", "06/2019 to 08/2020", ...).

    Separators: -, –, —, "to", "until", "through"/"thru", "till". Open ends:
    Present, Current(ly), Now, Today, Ongoing, Till date / Till now / To date,
    "onwards". A month-only start borrows the end's year ("Jun – Aug 2019").
    Lone dates and digit runs glued to other digits (phone numbers) are
    ignored. Results are in text order; ``span`` indexes into ``text``.
    """
    if not text:
        return []
    out: list[DateRange] = []
    for m in _RANGE_RE.finditer(text):
        start_raw = m["start"]
        if m["present"] or m["tail"]:
            end, current = None, True
        else:
            end, current = parse_month_year(m["end"], "end"), False
            if end is None:
                continue
        start = parse_month_year(start_raw, "start")
        if start is None:
            # Month without a year: borrow the end's year (or this year's if open-ended).
            mo = _P_MONTH_ONLY.fullmatch(start_raw.strip())
            if mo is None or end is None:
                continue
            month = _MONTHS[mo["mon"].lower()]
            end_y, end_m = int(end[:4]), int(end[5:7])
            start = _ym(end_y - 1 if month > end_m else end_y, month)
            if start is None:
                continue
        out.append(DateRange(start=start, end=end, is_current=current, span=(m.start(), m.end())))
    return out


def total_years(ranges: Iterable[tuple[str, str | None]], today: date) -> float | None:
    """Total experience in years from ``(start, end)`` "yyyy-mm" pairs (end None = present).

    Overlapping or adjacent ranges are merged so concurrent jobs are not double
    counted; months are counted inclusively (Jan 2020 - Jan 2020 = 1 month).
    Ends are clamped to ``today``; ranges starting after ``today`` or ending
    before they start are skipped. Returns months / 12 rounded to one decimal,
    or None when no range is usable.
    """
    now = today.year * 12 + (today.month - 1)
    intervals: list[tuple[int, int]] = []
    for item in ranges:
        try:
            start_s, end_s = item
        except (TypeError, ValueError):
            continue
        start = _month_index(start_s, "start")
        if start is None or start > now:
            continue
        if end_s is None:
            end = now
        else:
            end = _month_index(end_s, "end")
            if end is None or end < start:
                continue
            end = min(end, now)
        intervals.append((start, end))

    if not intervals:
        return None
    intervals.sort()
    months = 0
    cur_s, cur_e = intervals[0]
    for s, e in intervals[1:]:
        if s <= cur_e + 1:  # overlapping or back-to-back
            cur_e = max(cur_e, e)
        else:
            months += cur_e - cur_s + 1
            cur_s, cur_e = s, e
    months += cur_e - cur_s + 1
    return round(months / 12, 1)


def normalize_phone(raw: str) -> str:
    """Trim and collapse internal whitespace; keep the human formatting.

    "  +1 (415)  555-0100 " -> "+1 (415) 555-0100". Digits, separators and
    the leading "+" are never rewritten; only stray list punctuation
    (",", ";", "|", bullets) at the very ends is dropped.
    """
    if not raw:
        return ""
    return " ".join(raw.split()).strip(" ,;|•·")


# ------------------------------------------------------------------ helpers


def _year(raw: str) -> int:
    digits = re.sub(r"\D", "", raw)
    if len(digits) == 2:
        yy = int(digits)
        return 2000 + yy if yy <= _TWO_DIGIT_PIVOT else 1900 + yy
    return int(digits)


def _ym(year: int, month: int) -> str | None:
    if not (_MIN_YEAR <= year <= _MAX_YEAR and 1 <= month <= 12):
        return None
    return f"{year:04d}-{month:02d}"


_YM = re.compile(r"(\d{4})-(\d{1,2})")


def _month_index(value: object, role: Role) -> int | None:
    if not isinstance(value, str):
        return None
    m = _YM.fullmatch(value.strip())
    norm = f"{m[1]}-{int(m[2]):02d}" if m and 1 <= int(m[2]) <= 12 else parse_month_year(value, role)
    if norm is None:
        return None
    return int(norm[:4]) * 12 + int(norm[5:7]) - 1
