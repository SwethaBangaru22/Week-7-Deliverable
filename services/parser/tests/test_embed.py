import math

import numpy as np
import pytest

import app.embed as embed_mod
from app.embed import Embedder, get_embedder


class StubST:
    def __init__(self, dim: int):
        self.dim = dim
        self.kwargs = None

    def encode(self, texts, **kwargs):
        self.kwargs = {"texts": texts, **kwargs}
        v = np.ones((len(texts), self.dim), dtype=np.float32)
        return v / np.linalg.norm(v, axis=1, keepdims=True)


def test_defaults_and_singleton():
    e = Embedder()
    assert e.model_name == "BAAI/bge-small-en-v1.5"
    assert e.dimensions == 384
    assert e.is_loaded is False
    assert get_embedder() is get_embedder()


def test_empty_list_does_not_load():
    e = Embedder(model_name="does/not-exist")
    assert e.embed([]) == []
    assert e._model is None


def test_rejects_bare_string():
    with pytest.raises(TypeError):
        Embedder().embed("hello")


def test_encode_options_and_blank_inputs():
    e = Embedder()
    stub = StubST(384)
    e._model = stub
    out = e.embed(["hello", "", "   "])
    assert len(out) == 3 and all(len(v) == 384 for v in out)
    assert all(isinstance(x, float) for x in out[0])
    assert stub.kwargs["normalize_embeddings"] is True
    assert stub.kwargs["prompt"] == ""  # no bge query instruction
    assert stub.kwargs["texts"] == ["hello", " ", " "]


def test_dimension_mismatch_raises():
    e = Embedder(dimensions=384)
    e._model = StubST(768)
    with pytest.raises(RuntimeError, match="768"):
        e.embed(["hello"])


def test_warmup_noop_when_loaded(monkeypatch):
    class Loaded:
        is_loaded = True

        def load(self):  # pragma: no cover - must not be called
            raise AssertionError("should not reload")

    monkeypatch.setattr(embed_mod, "get_embedder", lambda: Loaded())
    import app.ner as ner_mod

    monkeypatch.setattr(ner_mod, "get_entity_extractor", lambda: Loaded())
    embed_mod.warmup()


# ============================================================ real model


def _cos(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


@pytest.mark.models
def test_bge_vectors_unit_norm_and_semantics():
    texts = [
        "Senior Python backend engineer, PostgreSQL, REST APIs",
        "Backend developer: Python, Postgres, API design",
        "Pastry chef with 10 years in French bakeries",
        "",
    ]
    vecs = get_embedder().embed(texts)
    assert len(vecs) == 4
    for v in vecs:
        assert len(v) == 384
        assert math.isclose(math.sqrt(sum(x * x for x in v)), 1.0, abs_tol=1e-4)
    assert _cos(vecs[0], vecs[1]) > _cos(vecs[0], vecs[2])


@pytest.mark.models
def test_warmup_loads_both_models():
    embed_mod.warmup()
    import app.ner as ner_mod

    assert ner_mod.get_entity_extractor().is_loaded
    assert get_embedder().is_loaded
