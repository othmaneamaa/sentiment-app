"""Indexation du corpus Markdown local."""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path

from rag.chunking import chunk_markdown, tp_from_source
from rag.config import ROOT, settings
from rag.store import collection, encode


def ingest(corpus: Path | None = None, *, clear: bool = False) -> int:
    directory = (corpus or settings.corpus_dir).resolve()
    if not directory.is_dir():
        raise FileNotFoundError(f"Corpus introuvable : {directory}")
    files = sorted(path for path in directory.rglob("*.md") if path.is_file())
    if not files and not clear:
        raise ValueError(f"Aucun fichier Markdown dans {directory}")

    index = collection()
    prepared = []
    for path in files:
        text = path.read_text(encoding="utf-8")
        chunks = chunk_markdown(text)
        if not chunks:
            continue
        try:
            source = path.relative_to(ROOT).as_posix()
        except ValueError:
            source = path.name
        ids = [
            hashlib.sha256(f"{source}:{part.index}:{part.text}".encode("utf-8")).hexdigest()
            for part in chunks
        ]
        metadatas = [
            {
                "source": source,
                "section": part.section,
                "tp": tp_from_source(path.name),
                "citation_id": f"{Path(source).stem}#p{part.index + 1}",
            }
            for part in chunks
        ]
        prepared.append(
            (ids, [part.text for part in chunks], metadatas, encode([part.text for part in chunks]))
        )

    if clear and index.count():
        index.delete(where={"source": {"$ne": ""}})

    total = 0
    for ids, documents, metadatas, embeddings in prepared:
        index.upsert(
            ids=ids,
            documents=documents,
            metadatas=metadatas,
            embeddings=embeddings,
        )
        total += len(ids)
    return total


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--vider", action="store_true", help="Supprime l'index avant de le reconstruire.")
    parser.add_argument("--corpus", type=Path, default=settings.corpus_dir)
    args = parser.parse_args()
    count = ingest(args.corpus, clear=args.vider)
    print(f"Indexation terminée : {count} passages traités.")


if __name__ == "__main__":
    main()
