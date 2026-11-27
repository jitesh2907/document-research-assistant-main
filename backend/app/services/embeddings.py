from __future__ import annotations

import hashlib
import logging
import math
import re
from typing import Sequence

import numpy as np

logger = logging.getLogger(__name__)

_TOKEN_RE = re.compile(r"[a-z0-9]+(?:[-_][a-z0-9]+)*")


class EmbeddingService:
    """Dense embedding provider using FastEmbed (ONNX) with deterministic offline fallback."""

    def __init__(self, model_name: str = "BAAI/bge-small-en-v1.5", dimension: int = 384) -> None:
        self.model_name = model_name
        self.dimension = dimension
        self._model = None
        self._use_fallback = False
        self.backend_name = f"fastembed:{model_name}"

    def _ensure_loaded(self) -> None:
        if self._model is not None or self._use_fallback:
            return
        try:
            from fastembed import TextEmbedding

            self._model = TextEmbedding(model_name=self.model_name)
            # Probe one embedding to verify model weights are ready.
            probe = next(iter(self._model.embed(["probe"])))
            self.dimension = len(probe)
            self.backend_name = f"fastembed:{self.model_name}"
        except Exception as exc:
            logger.warning(
                "FastEmbed unavailable (%s); falling back to deterministic %d-d n-gram projection.",
                exc,
                self.dimension,
            )
            self._use_fallback = True
            self.backend_name = f"hashed-ngram-{self.dimension}d-offline"

    def _hashed_embed(self, text: str) -> list[float]:
        vec = np.zeros(self.dimension, dtype=np.float32)
        lowered = text.lower()
        tokens = _TOKEN_RE.findall(lowered)
        if not tokens:
            return vec.tolist()

        # Combine word unigrams, word bigrams, and character 4-grams for semantic robustness.
        features: list[tuple[str, float]] = []
        for tok in tokens:
            features.append((f"w:{tok}", 1.0))
            if len(tok) >= 4:
                for i in range(len(tok) - 3):
                    features.append((f"c:{tok[i:i+4]}", 0.35))
        for i in range(len(tokens) - 1):
            features.append((f"b:{tokens[i]}_{tokens[i+1]}", 0.7))

        for feat, weight in features:
            digest = hashlib.blake2b(feat.encode("utf-8"), digest_size=8).digest()
            val = int.from_bytes(digest, "little")
            idx = val % self.dimension
            sign = 1.0 if ((val >> 63) & 1) == 0 else -1.0
            vec[idx] += sign * weight

        norm = float(np.linalg.norm(vec))
        if norm > 0.0:
            vec /= norm
        return vec.tolist()

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        self._ensure_loaded()
        if self._use_fallback or self._model is None:
            return [self._hashed_embed(t) for t in texts]
        vectors = list(self._model.embed(list(texts)))
        return [np.asarray(v, dtype=np.float32).tolist() for v in vectors]

    def embed_query(self, query: str) -> list[float]:
        return self.embed_texts([query])[0]


def cosine_similarity(a: Sequence[float], b: Sequence[float]) -> float:
    if not a or not b or len(a) != len(b):
        return 0.0
    va = np.asarray(a, dtype=np.float32)
    vb = np.asarray(b, dtype=np.float32)
    denom = float(np.linalg.norm(va) * np.linalg.norm(vb))
    if denom <= 1e-9:
        return 0.0
    score = float(np.dot(va, vb) / denom)
    return max(0.0, min(1.0, score if not math.isnan(score) else 0.0))
