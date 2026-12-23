"""Découpage des documents Markdown en passages adaptés à la recherche."""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

MOTS_MAX = 150
CHEVAUCHEMENT = 20
_WORD = re.compile(r"\S+")


@dataclass(frozen=True)
class Chunk:
    text: str
    section: str
    index: int


def _split_words(text: str, maximum: int, overlap: int) -> list[str]:
    words = _WORD.findall(text)
    if not words:
        return []
    chunks: list[str] = []
    start = 0
    while start < len(words):
        end = min(start + maximum, len(words))
        chunks.append(" ".join(words[start:end]))
        if end == len(words):
            break
        start = end - overlap
    return chunks


def chunk_markdown(
    text: str,
    *,
    maximum: int = MOTS_MAX,
    overlap: int = CHEVAUCHEMENT,
) -> list[Chunk]:
    """Conserve les titres et les coupe en passages avec recouvrement contrôlé."""
    if maximum < 1 or overlap < 0 or overlap >= maximum:
        raise ValueError("Il faut maximum > overlap >= 0.")

    sections: list[tuple[str, list[str]]] = []
    heading = "Introduction"
    paragraphs: list[str] = []
    for line in text.splitlines():
        match = re.match(r"^\s{0,3}#{1,6}\s+(.+?)\s*#*\s*$", line)
        if match:
            if paragraphs:
                sections.append((heading, paragraphs))
            heading = match.group(1).strip()
            paragraphs = []
        elif line.strip():
            paragraphs.append(line.strip())
        elif paragraphs and paragraphs[-1] != "":
            paragraphs.append("")

    if paragraphs:
        sections.append((heading, paragraphs))
    if not sections and text.strip():
        sections.append(("Introduction", [text.strip()]))

    result: list[Chunk] = []
    for section, lines in sections:
        body = "\n".join(lines).strip()
        if not body:
            continue
        title = " ".join(_WORD.findall(section))
        title_words = len(title.split())
        body_limit = maximum - title_words
        if body_limit < 1:
            title = " ".join(title.split()[: maximum - 1])
            body_limit = 1
        body_overlap = min(overlap, body_limit - 1)
        for piece in _split_words(body, body_limit, body_overlap):
            result.append(Chunk(text=f"{title}\n{piece}", section=section, index=len(result)))
    return result


def tp_from_source(source: str) -> str:
    """Extrait un filtre TP à partir du nom de fichier ou du titre."""
    match = re.search(r"TP\s*[-_]?\s*(\d+)", Path(source).stem, re.IGNORECASE)
    return f"TP{match.group(1)}" if match else ""
