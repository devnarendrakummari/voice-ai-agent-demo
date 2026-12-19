"""Tiny knowledge base with lexical retrieval.

In production this layer is a vector-store RAG pipeline (FAISS/ChromaDB/
Pinecone). The interface -- ``search(query) -> (entry, confidence)`` -- is
deliberately the same shape so the provider can be swapped without touching
the conversation logic.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

STOP = {"the", "a", "an", "is", "are", "i", "my", "me", "to", "of", "for",
        "what", "when", "how", "can", "please", "do", "does", "it", "in", "on"}


def tokens(text: str) -> set[str]:
    return {t for t in re.findall(r"[a-z0-9]+", text.lower()) if t not in STOP}


@dataclass(frozen=True)
class Entry:
    id: str
    topic: str
    keywords: tuple[str, ...]
    answer: str


class KnowledgeBase:
    def __init__(self, entries: list[Entry]):
        self.entries = entries

    @classmethod
    def from_file(cls, path: str | Path) -> "KnowledgeBase":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls([Entry(e["id"], e["topic"], tuple(e["keywords"]), e["answer"])
                    for e in raw])

    def search(self, query: str) -> tuple[Entry | None, float]:
        """Return best entry and a 0..1 confidence (keyword coverage)."""
        q = tokens(query)
        if not q:
            return None, 0.0
        best, best_score = None, 0.0
        for entry in self.entries:
            kw = set()
            for k in entry.keywords:
                kw |= tokens(k)
            if not kw:
                continue
            score = len(q & kw) / len(kw)
            if score > best_score:
                best, best_score = entry, score
        return best, round(best_score, 3)
