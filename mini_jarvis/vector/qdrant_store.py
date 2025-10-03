"""Qdrant vector store wrapper used for embeddings persistence and retrieval."""
from __future__ import annotations

import hashlib
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple

from qdrant_client import QdrantClient
from qdrant_client.http import models as rest

from mini_jarvis.config import Settings, get_settings

if False:  # typing only
    from mini_jarvis.vector.bm25_store import BM25Store


@dataclass
class VectorChunk:
    chunk_id: str
    vector: Sequence[float]
    payload: Dict[str, object]


@dataclass
class RetrievedPoint:
    chunk_id: str
    score: float
    payload: Dict[str, object]


class QdrantVectorStore:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self.client = QdrantClient(host=self.settings.qdrant_host, port=self.settings.qdrant_port)
        self.collection = self.settings.qdrant_collection

    def ensure_collection(self, vector_size: int) -> None:
        collections = self.client.get_collections().collections
        if any(col.name == self.collection for col in collections):
            return
        self.client.recreate_collection(
            collection_name=self.collection,
            vectors_config=rest.VectorParams(size=vector_size, distance=rest.Distance.COSINE),
            on_disk_payload=True,
        )

    @staticmethod
    def build_chunk_id(space: str, page_id: str, chunk_index: int) -> str:
        payload = f"{space}:{page_id}:{chunk_index}".encode("utf-8")
        return hashlib.sha256(payload).hexdigest()

    def upsert(self, chunks: Iterable[VectorChunk]) -> None:
        points = [
            rest.PointStruct(id=chunk.chunk_id, vector=list(chunk.vector), payload=chunk.payload)
            for chunk in chunks
        ]
        if not points:
            return
        self.client.upsert(collection_name=self.collection, points=points)

    def delete_page(self, page_id: str) -> None:
        self.client.delete(
            collection_name=self.collection,
            points_selector=rest.FilterSelector(
                filter=rest.Filter(
                    must=[
                        rest.FieldCondition(
                            key="page_id",
                            match=rest.MatchValue(value=page_id),
                        )
                    ]
                )
            ),
        )

    def search(self, vector: Sequence[float], limit: int = 8) -> List[RetrievedPoint]:
        scored = self.client.search(collection_name=self.collection, query_vector=list(vector), limit=limit)
        return [
            RetrievedPoint(chunk_id=str(point.id), score=point.score or 0.0, payload=point.payload or {})
            for point in scored
        ]

    def hybrid_search(
        self,
        vector: Sequence[float],
        bm25: "BM25Store | None" = None,
        text_query: str | None = None,
        vector_k: int = 8,
        bm25_k: int = 8,
    ) -> List[RetrievedPoint]:
        vector_results = self.search(vector, limit=vector_k)
        if not bm25 or not text_query:
            return vector_results

        bm25_results = bm25.search(text_query, k=bm25_k)
        combined: Dict[str, Tuple[float, Dict[str, object]]] = {}

        for rank, point in enumerate(vector_results, start=1):
            combined[point.chunk_id] = (combined.get(point.chunk_id, (0.0, point.payload))[0] + 1.0 / rank, point.payload)

        for rank, (chunk_id, payload) in enumerate(bm25_results, start=1):
            score, existing_payload = combined.get(chunk_id, (0.0, payload))
            combined[chunk_id] = (score + 1.0 / rank, existing_payload or payload)

        merged = [
            RetrievedPoint(chunk_id=chunk_id, score=score, payload=payload)
            for chunk_id, (score, payload) in combined.items()
        ]
        merged.sort(key=lambda item: item.score, reverse=True)
        return merged[: max(vector_k, bm25_k)]

    def fetch_payloads(self, chunk_ids: Sequence[str]) -> Dict[str, Dict[str, object]]:
        if not chunk_ids:
            return {}
        records = self.client.retrieve(collection_name=self.collection, ids=list(chunk_ids))
        return {str(record.id): record.payload or {} for record in records}
