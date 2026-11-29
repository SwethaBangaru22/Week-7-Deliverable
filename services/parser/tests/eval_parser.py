"""Field-level accuracy of the full parser against the labeled fixtures.

Used two ways:
  - `python -m tests.eval_parser`         prints a per-resume / per-field report
  - tests/test_pipeline_eval.py           asserts the plan's accuracy targets
"""

from __future__ import annotations

import json
import unicodedata
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

FIXTURES = Path(__file__).resolve().parent / "fixtures"
TODAY = date(2026, 11, 15)  # labels count "present" as 2026-11


def _norm(s: str | None) -> str:
    if not s:
        return ""
    s = unicodedata.normalize("NFC", s).casefold()
    return " ".join(s.replace(",", " ").replace(".", " ").split())


def _loose_eq(got: str | None, want: str | None) -> bool:
    """Equal after normalisation, or one contains the other (e.g. 'Acme' vs 'Acme Inc.')."""
    g, w = _norm(got), _norm(want)
    if not w:
        return not g
    return bool(g) and (g == w or g in w or w in g)


@dataclass
class ResumeScore:
    id: str
    name: bool = False
    email: bool = False
    phone: bool = False
    location: bool = False
    skills_p: float = 0.0
    skills_r: float = 0.0
    years_err: float | None = None
    exp_dates: float = 0.0  # share of labeled entries whose start/end were found
    exp_titles: float = 0.0
    exp_companies: float = 0.0
    edu: float = 0.0
    notes: list[str] = field(default_factory=list)

    @property
    def skills_f1(self) -> float:
        p, r = self.skills_p, self.skills_r
        return 0.0 if p + r == 0 else 2 * p * r / (p + r)


def score_one(rid: str, parsed, want: dict) -> ResumeScore:
    s = ResumeScore(rid)
    s.name = _norm(parsed.name) == _norm(want["name"])
    s.email = (parsed.email or "").lower() == (want["email"] or "").lower()
    s.phone = (parsed.phone or None) == (want["phone"] or None)
    s.location = _norm(parsed.location) == _norm(want["location"])

    got, exp = set(parsed.skills), set(want["skills"])
    s.skills_p = len(got & exp) / len(got) if got else 0.0
    s.skills_r = len(got & exp) / len(exp) if exp else 1.0
    if got - exp:
        s.notes.append(f"extra skills: {sorted(got - exp)}")
    if exp - got:
        s.notes.append(f"missed skills: {sorted(exp - got)}")

    if want["total_years"] is not None and parsed.total_years is not None:
        s.years_err = abs(parsed.total_years - want["total_years"])

    wexp = want["experience"]
    if wexp:
        by_dates = {(e.start, e.end): e for e in parsed.experience}
        hits = [by_dates.get((w["start"], w["end"])) for w in wexp]
        s.exp_dates = sum(h is not None for h in hits) / len(wexp)
        s.exp_titles = sum(bool(h) and _loose_eq(h.title, w["title"]) for h, w in zip(hits, wexp)) / len(wexp)
        s.exp_companies = sum(bool(h) and _loose_eq(h.company, w["company"]) for h, w in zip(hits, wexp)) / len(wexp)
        for h, w in zip(hits, wexp):
            if h is None:
                s.notes.append(f"missed range {w['start']}..{w['end']}")
            else:
                if not _loose_eq(h.title, w["title"]):
                    s.notes.append(f"title {h.title!r} != {w['title']!r}")
                if not _loose_eq(h.company, w["company"]):
                    s.notes.append(f"company {h.company!r} != {w['company']!r}")

    wedu = want["education"]
    if wedu:
        ok = 0
        for w in wedu:
            if any(_loose_eq(e.institution, w["institution"]) and (e.year == w["year"] or not w["year"]) for e in parsed.education):
                ok += 1
            else:
                s.notes.append(f"education {w} not found in {[vars(e) for e in parsed.education]}")
        s.edu = ok / len(wedu)

    for f in ("name", "email", "phone", "location"):
        if not getattr(s, f):
            s.notes.append(f"{f}: got {getattr(parsed, f)!r}, want {want[f]!r}")
    return s


def run(parse=None) -> list[ResumeScore]:
    from app.pipeline import parse_resume

    parse = parse or parse_resume
    scores = []
    for exp_path in sorted((FIXTURES / "expected").glob("*.json")):
        want = json.loads(exp_path.read_text(encoding="utf-8"))
        if want.get("needs_ocr"):
            continue
        pdf = (FIXTURES / "resumes" / f"{want['id']}.pdf").read_bytes()
        scores.append(score_one(want["id"], parse(pdf, today=TODAY), want))
    return scores


def summarize(scores: list[ResumeScore]) -> dict[str, float]:
    n = len(scores)
    yrs = [s.years_err for s in scores if s.years_err is not None]
    return {
        "name": sum(s.name for s in scores) / n,
        "email": sum(s.email for s in scores) / n,
        "phone": sum(s.phone for s in scores) / n,
        "location": sum(s.location for s in scores) / n,
        "skills_f1": sum(s.skills_f1 for s in scores) / n,
        "exp_dates": sum(s.exp_dates for s in scores) / n,
        "exp_titles": sum(s.exp_titles for s in scores) / n,
        "exp_companies": sum(s.exp_companies for s in scores) / n,
        "years_within_0.5": sum(e <= 0.5 for e in yrs) / n,
        "education": sum(s.edu for s in scores) / n,
    }


if __name__ == "__main__":
    results = run()
    for s in results:
        print(f"\n== {s.id}  skillsF1={s.skills_f1:.2f}  years_err={s.years_err}")
        for note in s.notes:
            print("   -", note)
    print("\nSUMMARY")
    for k, v in summarize(results).items():
        print(f"  {k:18} {v:.2f}")
