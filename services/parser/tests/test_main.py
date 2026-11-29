import pytest
from fastapi.testclient import TestClient

import app.embed as embed_mod
from app.config import Settings, get_settings
from app.main import app

KEY = {"x-api-key": "s3cret"}


@pytest.fixture
def client_with_key():
    app.dependency_overrides[get_settings] = lambda: Settings(parser_api_key="s3cret", warmup_on_start=False)
    yield TestClient(app)  # not used as a context manager, so lifespan warmup does not run
    app.dependency_overrides.clear()


def test_health_reports_model_contract():
    body = TestClient(app).get("/health").json()
    assert body["status"] == "ok"
    assert body["embedding_dimensions"] == 384
    assert body["ner_model"]


def test_parse_rejects_missing_api_key(client_with_key):
    res = client_with_key.post("/parse", json={"resume_url": "https://example.com/a.pdf"})
    assert res.status_code == 401


def test_parse_rejects_wrong_api_key(client_with_key):
    res = client_with_key.post("/parse", json={"resume_url": "https://example.com/a.pdf"}, headers={"x-api-key": "nope"})
    assert res.status_code == 401


def test_parse_validates_url_shape(client_with_key):
    assert client_with_key.post("/parse", json={"resume_url": "not a url"}, headers=KEY).status_code == 422


def test_parse_refuses_hosts_outside_the_allow_list(client_with_key):
    res = client_with_key.post("/parse", json={"resume_url": "https://example.com/a.pdf"}, headers=KEY)
    assert res.status_code == 422
    assert "host is not allowed" in res.json()["detail"]


def test_embed_requires_at_least_one_text(client_with_key):
    assert client_with_key.post("/embed", json={"texts": []}, headers=KEY).status_code == 422


def test_embed_returns_vectors_from_the_embedder(client_with_key, monkeypatch):
    class Stub:
        def embed(self, texts):
            return [[0.0] * 384 for _ in texts]

    monkeypatch.setattr(embed_mod, "get_embedder", lambda: Stub())
    res = client_with_key.post("/embed", json={"texts": ["a", "b"]}, headers=KEY)
    assert res.status_code == 200
    body = res.json()
    assert body["dimensions"] == 384 and len(body["embeddings"]) == 2
