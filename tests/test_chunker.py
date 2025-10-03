from mini_jarvis.confluence.html_to_text import html_to_chunks


def test_html_to_chunks_respects_overlap():
    html = """
    <h1>Title</h1>
    <p>Lorem ipsum dolor sit amet, consectetur adipiscing elit.</p>
    <p>Quisque eget urna vitae neque convallis placerat.</p>
    <p>Vestibulum ante ipsum primis in faucibus orci luctus et ultrices.</p>
    """
    chunks = html_to_chunks(html, chunk_size=10, overlap=3)
    assert chunks, "Chunker should return at least one chunk"
    assert chunks[0].token_count <= 10
    if len(chunks) > 1:
        overlap = set(chunks[0].text.split()) & set(chunks[1].text.split())
        assert overlap, "Adjacent chunks should share overlap tokens"
