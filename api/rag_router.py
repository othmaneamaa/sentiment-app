"""Routes de l'assistant documentaire RAG (TP7)."""
import re
from typing import Annotated
from urllib.parse import urlparse

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field, field_validator

from api.securite import exiger
from rag.schemas import RagResponse, RagStats
from rag.store import RagUnavailableError

router = APIRouter(prefix="/v1/rag", tags=["rag"])


class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)
    tp: str | None = None
    k: int | None = Field(default=None, ge=1, le=8)

    @field_validator("question")
    @classmethod
    def question_non_vide(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("La question ne peut pas être vide.")
        return value.strip()

    @field_validator("tp")
    @classmethod
    def tp_valide(cls, value: str | None) -> str | None:
        if value is not None and not re.fullmatch(r"TP\d+", value, flags=re.IGNORECASE):
            raise ValueError("Le filtre TP doit être au format TP7.")
        return value.upper() if value else value


class IngestResponse(BaseModel):
    chunks: int
    documents: list[str]


RagClient = Annotated[str, Depends(exiger("client", "admin"))]
RagAdmin = Annotated[str, Depends(exiger("admin"))]


@router.post(
    "/ask",
    response_model=RagResponse,
    summary="Répondre à une question avec des citations vérifiées",
)
def ask(body: AskRequest, _role: RagClient) -> RagResponse:
    from llm.client import LLMError
    from rag.generate import answer_question

    try:
        return answer_question(body.question, tp=body.tp, top_k=body.k)
    except RagUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except LLMError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.get("/stats", response_model=RagStats, summary="État de l'index RAG")
def stats(_role: RagClient) -> RagStats:
    from rag.store import get_stats

    try:
        chunks, documents = get_stats()
    except RagUnavailableError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    from rag.config import settings

    return RagStats(
        chunks=chunks,
        documents=documents,
        seuil=settings.rag_threshold,
        top_k=settings.rag_k,
        modele_llm=settings.llm_model,
        local=urlparse(settings.llm_base_url).hostname in {"localhost", "127.0.0.1", "::1"},
    )


@router.post(
    "/ingest",
    response_model=IngestResponse,
    summary="Réindexer le corpus local (admin uniquement)",
)
def ingest_corpus(_role: RagAdmin) -> IngestResponse:
    from rag.config import settings
    from rag.ingest import ingest
    from rag.store import get_stats

    try:
        count = ingest(settings.corpus_dir, clear=True)
        _chunks, documents = get_stats()
    except (RagUnavailableError, FileNotFoundError, ValueError) as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return IngestResponse(chunks=count, documents=documents)
