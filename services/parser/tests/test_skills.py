"""Skills gazetteer + matcher tests (fast: spaCy blank pipeline, no model downloads)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from app.skills import DEFAULT_SKILLS_PATH, Skill, SkillCatalog, get_skill_catalog

REQUIRED = [
    "Python", "Java", "JavaScript", "TypeScript", "Go", "C++", "C#", "SQL", "PostgreSQL", "MySQL",
    "MongoDB", "Redis", "React", "Next.js", "Node.js", "Django", "FastAPI", "Flask", "Spring Boot",
    "Docker", "Kubernetes", "AWS", "GCP", "Azure", "Terraform", "Git", "CI/CD", "GraphQL",
    "REST APIs", "Machine Learning", "Deep Learning", "NLP", "PyTorch", "TensorFlow",
    "scikit-learn", "Pandas", "Spark", "Kafka", "Airflow", "Tableau", "Excel", "Figma", "Agile",
    "Scrum", "Product Management", "Data Analysis", "Linux", "HTML", "CSS", "Tailwind CSS",
]


@pytest.fixture(scope="module")
def cat() -> SkillCatalog:
    return get_skill_catalog()


def write_jsonl(path: Path, rows: list[dict]) -> Path:
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n", encoding="utf-8")
    return path


def row(name: str, aliases: list[str] | None = None, cs: bool = False, category: str = "x") -> dict:
    return {"name": name, "aliases": aliases or [], "category": category, "case_sensitive": cs}


# ------------------------------------------------------------------ gazetteer file


def test_shipped_file_shape():
    lines = [ln for ln in DEFAULT_SKILLS_PATH.read_text(encoding="utf-8").splitlines() if ln.strip()]
    assert 600 <= len(lines) <= 1500
    for ln in lines:
        obj = json.loads(ln)
        assert set(obj) == {"name", "aliases", "category", "case_sensitive"}
        assert isinstance(obj["aliases"], list)
        assert isinstance(obj["case_sensitive"], bool)


def test_loads_and_counts(cat: SkillCatalog):
    assert len(cat) >= 600
    assert all(isinstance(s, Skill) for s in cat)
    cats = cat.categories()
    assert sum(len(v) for v in cats.values()) == len(cat)
    for expected in ("language", "frontend", "backend", "database", "cloud", "devops", "data", "ml",
                     "tool", "design", "methodology", "business"):
        assert cats.get(expected), expected


@pytest.mark.parametrize("name", REQUIRED)
def test_required_canonical_names_present(cat: SkillCatalog, name: str):
    assert name in cat
    assert cat.canonicalize(name) == name


def test_contains_is_canonical_only(cat: SkillCatalog):
    assert "PostgreSQL" in cat
    assert "postgres" not in cat  # alias, not a canonical name
    assert 42 not in cat


def test_ambiguous_words_are_case_sensitive(cat: SkillCatalog):
    for name in ("Go", "R", "C", "Swift", "Rust", "Spark", "Excel", "React", "Node.js", "TypeScript",
                 "Machine Learning", "REST APIs"):
        assert cat.get(name).case_sensitive, name


def test_singleton_is_cached():
    assert get_skill_catalog() is get_skill_catalog()


# ------------------------------------------------------------------ validation


def test_alias_collision_rejected(tmp_path: Path):
    p = write_jsonl(tmp_path / "s.jsonl", [row("PostgreSQL", ["postgres"]), row("Postgres XL", ["Postgres"])])
    with pytest.raises(ValueError, match="postgres"):
        SkillCatalog.load(p)


def test_alias_equal_to_other_name_rejected(tmp_path: Path):
    p = write_jsonl(tmp_path / "s.jsonl", [row("Go", cs=True), row("Golang", ["Go"])])
    with pytest.raises(ValueError, match="collision"):
        SkillCatalog.load(p)


def test_duplicate_name_rejected(tmp_path: Path):
    p = write_jsonl(tmp_path / "s.jsonl", [row("Python"), row("python")])
    with pytest.raises(ValueError, match="duplicate skill names"):
        SkillCatalog.load(p)


@pytest.mark.parametrize(
    "line",
    [
        "{not json",
        json.dumps({"aliases": [], "category": "x", "case_sensitive": False}),
        json.dumps({"name": "X", "aliases": "x", "category": "x", "case_sensitive": False}),
        json.dumps({"name": "X", "aliases": [], "category": "", "case_sensitive": False}),
        json.dumps({"name": "X", "aliases": [], "category": "x", "case_sensitive": "no"}),
    ],
)
def test_malformed_lines_rejected(tmp_path: Path, line: str):
    p = tmp_path / "s.jsonl"
    p.write_text(line + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match=r"s\.jsonl:1"):
        SkillCatalog.load(p)


def test_custom_catalog_matches(tmp_path: Path):
    p = write_jsonl(
        tmp_path / "s.jsonl",
        [row("Foo Bar", ["foobar"]), row("Qux", ["QX"], cs=True)],
    )
    c = SkillCatalog.load(p)
    assert len(c) == 2
    assert c.match("We use FOO bar, qux and QX daily") == ["Foo Bar", "Qux"]


# ------------------------------------------------------------------ canonicalize


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("  postgres, ", "PostgreSQL"),
        ("Postgres", "PostgreSQL"),
        ("psql", "PostgreSQL"),
        ("(C++)", "C++"),
        ("c#", "C#"),
        (".NET", ".NET"),
        ("node.js.", "Node.js"),
        ("NodeJS", "Node.js"),
        ("Node", "Node.js"),
        ("k8s", "Kubernetes"),
        ("Golang", "Go"),
        ("golang", "Go"),
        ("Go", "Go"),
        ("JS", "JavaScript"),
        ("ES6", "JavaScript"),
        ("TS", "TypeScript"),
        ("typescript", "TypeScript"),
        ("ML", "Machine Learning"),
        ("machine learning", "Machine Learning"),
        ("Amazon Web Services", "AWS"),
        ("Google Cloud", "GCP"),
        ("Google Cloud Platform", "GCP"),
        ("sklearn", "scikit-learn"),
        ("React.js", "React"),
        ("ReactJS", "React"),
        ("CI/CD pipelines", "CI/CD"),
        ("CI / CD", "CI/CD"),
        ("REST", "REST APIs"),
        ("RESTful APIs", "REST APIs"),
        ("Spring  Boot", "Spring Boot"),
        ("• Tailwind CSS", "Tailwind CSS"),
        ("Microsoft Excel", "Excel"),
    ],
)
def test_canonicalize(cat: SkillCatalog, raw: str, expected: str):
    assert cat.canonicalize(raw) == expected


@pytest.mark.parametrize(
    "raw",
    ["go", "ts", "excel", "spark", "rust", "swift", "react", "node", "rest", "make", "express",
     "ml", "", "   ", "not a skill", "Python and Java"],
)
def test_canonicalize_rejects(cat: SkillCatalog, raw: str):
    assert cat.canonicalize(raw) is None


# ------------------------------------------------------------------ match: tricky tokens


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Proficient in C++ and C#.", ["C++", "C#"]),
        ("Backend: Node.js, Express", ["Node.js", "Express.js"]),
        ("Built with Next.js 14", ["Next.js"]),
        ("Owned CI/CD for 12 services", ["CI/CD"]),
        ("Migrated to .NET 8 from .NET Framework", [".NET"]),
        ("ASP.NET Core APIs on .NET", ["ASP.NET", ".NET"]),
        ("C#/.NET, Node.js/React", ["C#", ".NET", "Node.js", "React"]),
        ("Skills:Python,Java|Go", ["Python", "Java", "Go"]),
        ("AWS(EC2,S3)", ["AWS", "EC2", "S3"]),
        ("C/C++ drivers", ["C", "C++"]),
        ("Objective-C and F#", ["Objective-C", "F#"]),
        ("T-SQL, PL/SQL", ["T-SQL", "PL/SQL"]),
        ("scikit-learn models", ["scikit-learn"]),
        ("HTML5/CSS3 and JavaScript (ES6+)", ["HTML", "CSS", "JavaScript"]),
    ],
)
def test_tricky_tokens(cat: SkillCatalog, text: str, expected: list[str]):
    assert cat.match(text) == expected


# ------------------------------------------------------------------ match: ambiguity


@pytest.mark.parametrize(
    "text",
    [
        "Let's go to the park",
        "Let's Go to the park",
        "Ready to Go",
        "I excel at communication",
        "Excel at communication and teamwork",
        "react quickly to incidents",
        "node is a graph term here",
        "took a rest after the sprint",
        "C-suite stakeholders and vitamin C",
        "R&D budget, R-squared of 0.9",
        "Go-to person for escalations",
        "spark joy",
        "TS/SCI clearance",
        "weekly RAG status reports",
        "Head Chef at a bistro",
        "Ruby Chen",
        "Julia Roberts",
        "Cassandra Lee",
        "wrote SOAP notes for patients",
        "loaded shipping containers",
        "a marketing maven",
        "Contact: https://www.example.com/http-guide or jane@example.com",
        "",
    ],
)
def test_ambiguous_prose_yields_nothing(cat: SkillCatalog, text: str):
    assert cat.match(text) == []


def test_go_rust_python(cat: SkillCatalog):
    found = cat.match("Go, Rust and Python")
    assert "Go" in found and "Python" in found
    assert found == ["Go", "Rust", "Python"]


def test_case_sensitive_short_forms(cat: SkillCatalog):
    assert cat.match("TS, ML, Node") == ["TypeScript", "Machine Learning", "Node.js"]
    assert cat.match("ts ml node") == []


def test_names_vs_skills(cat: SkillCatalog):
    assert cat.match("Senior Ruby Developer") == ["Ruby"]
    assert cat.match("Pipelines in Jenkins; Sarah Jenkins") == ["Jenkins"]
    assert cat.match("Julia Roberts uses Julia.") == ["Julia"]
    assert cat.match("Go-based services") == ["Go"]


# ------------------------------------------------------------------ match: multi-token + order


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("Spring Boot microservices", ["Spring Boot", "Microservices"]),
        ("Applied Machine Learning and Deep Learning", ["Machine Learning", "Deep Learning"]),
        ("Designed REST APIs and RESTful services", ["REST APIs"]),
        ("Google Cloud Platform (GCP) and Amazon Web Services", ["GCP", "AWS"]),
        ("Tailwind CSS", ["Tailwind CSS"]),
        ("Product Management, Stakeholder Management, Data Analysis",
         ["Product Management", "Stakeholder Management", "Data Analysis"]),
        ("Machine\nLearning across a line break", ["Machine Learning"]),
        ("Ruby on Rails", ["Ruby on Rails"]),
    ],
)
def test_multi_token(cat: SkillCatalog, text: str, expected: list[str]):
    assert cat.match(text) == expected


def test_longest_match_wins(cat: SkillCatalog):
    # "Google Cloud Platform" must not also produce a stray match for a shorter alias.
    assert cat.match("Google Cloud Platform") == ["GCP"]
    assert cat.match("Objective-C") == ["Objective-C"]


def test_order_and_dedupe(cat: SkillCatalog):
    text = "Kubernetes, Python, k8s, python, Docker, PYTHON, K8s"
    assert cat.match(text) == ["Kubernetes", "Python", "Docker"]


def test_aliases_resolve_in_text(cat: SkillCatalog):
    text = (
        "postgres, psql, sklearn, React.js, ReactJS, NodeJS, Golang, ES6, "
        "CI/CD pipelines, RESTful APIs, Amazon Web Services, Google Cloud"
    )
    assert cat.match(text) == [
        "PostgreSQL", "scikit-learn", "React", "Node.js", "Go", "JavaScript", "CI/CD", "REST APIs",
        "AWS", "GCP",
    ]


def test_realistic_resume_block(cat: SkillCatalog):
    text = """
    SKILLS
    • Languages: Python, TypeScript, Go, SQL
    • Frameworks: FastAPI, Django, React, Next.js, Tailwind CSS
    • Infra: Docker, Kubernetes (k8s), Terraform, AWS (EC2, S3), GitHub Actions
    EXPERIENCE
    Senior Engineer, Acme — Jan 2020 – Present
    Led migration to PostgreSQL; built CI/CD; mentored 4 engineers. Let's go further.
    """
    found = cat.match(text)
    for name in ("Python", "TypeScript", "Go", "SQL", "FastAPI", "Django", "React", "Next.js",
                 "Tailwind CSS", "Docker", "Kubernetes", "Terraform", "AWS", "EC2", "S3",
                 "GitHub Actions", "PostgreSQL", "CI/CD"):
        assert name in found, name
    assert found.index("Python") < found.index("FastAPI") < found.index("Docker")
    assert len(found) == len(set(found))
