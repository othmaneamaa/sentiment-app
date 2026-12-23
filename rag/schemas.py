"""Contrats du pipeline RAG et de ses réponses."""
from pydantic import BaseModel, Field


class LLMAnswer(BaseModel):
    """Format JSON demandé au modèle, validé avant toute utilisation."""

    answer: str = Field(max_length=4000)
    citations: list[str] = Field(default_factory=list, max_length=10)
    abstention: bool = False


class Passage(BaseModel):
    citation_id: str
    source: str
    section: str
    tp: str = ""
    text: str
    score: float = Field(ge=-1, le=1)


class Citation(BaseModel):
    citation_id: str
    source: str
    section: str


class RagResponse(BaseModel):
    question: str
    answer: str
    abstention: bool
    llm_appele: bool
    citations: list[Citation]
    citations_rejetees: list[str]
    passages: list[Passage]
    latence_ms: int = Field(ge=0)


class RagStats(BaseModel):
    chunks: int
    documents: list[str]
    seuil: float
    top_k: int
    modele_llm: str
    local: bool
