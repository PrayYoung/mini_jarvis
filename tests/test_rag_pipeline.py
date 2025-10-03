from types import SimpleNamespace

from mini_jarvis.llm.gemini_answer import ContextChunk, GeminiAnswerer, RAGPipeline
from mini_jarvis.vector.qdrant_store import RetrievedPoint


class FakeEmbedder:
    dimension = 4

    def embed(self, texts):
        return [[float(len(text)) for _ in range(self.dimension)] for text in texts]

    def embed_query(self, query):
        return [float(len(query)) for _ in range(self.dimension)]


class FakeVectorStore:
    collection = "test"

    def __init__(self):
        self.chunks = {}
        self.client = SimpleNamespace(scroll=self._scroll)

    def ensure_collection(self, *_args, **_kwargs):
        pass

    def build_chunk_id(self, *_args, **_kwargs):
        return "chunk"

    def delete_page(self, _page_id):
        pass

    def upsert(self, chunks):
        for chunk in chunks:
            self.chunks[chunk.chunk_id] = chunk.payload

    def hybrid_search(self, *_args, **_kwargs):
        payload = next(iter(self.chunks.values()))
        return [RetrievedPoint(chunk_id="chunk", score=0.9, payload=payload)]

    def _scroll(self, *_, **__):
        records = [SimpleNamespace(id="chunk", payload=payload) for payload in self.chunks.values()]
        return records, None


class FakeBM25Store:
    def __init__(self):
        self.docs = {}

    def index_page(self, _page_id, documents):
        for doc in documents:
            self.docs[doc.chunk_id] = doc

    def load_documents(self, _documents):
        pass

    def delete_page(self, _page_id):
        pass

    def search(self, *_args, **_kwargs):
        return []


def test_answer_redacts_sensitive_when_disallowed(monkeypatch):
    settings = SimpleNamespace(
        gemini_api_key="",
        allow_sensitive=False,
        gemini_chat_model="",
        confluence_exclude_labels=["secret"],
    )
    answerer = GeminiAnswerer(settings=settings)
    chunk = ContextChunk(
        chunk_id="1",
        text="confidential",
        heading_path="Heading",
        metadata={"title": "Doc", "url": "http://example", "chunk_index": 0, "labels": ["secret"]},
        score=0.9,
        sensitive=True,
    )
    response = answerer.answer("What is it?", [chunk])
    assert "redacted" in response.answer


def test_pipeline_upserts_and_answers():
    fake_settings = SimpleNamespace(
        gemini_api_key="",
        gemini_chat_model="",
        allow_sensitive=True,
        confluence_exclude_labels=[],
        qdrant_host="localhost",
        qdrant_port=6333,
        qdrant_collection="test",
    )
    pipeline = RAGPipeline(
        embedder=FakeEmbedder(),
        vector_store=FakeVectorStore(),
        bm25_store=FakeBM25Store(),
        settings=fake_settings,
    )
    chunk = SimpleNamespace(text="information", heading_path="Heading", chunk_index=0, token_count=2)
    pipeline.upsert_page("SPACE", "PAGE", "Doc", "http://example", [], "2024-01-01T00:00:00", [chunk])
    result = pipeline.answer("question")
    assert result.citations, "Pipeline should return citations"
