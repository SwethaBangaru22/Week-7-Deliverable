import httpx2
import pytest

from app.config import Settings
from app.fetch import FetchError, fetch_resume

PDF = b"%PDF-1.7\n" + b"x" * 100
BLOB = "https://abc123.public.blob.vercel-storage.com/resumes/a.pdf"


def transport(status=200, body=PDF, headers=None):
    return httpx2.MockTransport(lambda req: httpx2.Response(status, content=body, headers=headers or {}))


def settings(**kw):
    return Settings(**{"allowed_resume_hosts": "public.blob.vercel-storage.com", **kw})


def test_fetches_pdf_from_allowed_host():
    assert fetch_resume(BLOB, settings(), transport=transport()) == PDF


@pytest.mark.parametrize(
    "url, msg",
    [
        ("http://abc.public.blob.vercel-storage.com/a.pdf", "https"),
        ("https://evil.example.com/a.pdf", "host is not allowed"),
        ("https://public.blob.vercel-storage.com.evil.com/a.pdf", "host is not allowed"),
        ("https://169.254.169.254/latest/meta-data", "host is not allowed"),
        ("file:///etc/passwd", "https"),
    ],
)
def test_rejects_unsafe_urls(url, msg):
    with pytest.raises(FetchError, match=msg):
        fetch_resume(url, settings(), transport=transport())


def test_empty_allow_list_permits_any_https_host():
    assert fetch_resume("https://files.example.com/a.pdf", settings(allowed_resume_hosts=""), transport=transport()) == PDF


def test_rejects_non_pdf_body():
    with pytest.raises(FetchError, match="not a PDF"):
        fetch_resume(BLOB, settings(), transport=transport(body=b"<html>nope</html>"))


def test_rejects_oversized_body_even_without_content_length():
    with pytest.raises(FetchError, match="size limit"):
        fetch_resume(BLOB, settings(max_upload_bytes=50), transport=transport())


def test_rejects_declared_oversize():
    with pytest.raises(FetchError, match="size limit"):
        fetch_resume(BLOB, settings(max_upload_bytes=50), transport=transport(headers={"content-length": "999999"}))


@pytest.mark.parametrize("status", [302, 403, 404, 500])
def test_non_200_is_an_error_and_redirects_are_not_followed(status):
    with pytest.raises(FetchError, match=f"HTTP {status}"):
        fetch_resume(BLOB, settings(), transport=transport(status=status, headers={"location": "https://evil.example.com"}))
