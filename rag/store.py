"""Accès paresseux à ChromaDB et au modèle d'embedding."""
from __future__ import annotations

from functools import lru_cache
from typing import Any

from rag.config import settings


class RagUnavailableError(RuntimeError):
    """L'index ou une dépendance du RAG n'est pas disponible."""


@lru_cache(maxsize=1)
def embedding_model() -> Any:
    try:
        from sentence_transformers import SentenceTransformer
    except ImportError as exc:
        raise RagUnavailableError(
            "Dépendances RAG absentes : installez requirements-rag.txt et PyTorch CPU."
        ) from exc
    try:
        return SentenceTransformer(settings.emb_model).float()
    except Exception as exc:
        raise RagUnavailableError(
            f"Modèle d'embedding indisponible : {settings.emb_model}. "
            "Téléchargez-le avant d'activer HF_HUB_OFFLINE."
        ) from exc


@lru_cache(maxsize=1)
def collection() -> Any:
    try:
        import chromadb
    except ImportError as exc:
        raise RagUnavailableError(
            "ChromaDB absent : installez les dépendances de requirements-rag.txt."
        ) from exc
    settings.chroma_dir.mkdir(parents=True, exist_ok=True)
    client = chromadb.PersistentClient(path=str(settings.chroma_dir))
    return client.get_or_create_collection(
        name="cours",
        metadata={"hnsw:space": "cosine"},
    )


def encode(texts: list[str]) -> list[list[float]]:
    vectors = embedding_model().encode(texts, convert_to_numpy=True)
    return vectors.astype("float32").tolist()


def get_stats() -> tuple[int, list[str]]:
    index = collection()
    result = index.get(include=["metadatas"])
    metadatas = result.get("metadatas") or []
    documents = sorted(
        {str(metadata["source"]) for metadata in metadatas if metadata and metadata.get("source")}
    )
    return index.count(), documents
