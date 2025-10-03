"""Gemini based answer generator plus high-level RAG pipeline orchestration."""
from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Dict, Iterable, List, Sequence, Tuple

try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover
    genai = None  # type: ignore

from mini_jarvis.config import Settings, get_settings
from mini_jarvis.llm.gemini_embed import GeminiEmbedder
from mini_jarvis.llm.prompts import ANSWER_PROMPT, SYSTEM_PROMPT
from mini_jarvis.vector.bm25_store import BM25Document, BM25Store
from mini_jarvis.vector.qdrant_store import QdrantVectorStore, RetrievedPoint, VectorChunk
from mini_jarvis.confluence.html_to_text import Chunk as TextChunk


@dataclass
class ContextChunk:
    chunk_id: str
    text: str
    heading_path: str
    metadata: Dict[str, object]
    score: float
    sensitive: bool


@dataclass
class RAGResponse:
    answer: str
    citations: List[Dict[str, object]]
    confidence: float


class GeminiAnswerer:
    def __init__(self, settings: Settings | None = None) -> None:
        self.settings = settings or get_settings()
        self._configured = False

    def _ensure_client(self) -> None:
        if self._configured or not self.settings.gemini_api_key or not genai:
            return
        genai.configure(api_key=self.settings.gemini_api_key)
        self._configured = True

    def answer(self, question: str, chunks: Sequence[ContextChunk]) -> RAGResponse:
        if not chunks:
            return RAGResponse(
                answer="I could not find relevant information in the knowledge base.",
                citations=[],
                confidence=0.0,
            )

        context_text, citations = _format_context(chunks)
        allow_sensitive = self.settings.allow_sensitive

        if self.settings.gemini_api_key and genai:
            self._ensure_client()
            try:
                model = genai.GenerativeModel(
                    model_name=self.settings.gemini_chat_model,
                    system_instruction=SYSTEM_PROMPT,
                )
                prompt = ANSWER_PROMPT.format(context=context_text, question=question)
                response = model.generate_content(prompt)
                answer = response.text or ""
            except Exception:  # noqa: broad-except
                answer = _fallback_answer(question, chunks, allow_sensitive)
        else:
            answer = _fallback_answer(question, chunks, allow_sensitive)

        confidence = min(1.0, math.fsum(chunk.score for chunk in chunks[:3]) / max(len(chunks[:3]), 1))
        return RAGResponse(answer=answer, citations=citations, confidence=confidence)


class RAGPipeline:
    def __init__(
        self,
        embedder: GeminiEmbedder | None = None,
        vector_store: QdrantVectorStore | None = None,
        bm25_store: BM25Store | None = None,
        settings: Settings | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.embedder = embedder or GeminiEmbedder(self.settings)
        self.vector_store = vector_store or QdrantVectorStore(self.settings)
        self.bm25_store = bm25_store or BM25Store()
        self.answerer = GeminiAnswerer(self.settings)
        self.vector_store.ensure_collection(self.embedder.dimension)
        self.bootstrap_bm25()

    def upsert_page(self, space: str, page_id: str, title: str, url: str, labels: List[str], updated_at: str, chunks: Sequence[TextChunk]) -> None:
        vector_chunks: List[VectorChunk] = []
        bm25_documents: List[BM25Document] = []
        embeddings = self.embedder.embed([chunk.text for chunk in chunks])
        for chunk, embedding in zip(chunks, embeddings):
            chunk_id = self.vector_store.build_chunk_id(space, page_id, chunk.chunk_index)
            payload = {
                "space": space,
                "page_id": page_id,
                "title": title,
                "url": url,
                "labels": labels,
                "updated_at": updated_at,
                "heading_path": chunk.heading_path,
                "token_count": chunk.token_count,
                "chunk_index": chunk.chunk_index,
                "text": chunk.text,
            }
            vector_chunks.append(VectorChunk(chunk_id=chunk_id, vector=embedding, payload=payload))
            bm25_documents.append(BM25Document(page_id=page_id, chunk_id=chunk_id, text=chunk.text))

        self.vector_store.delete_page(page_id)
        self.vector_store.upsert(vector_chunks)
        self.bm25_store.index_page(page_id, bm25_documents)

    def bootstrap_bm25(self) -> None:
        try:
            offset = None
            documents: List[BM25Document] = []
            while True:
                records, offset = self.vector_store.client.scroll(
                    collection_name=self.vector_store.collection,
                    limit=128,
                    offset=offset,
                    with_payload=True,
                    with_vectors=False,
                )
                if not records:
                    break
                for record in records:
                    payload = record.payload or {}
                    text = payload.get("text", "")
                    if not text:
                        continue
                    documents.append(
                        BM25Document(
                            page_id=str(payload.get("page_id", "unknown")),
                            chunk_id=str(record.id),
                            text=text,
                        )
                    )
                if offset is None:
                    break
            if documents:
                self.bm25_store.load_documents(documents)
        except Exception:
            pass

    def retrieve(self, query: str, top_k: int = 8) -> List[ContextChunk]:
        query_vector = self.embedder.embed_query(query)
        results = self.vector_store.hybrid_search(
            query_vector,
            bm25=self.bm25_store,
            text_query=query,
            vector_k=top_k,
            bm25_k=top_k,
        )
        payload_map = {point.chunk_id: point.payload for point in results}
        chunks: List[ContextChunk] = []
        labels_excluded = {label.lower() for label in self.settings.confluence_exclude_labels}

        for point in results:
            payload = payload_map[point.chunk_id]
            labels = [label.lower() for label in (payload.get("labels") or [])]
            sensitive = bool(labels_excluded.intersection(labels)) and not self.settings.allow_sensitive
            text = payload.get("text", "")
            heading = payload.get("heading_path", "")
            chunks.append(
                ContextChunk(
                    chunk_id=point.chunk_id,
                    text=text,
                    heading_path=heading,
                    metadata=payload,
                    score=point.score,
                    sensitive=sensitive,
                )
            )
        return chunks

    def answer(self, query: str, top_k: int = 8) -> RAGResponse:
        chunks = self.retrieve(query, top_k=top_k)
        return self.answerer.answer(query, chunks)


def _format_context(chunks: Sequence[ContextChunk]) -> tuple[str, List[Dict[str, object]]]:
    lines: List[str] = []
    citations: List[Dict[str, object]] = []
    for idx, chunk in enumerate(chunks, start=1):
        heading = chunk.heading_path or chunk.metadata.get("title", "")
        title = chunk.metadata.get("title", "Untitled")
        url = chunk.metadata.get("url", "")
        chunk_index = chunk.metadata.get("chunk_index", 0)
        redacted_text = "redacted" if chunk.sensitive else chunk.text
        lines.append(f"[{idx}] {title} › {heading}\n{redacted_text}")
        citations.append({"title": title, "url": url, "chunkIndex": chunk_index})
    context_text = "\n\n".join(lines)
    return context_text, citations


def _fallback_answer(question: str, chunks: Sequence[ContextChunk], allow_sensitive: bool) -> str:
    del question  # unused but part of signature for parity
    bullet_points = []
    for idx, chunk in enumerate(chunks, start=1):
        text = chunk.text if allow_sensitive or not chunk.sensitive else "redacted"
        bullet_points.append(f"[{idx}] {text}")
    return "\n".join(bullet_points)
