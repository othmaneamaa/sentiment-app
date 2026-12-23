"""Vérifications HTTP non destructives de l'API utilisée par l'interface RAG."""
from __future__ import annotations

import argparse
import os
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
CLIENT_KEY = os.getenv("API_KEY", "")
ADMIN_KEY = os.getenv("RAG_ADMIN_API_KEY", "")
TIMEOUT = 180
results: list[tuple[str, bool, str]] = []


def check(name: str, ok: bool, detail: str = "") -> None:
    results.append((name, ok, detail))
    print(f"  [{'OK' if ok else 'ÉCHEC':<5}] {name}{': ' + detail if detail else ''}")


def request(method: str, path: str, *, key: str | None = None, **kwargs):
    headers = kwargs.pop("headers", {})
    if key:
        headers["X-API-Key"] = key
    return requests.request(
        method,
        f"{API_URL}{path}",
        headers=headers,
        timeout=TIMEOUT,
        **kwargs,
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sans-llm", action="store_true", help="Ne pose pas de question générative.")
    args = parser.parse_args()
    print(f"== Vérification API RAG : {API_URL} ==")

    try:
        stats = request("GET", "/v1/rag/stats", key=CLIENT_KEY)
    except requests.RequestException as exc:
        check("API et index", False, str(exc))
        return 1
    check("API et index", stats.status_code == 200 and stats.json().get("chunks", 0) > 0,
          stats.text[:240])
    if stats.status_code != 200:
        return 1

    invalid = request("POST", "/v1/rag/ask", key=CLIENT_KEY, json={"question": "ok"})
    check("Validation de question", invalid.status_code == 422, f"HTTP {invalid.status_code}")

    unauthorized = request("POST", "/v1/rag/ask", json={"question": "question valide"})
    check("Authentification", unauthorized.status_code == 401, f"HTTP {unauthorized.status_code}")

    client_cannot_ingest = request("POST", "/v1/rag/ingest", key=CLIENT_KEY, json={})
    check("Ingestion réservée à l'admin", client_cannot_ingest.status_code == 403,
          f"HTTP {client_cannot_ingest.status_code}")

    if not args.sans_llm:
        answer = request(
            "POST",
            "/v1/rag/ask",
            key=CLIENT_KEY,
            json={"question": "Quel modèle de langage local est utilisé pour le TP7 ?", "tp": "TP7"},
        )
        if answer.status_code == 200:
            body = answer.json()
            candidate_ids = {passage["citation_id"] for passage in body["passages"]}
            cited_ids = {citation["citation_id"] for citation in body["citations"]}
            valid = body["abstention"] or bool(cited_ids) and cited_ids.issubset(candidate_ids)
            check("Réponse et citations", valid, f"HTTP 200, abstention={body['abstention']}")
        else:
            check("Réponse et citations", False, f"HTTP {answer.status_code}: {answer.text[:240]}")

    passed = sum(ok for _name, ok, _detail in results)
    failed = len(results) - passed
    print(f"\nRésultat : {passed}/{len(results)} vérifications réussies, {failed} échec(s)")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
