"""Lightweight BM25 index for hybrid retrieval."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Iterable, List, Tuple

from rank_bm25 import BM25Okapi


@dataclass
class BM25Document:
    page_id: str
    chunk_id: str
    text: str


class BM25Store:
    def __init__(self) -> None:
        self._documents: Dict[str, BM25Document] = {}
        self._bm25: BM25Okapi | None = None

    def index_page(self, page_id: str, documents: Iterable[BM25Document]) -> None:
        self._documents = {chunk_id: doc for chunk_id, doc in self._documents.items() if doc.page_id != page_id}
        for document in documents:
            self._documents[document.chunk_id] = document
        self._rebuild()

    def delete_page(self, page_id: str) -> None:
        self._documents = {chunk_id: doc for chunk_id, doc in self._documents.items() if doc.page_id != page_id}
        self._rebuild()

    def load_documents(self, documents: Iterable[BM25Document]) -> None:
        self._documents = {doc.chunk_id: doc for doc in documents}
        self._rebuild()

    def _rebuild(self) -> None:
        corpus = [doc.text.lower().split() for doc in self._documents.values()]
        if corpus:
            self._bm25 = BM25Okapi(corpus)
        else:
            self._bm25 = None

    def search(self, query: str, k: int = 8) -> List[Tuple[str, Dict[str, object]]]:
        if not self._bm25 or not self._documents:
            return []
        corpus_docs = list(self._documents.values())
        scores = self._bm25.get_scores(query.lower().split())
        scored = list(zip(corpus_docs, scores))
        scored.sort(key=lambda pair: pair[1], reverse=True)
        results: List[Tuple[str, Dict[str, object]]] = []
        for doc, score in scored[:k]:
            results.append(
                (
                    doc.chunk_id,
                    {
                        "chunk_id": doc.chunk_id,
                        "bm25_score": float(score),
                        "text": doc.text,
                    },
                )
            )
        return results
