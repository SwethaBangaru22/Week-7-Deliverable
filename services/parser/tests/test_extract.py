import pymupdf
import pytest

from app.extract import ExtractResult, extract_text, normalize_text


def _text_fixture(resume_fixtures, resume_id):
    pdf, expected = resume_fixtures[resume_id]
    if expected["needs_ocr"]:
        pytest.skip("image-only fixture has no text layer")
    return extract_text(pdf), expected


def test_extracts_name_and_email(resume_fixtures, resume_id):
    result, expected = _text_fixture(resume_fixtures, resume_id)
    assert isinstance(result, ExtractResult)
    assert result.method == "pymupdf"
    assert result.pages == 1
    assert result.needs_ocr is False
    assert expected["name"] in result.text
    assert expected["email"] in result.text
    if expected["phone"]:
        assert expected["phone"] in result.text


def test_text_is_normalised(resume_fixtures, resume_id):
    result, _ = _text_fixture(resume_fixtures, resume_id)
    for line in result.text.splitlines():
        assert line == line.strip()
        assert "  " not in line
        assert line[:1] not in {"•", "▪", "●", "*"}
    assert "\n\n\n\n" not in result.text


def test_two_column_layout_reads_column_by_column(resume_fixtures):
    text = extract_text(resume_fixtures["frontend_twocol"][0]).text
    sidebar = ["CONTACT", "priya.n@example.com", "415.555.0199", "Seattle, WA", "SKILLS", "- React", "- Figma",
               "- Git"]
    main = ["PROFILE", "Frontend engineer who turns", "EXPERIENCE", "Lumen Health", "Cobalt Studio", "EDUCATION",
            "University of Oregon, 2018"]
    side_pos = [text.index(s) for s in sidebar]
    main_pos = [text.index(s) for s in main]
    # each column is one contiguous block, in top-to-bottom order
    assert max(side_pos) < min(main_pos) or max(main_pos) < min(side_pos)
    assert side_pos == sorted(side_pos)
    assert main_pos == sorted(main_pos)
    # no line mixes sidebar and main content
    for line in text.splitlines():
        assert not ("CONTACT" in line and "PROFILE" in line)
    # the content stream really is interleaved, so this is not a free win
    raw = pymupdf.open(stream=resume_fixtures["frontend_twocol"][0], filetype="pdf")[0].get_text()
    assert raw.index("PROFILE") < raw.index("Seattle, WA")


def test_image_only_pdf_needs_ocr(resume_fixtures):
    result = extract_text(resume_fixtures["scanned_image"][0])
    assert result.needs_ocr is True
    assert result.pages == 1
    assert result.text.strip() == ""


def test_non_pdf_raises():
    for junk in (b"", b"hello world", b"PK\x03\x04 a zip file", b"%PDF-1.7\nnot really a pdf"):
        with pytest.raises(ValueError, match="not a PDF"):
            extract_text(junk)


def test_encrypted_pdf_raises(resume_fixtures):
    doc = pymupdf.open(stream=resume_fixtures["backend_senior"][0], filetype="pdf")
    locked = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="user-secret", owner_pw="owner-secret")
    with pytest.raises(ValueError, match="encrypted PDF"):
        extract_text(locked)


def test_owner_password_only_pdf_is_readable(resume_fixtures):
    doc = pymupdf.open(stream=resume_fixtures["backend_senior"][0], filetype="pdf")
    restricted = doc.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, owner_pw="owner-secret", user_pw="")
    assert "Daniel Okafor" in extract_text(restricted).text


def test_max_pages_limits_reading():
    doc = pymupdf.open()
    for i in range(3):
        doc.new_page().insert_text((72, 72), f"Page marker {i} " + "lorem ipsum dolor sit amet " * 8)
    result = extract_text(doc.tobytes(), max_pages=2)
    assert result.pages == 3
    assert "Page marker 1" in result.text
    assert "Page marker 2" not in result.text


def test_right_aligned_dates_stay_on_their_row():
    doc = pymupdf.open()
    page = doc.new_page()
    y = 72
    for title, dates in [("Senior Engineer, Acme Corp", "2020 - Present"), ("Engineer, Beta LLC", "2017 - 2019")]:
        page.insert_text((50, y), title)
        page.insert_text((470, y), dates)
        y += 16
        for _ in range(2):
            page.insert_text((60, y), "- shipped features across the whole stack with a long line of words here")
            y += 14
        y += 8
    text = extract_text(doc.tobytes()).text
    assert "Senior Engineer, Acme Corp 2020 - Present" in text
    assert "Engineer, Beta LLC 2017 - 2019" in text


def test_pdfplumber_fallback_when_pymupdf_finds_little(monkeypatch, resume_fixtures):
    import app.extract as extract

    monkeypatch.setattr(extract, "_pymupdf_extract", lambda data, max_pages: (1, ""))
    result = extract_text(resume_fixtures["frontend_twocol"][0])
    assert result.method == "pdfplumber"
    assert "priya.n@example.com" in result.text
    assert result.needs_ocr is False


def test_pdfplumber_fallback_when_pymupdf_raises(monkeypatch, resume_fixtures):
    import app.extract as extract

    def boom(data, max_pages):
        raise RuntimeError("mupdf exploded")

    monkeypatch.setattr(extract, "_pymupdf_extract", boom)
    result = extract_text(resume_fixtures["backend_senior"][0])
    assert result.method == "pdfplumber"
    assert "daniel.okafor@example.com" in result.text


@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("• Built APIs", "- Built APIs"),
        ("▪React", "- React"),
        ("  ●   Led   a team  ", "- Led a team"),
        ("- Wrote tests", "- Wrote tests"),
        ("* Deployed", "- Deployed"),
        ("– Mentored juniors", "- Mentored juniors"),
        ("-5% churn", "-5% churn"),
        ("•\nOrphan bullet text", "- Orphan bullet text"),
        ("Proﬁcient in ﬂow and eﬀort", "Proficient in flow and effort"),
        ("Jan 2020 – Present", "Jan 2020 – Present"),
        ("soft­hyphen zero​width", "softhyphen zerowidth"),
        ("trailing   \nspaces\t\t", "trailing\nspaces"),
        ("a\n\n\n\n\n\nb", "a\n\n\nb"),
        ("a\n\nb", "a\n\nb"),
        ("Python (cid:127) Go", "Python Go"),
        ("windows\r\nline\rendings", "windows\nline\nendings"),
        ("Zoë Müller", "Zoë Müller"),
    ],
)
def test_normalize_text(raw, expected):
    assert normalize_text(raw) == expected
