import re
from types import SimpleNamespace

import pytest

from app.ner import (
    LABELS,
    Entity,
    EntityExtractor,
    extract_email,
    extract_links,
    extract_phone,
    get_entity_extractor,
)

# Fictional person; every detail is made up.
SAMPLE_RESUME = """\
Priya Raman
Senior Backend Engineer
San Francisco, CA 94105 | priya.raman@example.com | (415) 555-0142
linkedin.com/in/priya-raman-dev | https://github.com/priyaraman

SUMMARY
Backend engineer with 8 years of experience building distributed systems,
REST APIs and data pipelines in Python and Go.

EXPERIENCE
Senior Backend Engineer
Stripe, San Francisco, CA
03/2019 - Present
- Led the migration of the payments ledger to PostgreSQL, cutting p99 latency by 40%.
- Designed idempotent REST APIs used by 200+ internal services.
- Mentored a team of five engineers.

Software Engineer
Dropbox, Seattle, WA
06/2016 - 02/2019
- Built the file-sync metadata service in Go and Python.
- Introduced Kafka-based event streaming for audit logs.

Software Engineering Intern
IBM, Austin, TX
2015 - 2016
- Automated regression testing for the storage team.

EDUCATION
Master of Science in Computer Science
Stanford University, Stanford, CA
2014 - 2016

Bachelor of Technology in Electrical Engineering
Indian Institute of Technology Madras, Chennai, India
2010 - 2014

SKILLS
Python, Go, PostgreSQL, Kafka, Docker, Kubernetes, AWS, gRPC
"""


# ============================================================ contact regexes


class TestEmail:
    def test_first_valid_lowercased(self):
        assert extract_email("Contact: Priya.Raman@Example.COM or other@example.com") == "priya.raman@example.com"

    def test_plus_and_subdomain(self):
        assert extract_email("mail jane+jobs@mail.example.co.uk.") == "jane+jobs@mail.example.co.uk"

    @pytest.mark.parametrize("text", ["", "no email here", "jane@localhost", "@example.com", "jane..doe@example.com"])
    def test_none(self, text):
        assert extract_email(text) is None


class TestPhone:
    @pytest.mark.parametrize(
        "text,expected",
        [
            ("Tel: +44 20 7946 0958", "+44 20 7946 0958"),
            ("Phone (415) 555-0142 | email", "(415) 555-0142"),
            ("415.555.0199", "415.555.0199"),
            ("Mobile: +1-415-555-0142.", "+1-415-555-0142"),
            ("+1 (415) 555-0142", "+1 (415) 555-0142"),
            ("call 415-555-0142 today", "415-555-0142"),
            ("+44 7700 900123", "+44 7700 900123"),
            ("4155550142", "4155550142"),
        ],
    )
    def test_positive(self, text, expected):
        assert extract_phone(text) == expected

    @pytest.mark.parametrize(
        "text",
        [
            "2018 - 2021",
            "2018-2021",
            "03/2019 - 06/2022",
            "Jan 2018 - Mar 2021",
            "2019",
            "Graduated 2014",
            "San Francisco, CA 94105",
            "Seattle, WA 98101-1234",
            "2015 2016 2017",
            "2019-03-15",
            "15.03.2019",
            "GPA 3.8/4.0, 120 credits",
        ],
    )
    def test_negative(self, text):
        assert extract_phone(text) is None

    def test_phone_found_among_dates_and_zip(self):
        text = "Austin, TX 78701\n2018 - 2021\n03/2019 - 06/2022\nPhone: +1 512 555 0100"
        assert extract_phone(text) == "+1 512 555 0100"

    def test_sample_resume(self):
        assert extract_phone(SAMPLE_RESUME) == "(415) 555-0142"
        assert extract_email(SAMPLE_RESUME) == "priya.raman@example.com"


class TestLinks:
    def test_sample_resume(self):
        assert extract_links(SAMPLE_RESUME) == {
            "linkedin": "https://linkedin.com/in/priya-raman-dev",
            "github": "https://github.com/priyaraman",
        }

    def test_website_with_scheme_and_bare(self):
        links = extract_links("Portfolio: https://www.janedoe.com/work, LinkedIn: https://www.linkedin.com/in/jane-doe/")
        assert links == {"linkedin": "https://www.linkedin.com/in/jane-doe", "website": "https://www.janedoe.com/work"}
        assert extract_links("see janedoe.dev for projects") == {"website": "https://janedoe.dev"}
        assert extract_links("jane.github.io") == {"website": "https://jane.github.io"}

    def test_no_false_websites(self):
        text = "jane@janedoe.dev; skills: socket.io, ASP.NET, Node.js, Vue.js"
        assert extract_links(text) == {}
        assert extract_links("") == {}


# ============================================================ extractor without weights


class StubGLiNER:
    """Mimics gliner's `inference` API: finds fixed phrases in each window."""

    def __init__(self, phrases: dict[str, str], max_len: int):
        self.phrases = phrases
        self.config = SimpleNamespace(max_len=max_len)
        self.calls: list[list[str]] = []

    def inference(self, texts, labels, threshold=0.5, flat_ner=True, batch_size=8):
        self.calls.append(list(texts))
        out = []
        for t in texts:
            preds = []
            for phrase, label in self.phrases.items():
                if label not in labels:
                    continue
                for m in re.finditer(re.escape(phrase), t):
                    # score varies by window so de-duplication has something to choose
                    preds.append({"start": m.start(), "end": m.end(), "text": phrase, "label": label,
                                  "score": 0.5 + 0.01 * len(t) / 1000})
            out.append(preds)
        return out


