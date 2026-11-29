"""Sentence embeddings (bge-small-en-v1.5, 384-d) for resume profiles and JDs.

Design note: bge models recommend a query instruction prefix ("Represent this
sentence for searching relevant passages: ") for short-query -> passage
retrieval. Our use is symmetric: a canonical resume profile string is compared
against JD text, both of similar length and style. So BOTH sides are embedded
WITHOUT any instruction prefix (``prompt=""`` also disables any default prompt a
model config might define). If this is ever changed, every stored vector
(candidates and jobs) must be re-embedded, or scores will silently drift.

Inputs longer than the model's ``max_seq_length`` (512 tokens for bge-small) are
truncated by sentence-transformers; ``summary_text`` is short, JDs usually fit.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from functools import lru_cache
from typing import Any

from app.config import get_settings

_BATCH_SIZE = 16  # CPU-friendly; /embed accepts at most 64 texts per request


class Embedder:
    def __init__(self, model_name: str | None = None, dimensions: int | None = None) -> None:
        settings = get_settings()
        self.model_name = model_name or settings.embedding_model
        self.dimensions = dimensions or settings.embedding_dimensions
        self.batch_size = _BATCH_SIZE
        self._model: Any = None
        self._lock = threading.Lock()

    @property
    def is_loaded(self) -> bool:
        return self._model is not None

    def load(self) -> Any:
        if self._model is None:
            with self._lock:
                if self._model is None:
                    from sentence_transformers import SentenceTransformer  # heavy import

                    model = SentenceTransformer(self.model_name, device="cpu")
                    model.eval()
                    self._model = model
        return self._model

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        """L2-normalised float vectors, one per input (order preserved)."""
        if isinstance(texts, str):
            raise TypeError("embed() takes a sequence of strings, not a single string")
        texts = list(texts)
        if not texts:
            return []
        # Whitespace-only input embeds as a single space so tokenisation is well defined.
        prepared = [t if isinstance(t, str) and t.strip() else " " for t in texts]
        model = self.load()
        vectors = model.encode(
            prepared,
            prompt="",  # symmetric: no bge query instruction (see module docstring)
            batch_size=self.batch_size,
            normalize_embeddings=True,
            convert_to_numpy=True,
            show_progress_bar=False,
        )
        if vectors.ndim != 2 or vectors.shape[1] != self.dimensions:
            raise RuntimeError(
                f"embedding model {self.model_name!r} produced dimension {vectors.shape[-1]}, "
                f"expected {self.dimensions} (pgvector column size)"
            )
        return vectors.astype("float32").tolist()


@lru_cache(maxsize=1)
def get_embedder() -> Embedder:
    return Embedder()


def warmup() -> None:
    """Load GLiNER and the embedding model (service startup). No-op when already loaded."""
    from app.ner import get_entity_extractor

    extractor = get_entity_extractor()
    embedder = get_embedder()
    if extractor.is_loaded and embedder.is_loaded:
        return
    extractor.load()
    embedder.load()
    # One tiny forward pass each so the first real request does not pay lazy-init costs.
    embedder.embed(["warmup"])
    extractor.extract("Jane Doe, Software Engineer at Acme Corp")
