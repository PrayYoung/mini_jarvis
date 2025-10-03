"""Embedding utilities backed by Gemini, with offline fallback."""
from __future__ import annotations

import hashlib
from typing import Iterable, List, Sequence

import numpy as np

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover - dependency optional in tests
    genai = None  # type: ignore

from mini_jarvis.config import Settings, get_settings


FALLBACK_DIM = 384


class GeminiEmbedder:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._configured = False
        self._dim = FALLBACK_DIM

    @property
    def dimension(self) -> int:
        return self._dim

    def _configure(self) -> None:
        if self._configured or not self.settings.gemini_api_key or not genai:
            return
        genai.configure(api_key=self.settings.gemini_api_key)
        # Query the API once to determine the embedding dimensionality.
        try:
            sample = genai.embed_content(
                model=self.settings.gemini_embed_model,
                content="Mini Jarvis dimension probe",
            )
            embeddings = sample.get("embedding")
            if embeddings:
                self._dim = len(embeddings)
        except Exception:  # noqa: broad-except - fall back gracefully
            self._dim = FALLBACK_DIM
        else:
            self._configured = True

    def embed(self, texts: Sequence[str]) -> List[List[float]]:
        if not texts:
            return []
        self._configure()
        if self.settings.gemini_api_key and genai:
            return self._remote_embed(texts)
        return [_hash_embedding(text, FALLBACK_DIM) for text in texts]

    def embed_query(self, query: str) -> List[float]:
        return self.embed([query])[0]

    def _remote_embed(self, texts: Sequence[str]) -> List[List[float]]:
        embeddings: List[List[float]] = []
        for text in texts:
            try:
                response = genai.embed_content(
                    model=self.settings.gemini_embed_model,
                    content=text,
                )
                vector = response.get("embedding")
                if not vector:
                    raise ValueError("Empty embedding from Gemini")
                embeddings.append(list(vector))
            except Exception:  # noqa: broad-except - fallback per text
                embeddings.append(_hash_embedding(text, FALLBACK_DIM))
        if embeddings:
            self._dim = len(embeddings[0])
        return embeddings


def _hash_embedding(text: str, dim: int) -> List[float]:
    vector = np.zeros(dim, dtype=float)
    if not text:
        return vector.tolist()
    for index in range(dim):
        digest = hashlib.sha256(f"{text}|{index}".encode("utf-8")).digest()
        value = int.from_bytes(digest[:4], "big") / 2**32
        vector[index] = (value * 2) - 1
    return vector.tolist()
