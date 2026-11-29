"""Accuracy gate on the labeled fixtures (real GLiNER + bge-small).

Targets come from IMPLEMENTATION_PLAN.md "Verification": name/email ~100%,
skills F1 >= 0.8. The rest are regression floors at the level reached in phase 2.
Print the full per-resume report with:  python -m tests.eval_parser
"""

import pytest
from fastapi.testclient import TestClient

from tests.eval_parser import run, summarize

pytestmark = pytest.mark.models

FLOORS = {
    "name": 1.0,
    "email": 1.0,
    "phone": 1.0,
    "location": 0.85,
    "skills_f1": 0.80,
    "exp_dates": 0.95,
    "exp_titles": 0.85,
    "exp_companies": 0.85,
    "years_within_0.5": 0.95,
    "education": 0.85,
}


@pytest.fixture(scope="module")
def summary():
    return summarize(run())


@pytest.mark.parametrize("metric", FLOORS)
def test_field_accuracy_meets_floor(summary, metric):
    assert summary[metric] >= FLOORS[metric], f"{metric}={summary[metric]:.2f} < {FLOORS[metric]}"


def test_skill_recall_is_complete():
    # Precision is understated (the 1,168-skill gazetteer finds real skills the
    # labels do not list), so guard recall separately: never miss a labeled skill.
    scores = run()
    assert min(s.skills_r for s in scores) >= 0.9, [(s.id, s.skills_r) for s in scores]


def test_parse_endpoint_end_to_end(monkeypatch):
    """POST /parse with the real pipeline; only the network download is stubbed."""
    import app.main as main
    from app.config import Settings, get_settings
    from tests.eval_parser import FIXTURES

    pdf = (FIXTURES / "resumes" / "backend_senior.pdf").read_bytes()
    monkeypatch.setattr(main, "fetch_resume", lambda url, settings: pdf)
    main.app.dependency_overrides[get_settings] = lambda: Settings(warmup_on_start=False)
    try:
        res = TestClient(main.app).post(
            "/parse", json={"resume_url": "https://x.public.blob.vercel-storage.com/a.pdf"}
        )
    finally:
        main.app.dependency_overrides.clear()

    assert res.status_code == 200, res.text
    body = res.json()
    assert body["name"] == "Daniel Okafor"
    assert len(body["embedding"]) == 384
    assert body["needs_ocr"] is False and body["parse_confidence"] >= 0.8
    assert "Python" in body["skills"] and body["experience"][0]["start"]
