import pytest
from fastapi.testclient import TestClient

from app.config import Settings, get_settings
from app.main import app


@pytest.fixture
def client_with_key():
    app.dependency_overrides[get_settings] = lambda: Settings(parser_api_key="s3cret")
    yield TestClient(app)
    app.dependency_overrides.clear()


def test_health_reports_embedding_contract():
    body = TestClient(app).get("/health").json()
    assert body["status"] == "ok"
    assert body["embedding_dimensions"] == 384


def test_parse_rejects_missing_api_key(client_with_key):
    res = client_with_key.post("/parse", json={"resume_url": "https://example.com/a.pdf"})
    assert res.status_code == 401


def test_parse_rejects_wrong_api_key(client_with_key):
    res = client_with_key.post(
        "/parse",
        json={"resume_url": "https://example.com/a.pdf"},
        headers={"x-api-key": "nope"},
    )
    assert res.status_code == 401


def test_parse_validates_body_then_reports_not_implemented(client_with_key):
    headers = {"x-api-key": "s3cret"}
    assert client_with_key.post("/parse", json={"resume_url": "not a url"}, headers=headers).status_code == 422
    res = client_with_key.post("/parse", json={"resume_url": "https://example.com/a.pdf"}, headers=headers)
    assert res.status_code == 501


def test_embed_requires_at_least_one_text(client_with_key):
    res = client_with_key.post("/embed", json={"texts": []}, headers={"x-api-key": "s3cret"})
    assert res.status_code == 422
