"""Prompt templates for the Gemini answer generator."""
from __future__ import annotations

SYSTEM_PROMPT = (
    "You are a private Personal Knowledge Assistant. Answer ONLY from provided context.\n"
    "If context is insufficient, say so. Always include numbered citations [1], [2]…\n"
    "If a chunk is sensitive and ALLOW_SENSITIVE=false, omit specifics and state \"redacted\".\n"
    "Return concise, actionable answers in Markdown."
)


ANSWER_PROMPT = (
    "<context>\n{context}\n</context>\n"
    "<question>\n{question}\n</question>\n"
    "Provide an answer with citations referencing the numbered sources above."
)
