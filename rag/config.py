"""Configuration commune au pipeline RAG."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")


def _float(name: str, default: str) -> float:
    try:
        return float(os.getenv(name, default))
    except ValueError as exc:
        raise ValueError(f"{name} doit être un nombre.") from exc


def _int(name: str, default: str) -> int:
    try:
        return int(os.getenv(name, default))
    except ValueError as exc:
        raise ValueError(f"{name} doit être un entier.") from exc


@dataclass(frozen=True)
class Settings:
    llm_base_url: str
    llm_api_key: str
    llm_model: str
    llm_temperature: float
    llm_max_tokens: int
    llm_timeout: float
    emb_model: str
    chroma_dir: Path
    corpus_dir: Path
    rag_threshold: float
    rag_k: int


def load_settings() -> Settings:
    threshold = _float("RAG_SEUIL", "0.65")
    top_k = _int("RAG_K", "4")
    temperature = _float("LLM_TEMPERATURE", "0")
    max_tokens = _int("LLM_MAX_TOKENS", "512")
    timeout = _float("LLM_TIMEOUT", "120")
    if not 0 <= threshold <= 1:
        raise ValueError("RAG_SEUIL doit être compris entre 0 et 1.")
    if not 1 <= top_k <= 20:
        raise ValueError("RAG_K doit être compris entre 1 et 20.")
    if not 0 <= temperature <= 2 or max_tokens < 1 or timeout <= 0:
        raise ValueError("Les réglages LLM_TEMPERATURE, LLM_MAX_TOKENS et LLM_TIMEOUT sont invalides.")

    chroma = Path(os.getenv("CHROMA_DIR", "data/chroma"))
    if not chroma.is_absolute():
        chroma = ROOT / chroma
    corpus = Path(os.getenv("RAG_CORPUS_DIR", "data/corpus"))
    if not corpus.is_absolute():
        corpus = ROOT / corpus
    return Settings(
        llm_base_url=os.getenv("LLM_BASE_URL", "http://localhost:11434/v1").rstrip("/"),
        llm_api_key=os.getenv("LLM_API_KEY", "ollama"),
        llm_model=os.getenv("LLM_MODEL", "qwen2.5:3b"),
        llm_temperature=temperature,
        llm_max_tokens=max_tokens,
        llm_timeout=timeout,
        emb_model=os.getenv("EMB_MODEL", "ibm-granite/granite-embedding-107m-multilingual"),
        chroma_dir=chroma,
        corpus_dir=corpus,
        rag_threshold=threshold,
        rag_k=top_k,
    )


settings = load_settings()
