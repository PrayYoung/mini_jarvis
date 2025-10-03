"""HTML sanitiser and heading-aware chunker for Confluence content."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable, List, Tuple

from bs4 import BeautifulSoup


@dataclass
class Chunk:
    text: str
    heading_path: str
    chunk_index: int
    token_count: int


def html_to_chunks(html: str, chunk_size: int = 1000, overlap: int = 120) -> List[Chunk]:
    """Convert Confluence HTML into clean, overlapped chunks."""
    segments = list(_extract_segments(html))
    return list(_segments_to_chunks(segments, chunk_size, overlap))


def _extract_segments(html: str) -> Iterable[Tuple[str, str]]:
    soup = BeautifulSoup(html or "", "html.parser")
    heading_stack: List[str] = []

    for element in soup.find_all(["h1", "h2", "h3", "h4", "h5", "h6", "p", "li", "pre", "code"]):
        if element.name and element.name.startswith("h"):
            level = int(element.name[1])
            text = element.get_text(" ", strip=True)
            if not text:
                continue
            while len(heading_stack) >= level:
                heading_stack.pop()
            heading_stack.append(text)
            continue

        text = element.get_text(" ", strip=True)
        if not text:
            continue
        heading_path = " / ".join(heading_stack) if heading_stack else "Document"
        yield heading_path, text


def _segments_to_chunks(segments: List[Tuple[str, str]], chunk_size: int, overlap: int) -> Iterable[Chunk]:
    buffer_tokens: List[str] = []
    buffer_heading: str = ""
    chunk_index = 0

    for heading_path, text in segments:
        tokens = _tokenize(text)
        if not buffer_heading:
            buffer_heading = heading_path

        if len(buffer_tokens) + len(tokens) <= chunk_size:
            buffer_tokens.extend(tokens)
            continue

        if buffer_tokens:
            chunk_text = _detokenize(buffer_tokens)
            yield Chunk(text=chunk_text, heading_path=buffer_heading, chunk_index=chunk_index, token_count=len(buffer_tokens))
            chunk_index += 1
            if overlap > 0:
                buffer_tokens = buffer_tokens[-overlap:]
            else:
                buffer_tokens = []
            buffer_heading = heading_path

        buffer_tokens.extend(tokens)

    if buffer_tokens:
        chunk_text = _detokenize(buffer_tokens)
        yield Chunk(text=chunk_text, heading_path=buffer_heading, chunk_index=chunk_index, token_count=len(buffer_tokens))


def _tokenize(text: str) -> List[str]:
    return [token for token in text.replace("\n", " ").split(" ") if token]


def _detokenize(tokens: List[str]) -> str:
    return " ".join(tokens)
