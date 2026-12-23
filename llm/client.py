"""Client OpenAI-compatible pour Ollama ou un autre endpoint local."""
from __future__ import annotations

import json
import time
from typing import Any

from pydantic import ValidationError

from rag.config import settings
from rag.schemas import LLMAnswer


class LLMError(RuntimeError):
    """Erreur explicite de configuration, transport ou format du modèle."""


def _client() -> Any:
    try:
        from openai import OpenAI
    except ImportError as exc:
        raise LLMError("Client absent : installez les dépendances de requirements-rag.txt.") from exc
    if not settings.llm_api_key:
        raise LLMError("LLM_API_KEY est vide.")
    return OpenAI(
        base_url=settings.llm_base_url,
        api_key=settings.llm_api_key,
        timeout=settings.llm_timeout,
    )


def generate_json(messages: list[dict[str, str]]) -> tuple[LLMAnswer, dict[str, Any]]:
    """Demande un JSON validé, avec une seule relance si la sortie est invalide."""
    client = _client()
    current_messages = messages
    started = time.perf_counter()
    last_error: Exception | None = None

    for attempt in range(2):
        try:
            response = client.chat.completions.create(
                model=settings.llm_model,
                temperature=settings.llm_temperature,
                max_tokens=settings.llm_max_tokens,
                response_format={"type": "json_object"},
                messages=current_messages,
            )
            content = response.choices[0].message.content
            if not content:
                raise LLMError("Le modèle a retourné une réponse vide.")
            answer = LLMAnswer.model_validate(json.loads(content))
            usage = {
                "latence_ms": round((time.perf_counter() - started) * 1000),
                "prompt_tokens": getattr(response.usage, "prompt_tokens", None),
                "completion_tokens": getattr(response.usage, "completion_tokens", None),
            }
            return answer, usage
        except (json.JSONDecodeError, ValidationError, IndexError, LLMError) as exc:
            last_error = exc
            if attempt == 0:
                current_messages = [
                    *messages,
                    {
                        "role": "assistant",
                        "content": "La réponse précédente était invalide.",
                    },
                    {
                        "role": "user",
                        "content": (
                            "Réponds à nouveau avec un objet JSON valide contenant "
                            "answer, citations et abstention."
                        ),
                    },
                ]
        except Exception as exc:
            raise LLMError(f"Échec de l'appel au modèle local : {exc}") from exc

    raise LLMError("Le modèle n'a pas produit de réponse JSON valide après une relance.") from last_error


def complete(prompt: str) -> tuple[str, dict[str, Any]]:
    """Retourne une réponse texte pour les exercices T1 et T3."""
    client = _client()
    started = time.perf_counter()
    response = client.chat.completions.create(
        model=settings.llm_model,
        temperature=settings.llm_temperature,
        max_tokens=settings.llm_max_tokens,
        messages=[{"role": "user", "content": prompt}],
    )
    text = response.choices[0].message.content
    if not text:
        raise LLMError("Le modèle a retourné une réponse vide.")
    return text, {
        "latence_ms": round((time.perf_counter() - started) * 1000),
        "prompt_tokens": getattr(response.usage, "prompt_tokens", None),
        "completion_tokens": getattr(response.usage, "completion_tokens", None),
    }
