import pytest

from app.extract import extract_text
from app.sections import SECTION_KEYS, match_heading, split_sections


def test_fixture_sections_match_labels(resume_fixtures, resume_id):
    pdf, expected = resume_fixtures[resume_id]
    sections = split_sections(extract_text(pdf).text)
    assert list(sections) == expected["sections_present"]
    assert set(sections) <= set(SECTION_KEYS)


def test_header_holds_name_and_contact(resume_fixtures, resume_id):
    pdf, expected = resume_fixtures[resume_id]
    if expected["needs_ocr"]:
        pytest.skip("image-only fixture")
    header = split_sections(extract_text(pdf).text)["header"]
    assert expected["name"] in header
    assert expected["email"] in header


def test_skills_only_in_experience_when_no_skills_section(resume_fixtures):
    sections = split_sections(extract_text(resume_fixtures["fullstack_noskills"][0]).text)
    assert "skills" not in sections
    assert "GraphQL" in sections["experience"]


def test_two_column_sections_are_not_mixed(resume_fixtures):
    sections = split_sections(extract_text(resume_fixtures["frontend_twocol"][0]).text)
    assert "Tailwind CSS" in sections["skills"]
    assert "Lumen Health" not in sections["skills"]
    assert "Lumen Health" in sections["experience"]
    assert "415.555.0199" in sections["header"]  # "CONTACT" heading folds into the header


@pytest.mark.parametrize(
    ("line", "key"),
    [
        ("Experience", "experience"),
        ("WORK EXPERIENCE", "experience"),
        ("Professional Experience:", "experience"),
        ("Employment History", "experience"),
        ("E X P E R I E N C E", "experience"),
        ("education", "education"),
        ("Academic Background", "education"),
        ("Education & Training", "education"),
        ("Skills", "skills"),
        ("Technical Skills:", "skills"),
        ("CORE COMPETENCIES", "skills"),
        ("Summary", "summary"),
        ("Profile", "summary"),
        ("OBJECTIVE:", "summary"),
        ("About Me", "summary"),
        ("Projects", "projects"),
        ("Certifications", "certifications"),
        ("Licenses", "certifications"),
        ("Licenses & Certifications", "certifications"),
        ("Contact", "header"),
        ("Interests", "other"),
        ("AWARDS", "other"),
        ("  Skills  ", "skills"),
    ],
)
def test_heading_variants(line, key):
    assert match_heading(line) == (key, "")


@pytest.mark.parametrize(
    "line",
    [
        "Built the experience platform for 3M users",
        "Python, Go, SQL",
        "Senior Backend Engineer, Northwind Payments",
        "- Skills",
        "Education is my passion and I have taught for many years in schools",
        "Languages: English, Spanish",  # "other" headings are never inline
        "",
    ],
)
def test_non_headings(line):
    assert match_heading(line) is None


def test_inline_heading_content():
    assert match_heading("Skills: Python, Go") == ("skills", "Python, Go")
    sections = split_sections("Jane Doe\njane@example.com\nSkills: Python, Go\nDocker")
    assert sections == {"header": "Jane Doe\njane@example.com", "skills": "Python, Go\nDocker"}


def test_inline_tech_stack_line_stays_in_experience():
    text = "Jane Doe\nExperience\nEngineer, Acme\nTechnologies: Python, Docker\n- Built things\nEducation\nBSc, Uni"
    sections = split_sections(text)
    assert "Technologies: Python, Docker" in sections["experience"]
    assert "- Built things" in sections["experience"]
    assert "skills" not in sections


def test_unknown_headings_go_to_other_and_repeats_concatenate():
    text = "\n".join([
        "Jane Doe", "jane@example.com",
        "Experience", "Engineer, Acme",
        "Volunteer Experience", "Mentor, Code Club",
        "Experience", "Intern, Beta",
        "Hobbies", "Chess",
    ])
    sections = split_sections(text)
    assert sections["experience"] == "Engineer, Acme\nIntern, Beta"
    assert sections["other"] == "Mentor, Code Club\nChess"
    assert list(sections) == ["header", "experience", "other"]


def test_only_keys_with_content_and_header_before_first_heading():
    sections = split_sections("Jane Doe\n\nSummary\n\nSkills\nPython\nProjects\n   \n")
    assert sections == {"header": "Jane Doe", "skills": "Python"}
    assert split_sections("") == {}
    assert split_sections("Education\nBSc, Uni") == {"education": "BSc, Uni"}
