"""Contrôle T0 des prérequis locaux du TP7."""
from __future__ import annotations

import importlib.metadata
import json
import shutil
import sys
import time
from pathlib import Path
from urllib.error import URLError
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parent
OLLAMA_URL = "http://localhost:11434"
MODEL = "ibm-granite/granite-embedding-107m-multilingual"
results: list[tuple[str, str, bool]] = []


def record(name: str, message: str, ok: bool) -> None:
    results.append((name, message, ok))
    print(f"  [{'OK' if ok else 'ÉCHEC':<7}] {name}  {message}")


def check_python() -> None:
    current = sys.version_info
    valid = (3, 11) <= current[:2] <= (3, 13)
    record("P1", f"Python {current.major}.{current.minor}.{current.micro}", valid)


def check_packages() -> None:
    names = {
        "openai": "openai",
        "python-dotenv": "python-dotenv",
        "pydantic": "pydantic",
        "sentence-transformers": "sentence-transformers",
        "chromadb": "chromadb",
        "torch": "torch",
    }
    versions: list[str] = []
    missing: list[str] = []
    for label, package in names.items():
        try:
            versions.append(f"{label} {importlib.metadata.version(package)}")
        except importlib.metadata.PackageNotFoundError:
            missing.append(label)
    try:
        import pydantic

        if int(pydantic.__version__.split(".", 1)[0]) < 2:
            missing.append("pydantic 2.x requis")
    except (ImportError, ValueError):
        missing.append("pydantic 2.x requis")
    try:
        import torch

        if torch.version.cuda is not None:
            missing.append("PyTorch CPU conseillé")
        versions.append(f"torch {torch.__version__}+cpu")
    except ImportError:
        pass
    record("P2", " | ".join(versions) if not missing else f"Manque : {', '.join(missing)}", not missing)


def check_ollama() -> tuple[str, list[str]]:
    try:
        with urlopen(f"{OLLAMA_URL}/v1/models", timeout=4) as response:
            payload = json.loads(response.read().decode("utf-8"))
        models = [item.get("id", "") for item in payload.get("data", [])]
        record("P3", f"serveur joignable ({len(models)} modèle(s))", True)
        return "OK", models
    except (OSError, URLError, ValueError, json.JSONDecodeError) as exc:
        record("P3", f"serveur injoignable sur {OLLAMA_URL}: {exc}", False)
        return "ERREUR", []


def check_language_model(models: list[str]) -> str | None:
    preferred = "qwen2.5:3b"
    fallback = "llama3.2:1b"
    if any(preferred in name for name in models):
        record("P4", f"modèle {preferred} présent", True)
        return preferred
    if any(fallback in name for name in models):
        record("P4", f"{fallback} présent (repli acceptable)", True)
        return fallback
    record("P4", f"téléchargez {preferred} (ou {fallback}) avec ollama pull", False)
    return None


def check_generation(model_name: str | None) -> None:
    if model_name is None:
        record("P5", "non exécutée : aucun modèle Ollama installé", False)
        return
    try:
        from openai import OpenAI

        started = time.perf_counter()
        response = OpenAI(base_url=f"{OLLAMA_URL}/v1", api_key="ollama", timeout=120).chat.completions.create(
            model=model_name,
            temperature=0,
            max_tokens=64,
            response_format={"type": "json_object"},
            messages=[{"role": "user", "content": 'Réponds uniquement en JSON : {"ok": true}'}],
        )
        content = response.choices[0].message.content or ""
        payload = json.loads(content)
        valid = payload.get("ok") is True
        elapsed = time.perf_counter() - started
        record("P5", f"génération JSON valide en {elapsed:.1f} s", valid)
    except Exception as exc:
        record("P5", f"échec de génération JSON : {exc}", False)


def check_embeddings() -> None:
    try:
        from sentence_transformers import SentenceTransformer

        started = time.perf_counter()
        model = SentenceTransformer(MODEL).float()
        vectors = model.encode(
            ["Une API permet aux logiciels de communiquer.", "Une interface relie des applications.",
             "Les fleurs poussent dans un jardin."],
            normalize_embeddings=True,
        )
        close = float(vectors[0] @ vectors[1])
        far = float(vectors[0] @ vectors[2])
        dimension = int(vectors.shape[1])
        valid = dimension == 384 and close > far
        record(
            "P6",
            f"embeddings {dimension}, {time.perf_counter() - started:.1f} s, "
            f"proche {close:.2f} > loin {far:.2f}",
            valid,
        )
    except Exception as exc:
        record("P6", f"modèle d'embedding absent ou inutilisable : {exc}", False)


def check_disk() -> None:
    free_gb = shutil.disk_usage(ROOT).free / (1024**3)
    record("P7", f"{free_gb:.1f} Go libres (6 Go conseillés)", free_gb >= 6)


def main() -> int:
    print("== Prérequis du TP7 ==")
    check_python()
    check_packages()
    status, models = check_ollama()
    selected = check_language_model(models) if status == "OK" else None
    if status != "OK":
        record("P4", "vérification impossible : Ollama ne répond pas", False)
    check_generation(selected)
    check_embeddings()
    check_disk()
    passed = sum(ok for _name, _message, ok in results)
    failed = len(results) - passed
    print(f"\nRésultat : {passed}/7 vérifications réussies, 0 attention, {failed} échec(s)")
    return int(failed > 0)


if __name__ == "__main__":
    raise SystemExit(main())
