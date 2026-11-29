"""Pipeline logic with stub models (fast, no weights)."""

from datetime import date

from app.ner import Entity
from app.pipeline import ParsedResume, build_profile_text, parse_resume, Experience, Education
from tests.eval_parser import FIXTURES

TODAY = date(2026, 11, 15)


class StubExtractor:
    """Labels any occurrence of the given strings; records calls."""

    def __init__(self, spans: dict[str, list[str]]):
        self.spans = spans
        self.calls = 0

    def extract(self, text, labels=()):
        self.calls += 1
        out = []
        for label in labels:
            for s in self.spans.get(label, []):
                i = text.find(s)
                if i >= 0:
                    out.append(Entity(label, s, i, i + len(s), 0.9))
        return sorted(out, key=lambda e: e.start)


class StubEmbedder:
    def __init__(self):
        self.texts = []

    def embed(self, texts):
        self.texts.extend(texts)
        return [[0.0] * 384 for _ in texts]


def pdf(rid):
    return (FIXTURES / "resumes" / f"{rid}.pdf").read_bytes()


def test_scanned_pdf_short_circuits_without_touching_models():
    ext, emb = StubExtractor({}), StubEmbedder()
    r = parse_resume(pdf("scanned_image"), today=TODAY, extractor=ext, embedder=emb)
    assert r.needs_ocr is True
    assert r.embedding == [] and r.parse_confidence == 0.0
    assert ext.calls == 0 and emb.texts == []


def test_regex_fields_and_dates_work_even_when_ner_finds_nothing():
    r = parse_resume(pdf("devops_overlap"), today=TODAY, extractor=StubExtractor({}), embedder=StubEmbedder())
    assert r.email and r.email.endswith("@example.com")
    assert r.total_years == 10.9  # overlapping jobs merged, not summed (11.4)
    assert len(r.experience) >= 2 and all(e.start for e in r.experience)
    assert "Kubernetes" in r.skills
    assert r.name == "Kwame Asante"  # first-line fallback when NER returns no person


def test_embedded_profile_text_excludes_name_and_contact():
    emb = StubEmbedder()
    r = parse_resume(
        pdf("backend_senior"),
        today=TODAY,
        extractor=StubExtractor({"person": ["Daniel Okafor"]}),
        embedder=emb,
    )
    (embedded,) = emb.texts
    assert embedded == r.summary_text
    assert "Okafor" not in embedded and "@" not in embedded
    assert "Skills:" in embedded and "Python" in embedded


def test_profile_text_shape():
    p = ParsedResume(
        skills=["Python", "PostgreSQL"],
        experience=[Experience("Senior Engineer", "Acme", "2020-01", None)],
        education=[Education("B.S. Computer Science", "State University", "2015")],
        total_years=6.9,
    )
    assert build_profile_text(p) == (
        "Current role: Senior Engineer. Skills: Python, PostgreSQL. "
        "Experience: Senior Engineer at Acme (2020-01 to present). Total experience: 6.9 years. "
        "Education: B.S. Computer Science, State University."
    )
