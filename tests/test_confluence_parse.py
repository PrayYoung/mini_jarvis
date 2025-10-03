from mini_jarvis.confluence.client import ConfluenceClient
from mini_jarvis.config import Settings


def test_sample_pages_loaded(tmp_path, monkeypatch):
    settings = Settings()
    # Force sample mode by clearing credentials and pointing to tmp data dir with sample file.
    sample_dir = tmp_path / "sample"
    sample_dir.mkdir()
    sample_file = sample_dir / "example.md"
    sample_file.write_text("# Heading\nBody text", encoding="utf-8")

    monkeypatch.setattr(settings, "data_dir", tmp_path)
    client = ConfluenceClient(settings=settings)
    pages = list(client.stream_pages())
    assert pages, "Sample pages should be returned when no Confluence credentials are set"
    assert pages[0].title == "Example"
