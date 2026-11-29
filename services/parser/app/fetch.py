"""Download a resume PDF from its storage URL, defensively.

The parser is reachable from the web app only (shared API key), but the URL it
fetches comes from upload metadata, so treat it as untrusted: https only, host
allow-list, no redirects, streamed size cap, and a PDF magic-byte check.
"""

from urllib.parse import urlparse

import httpx2

from app.config import Settings


class FetchError(ValueError):
    """The resume could not be fetched; the message is safe to return to the caller."""


def _host_allowed(host: str, allowed_suffixes: str) -> bool:
    suffixes = [s.strip().lower() for s in allowed_suffixes.split(",") if s.strip()]
    if not suffixes:
        return True
    host = host.lower()
    return any(host == s or host.endswith("." + s) for s in suffixes)


def fetch_resume(
    url: str,
    settings: Settings,
    *,
    transport: httpx2.BaseTransport | None = None,  # injectable for tests
) -> bytes:
    parsed = urlparse(url)
    if parsed.scheme != "https":
        raise FetchError("resume_url must use https")
    if not parsed.hostname or not _host_allowed(parsed.hostname, settings.allowed_resume_hosts):
        raise FetchError("resume_url host is not allowed")

    limit = settings.max_upload_bytes
    chunks: list[bytes] = []
    size = 0
    try:
        with httpx2.Client(
            timeout=httpx2.Timeout(15.0, connect=5.0),
            follow_redirects=False,
            transport=transport,
        ) as client:
            with client.stream("GET", url) as res:
                if res.status_code != 200:
                    raise FetchError(f"resume download failed with HTTP {res.status_code}")
                declared = res.headers.get("content-length")
                if declared and declared.isdigit() and int(declared) > limit:
                    raise FetchError("resume exceeds the size limit")
                for chunk in res.iter_bytes():
                    size += len(chunk)
                    if size > limit:
                        raise FetchError("resume exceeds the size limit")
                    chunks.append(chunk)
    except httpx2.HTTPError as exc:
        raise FetchError("resume download failed") from exc

    data = b"".join(chunks)
    if not data.startswith(b"%PDF-"):
        raise FetchError("resume is not a PDF")
    return data
