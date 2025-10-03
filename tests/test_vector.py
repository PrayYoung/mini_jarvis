from mini_jarvis.vector.bm25_store import BM25Document, BM25Store


def test_bm25_store_index_and_search():
    store = BM25Store()
    store.index_page(
        "page-1",
        [
            BM25Document(page_id="page-1", chunk_id="chunk-1", text="alpha beta gamma"),
            BM25Document(page_id="page-1", chunk_id="chunk-2", text="delta epsilon"),
        ],
    )
    results = store.search("alpha")
    assert results, "BM25 should return matches"
    ids = [chunk_id for chunk_id, _payload in results]
    assert "chunk-1" in ids

    store.delete_page("page-1")
    assert not store.search("alpha"), "Deleting a page should remove its documents"