def _extractor_with(stub) -> EntityExtractor:
    ex = EntityExtractor(model_name="stub", threshold=0.4)
    ex._model = stub
    return ex


def test_empty_text_does_not_load_model():
    ex = EntityExtractor(model_name="does/not-exist")
    assert ex.extract("") == []
    assert ex.extract("   \n\t \n") == []
    assert ex._model is None
    assert ex.is_loaded is False


def test_defaults_from_settings():
    ex = EntityExtractor()
    assert ex.model_name == "urchade/gliner_medium-v2.1"
    assert ex.threshold == pytest.approx(0.4)
    assert get_entity_extractor() is get_entity_extractor()
    assert LABELS == ("person", "job title", "organization", "degree", "university", "location")


def test_single_window_offsets():
    stub = StubGLiNER({"Priya Raman": "person", "Stripe": "organization"}, max_len=384)
    ents = _extractor_with(stub).extract(SAMPLE_RESUME)
    assert len(stub.calls) == 1 and len(stub.calls[0]) == 1  # fits in one window
    assert [e.text for e in ents] == ["Priya Raman", "Stripe"]
    for e in ents:
        assert isinstance(e, Entity)
        assert SAMPLE_RESUME[e.start : e.end] == e.text


def test_chunking_maps_offsets_and_dedupes():
    phrases = {
        "Stripe": "organization",
        "Dropbox": "organization",
        "Stanford University": "university",
        "Indian Institute of Technology Madras": "university",
        "Python": "organization",  # appears many times; checks every occurrence maps back
    }
    stub = StubGLiNER(phrases, max_len=24)  # ~20 words per window -> many windows
    ex = _extractor_with(stub)
    ents = ex.extract(SAMPLE_RESUME)

    windows = stub.calls[0]
    assert len(stub.calls) == 1, "all windows should go in a single batched call"
    assert len(windows) > 5
    # windows are verbatim slices of the original, cut on line boundaries
    for w in windows:
        assert w in SAMPLE_RESUME
        idx = SAMPLE_RESUME.index(w)
        assert idx == 0 or SAMPLE_RESUME[idx - 1] == "\n"
        assert len(re.findall(r"\w+(?:[-_]\w+)*|\S", w)) <= int(24 * 0.85)
    # every line of the resume is covered by some window
    for line in SAMPLE_RESUME.splitlines():
        if line.strip():
            assert any(line in w for w in windows)
    # consecutive windows overlap (line overlap)
    assert any(windows[k].splitlines()[-1] in windows[k + 1] for k in range(len(windows) - 1))

    for e in ents:
        assert SAMPLE_RESUME[e.start : e.end] == e.text
    # one entity per occurrence despite overlapping windows
    expected = sorted(
        (m.start(), phrase) for phrase in phrases for m in re.finditer(re.escape(phrase), SAMPLE_RESUME)
    )
    assert [(e.start, e.text) for e in ents] == expected
    assert [e.start for e in ents] == sorted(e.start for e in ents)


def test_spans_inside_email_or_url_are_dropped():
    stub = StubGLiNER({"priya.raman": "person", "priyaraman": "person", "Priya Raman": "person"}, max_len=384)
    ents = _extractor_with(stub).extract(SAMPLE_RESUME)
    assert [e.text for e in ents] == ["Priya Raman"]


def test_overlong_single_line_is_split():
    text = " ".join(f"word{i}" for i in range(100)) + " Acme Corp"
    stub = StubGLiNER({"word5": "organization", "Acme Corp": "organization"}, max_len=20)
    ents = _extractor_with(stub).extract(text)
    assert len(stub.calls[0]) >= 100 // 17
    assert {e.text for e in ents} >= {"word5"}
    for e in ents:
        assert text[e.start : e.end] == e.text


def test_dedupe_keeps_highest_score_per_label():
    class Fixed:
        config = SimpleNamespace(max_len=384)

        def inference(self, texts, labels, **kw):
            return [[
                {"start": 0, "end": 11, "label": "person", "score": 0.6},
                {"start": 0, "end": 5, "label": "person", "score": 0.9},
                {"start": 0, "end": 11, "label": "organization", "score": 0.5},
            ]]

    ents = _extractor_with(Fixed()).extract("Priya Raman works")
    assert [(e.label, e.text, e.score) for e in ents] == [("person", "Priya", 0.9), ("organization", "Priya Raman", 0.5)]


# ============================================================ real model


@pytest.mark.models
def test_gliner_on_sample_resume():
    ents = get_entity_extractor().extract(SAMPLE_RESUME)
    for e in ents:
        assert SAMPLE_RESUME[e.start : e.end] == e.text
        assert e.label in LABELS
        assert 0.0 <= e.score <= 1.0
    by_label: dict[str, set[str]] = {}
    for e in ents:
        by_label.setdefault(e.label, set()).add(e.text)

    assert by_label.get("person") == {"Priya Raman"}  # nothing from the email/URLs
    assert by_label.get("job title"), by_label
    assert by_label.get("organization"), by_label
    assert by_label.get("degree"), by_label
    assert by_label.get("university"), by_label
    assert any("Stanford" in u for u in by_label["university"])
    assert any("Engineer" in t for t in by_label["job title"])
