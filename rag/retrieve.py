"""Recherche vectorielle avec score cosinus et filtre de TP facultatif."""
from __future__ import annotations

from rag.config import settings
from rag.schemas import Passage
from rag.store import collection, encode


def search(question: str, *, tp: str | None = None, top_k: int | None = None) -> list[Passage]:
    index = collection()
    if index.count() == 0:
        return []
    filters = {"tp": tp.upper()} if tp else None
    result = index.query(
        query_embeddings=encode([question]),
        n_results=min(top_k or settings.rag_k, index.count()),
        where=filters,
        include=["documents", "metadatas", "distances"],
    )
    documents = (result.get("documents") or [[]])[0]
    metadatas = (result.get("metadatas") or [[]])[0]
    distances = (result.get("distances") or [[]])[0]
    passages: list[Passage] = []
    for text, metadata, distance in zip(documents, metadatas, distances, strict=True):
        if not metadata:
            continue
        score = max(-1.0, min(1.0, 1.0 - float(distance)))
        passages.append(
            Passage(
                citation_id=str(metadata["citation_id"]),
                source=str(metadata["source"]),
                section=str(metadata.get("section", "")),
                tp=str(metadata.get("tp", "")),
                text=str(text),
                score=score,
            )
        )
    return passages
