import base64
import json
import math
import re
from collections import Counter
from typing import Any

import numpy as np

from .abstraction import abstract_message

try:
    import faiss  # type: ignore
except Exception:  # pragma: no cover - optional dependency
    faiss = None

VECTOR_DIM = 384


class LocalEmbeddingIndex:
    """FAISS-backed retrieval when faiss is installed, with a deterministic local fallback."""

    def __init__(self, rows: list[dict[str, Any]], faiss_blob: str | None = None) -> None:
        self.rows = rows
        self.vectors = _matrix([row.get("content", "") for row in rows])
        self.faiss_index = None
        if faiss is not None and len(rows):
            try:
                if faiss_blob:
                    raw = base64.b64decode(faiss_blob.encode("ascii"))
                    self.faiss_index = faiss.deserialize_index(np.frombuffer(raw, dtype="uint8"))
                else:
                    index = faiss.IndexFlatIP(VECTOR_DIM)
                    index.add(self.vectors)
                    self.faiss_index = index
            except Exception:
                self.faiss_index = None

    @property
    def backend(self) -> str:
        return "faiss" if self.faiss_index is not None else "local_hash"

    def search(self, query: str, limit: int = 8) -> list[dict[str, Any]]:
        if not self.rows:
            return []
        query_vector = _matrix([query])
        if self.faiss_index is not None:
            scores, indexes = self.faiss_index.search(query_vector, min(limit, len(self.rows)))
            results = []
            for score, index in zip(scores[0], indexes[0]):
                if index < 0 or float(score) <= 0:
                    continue
                row = self.rows[int(index)]
                results.append(_public_row(row, float(score), self.backend))
            return results
        scored = [(row, _cosine(query_vector[0], vector)) for row, vector in zip(self.rows, self.vectors)]
        scored.sort(key=lambda item: item[1], reverse=True)
        return [_public_row(row, score, self.backend) for row, score in scored[:limit] if score > 0]

    def to_json(self) -> str:
        payload = {"rows": self.rows, "backend": self.backend}
        if self.faiss_index is not None:
            try:
                raw = faiss.serialize_index(self.faiss_index).tobytes()
                payload["faiss_index"] = base64.b64encode(raw).decode("ascii")
            except Exception:
                pass
        return json.dumps(payload, ensure_ascii=False)


def build_local_index(messages: list[Any], limit: int = 2000) -> LocalEmbeddingIndex:
    rows = []
    for message in messages[:limit]:
        content = str(getattr(message, "content", "") or "")
        if content.strip():
            rows.append(
                {
                    "message_id": getattr(message, "id", None),
                    "sender": getattr(message, "sender", None),
                    "timestamp": getattr(message, "timestamp", None).isoformat() if getattr(message, "timestamp", None) else "",
                    "content": content,
                }
            )
    return LocalEmbeddingIndex(rows)


def index_from_json(index_json: str) -> LocalEmbeddingIndex:
    payload = json.loads(index_json or "{}")
    return LocalEmbeddingIndex(payload.get("rows", []), payload.get("faiss_index"))


def _public_row(row: dict[str, Any], score: float, backend: str) -> dict[str, Any]:
    return {
        "message_id": row.get("message_id"),
        "sender": row.get("sender"),
        "timestamp": row.get("timestamp"),
        "content": abstract_message(row.get("content", ""), sender=row.get("sender"), timestamp=row.get("timestamp")),
        "score": round(float(score), 4),
        "retrieval_backend": backend,
    }


def _matrix(texts: list[str]) -> np.ndarray:
    matrix = np.zeros((len(texts), VECTOR_DIM), dtype="float32")
    for row_index, text in enumerate(texts):
        for token in _tokens(text):
            matrix[row_index, hash(token) % VECTOR_DIM] += 1.0
        norm = np.linalg.norm(matrix[row_index])
        if norm:
            matrix[row_index] /= norm
    return matrix


def _tokens(text: str) -> list[str]:
    return [token.lower() for token in re.findall(r"[\w\u0400-\u04ff\u4e00-\u9fff]{2,}", str(text or ""))]


def _cosine(left: np.ndarray, right: np.ndarray) -> float:
    left_norm = math.sqrt(float(np.dot(left, left)))
    right_norm = math.sqrt(float(np.dot(right, right)))
    return float(np.dot(left, right) / (left_norm * right_norm)) if left_norm and right_norm else 0.0
