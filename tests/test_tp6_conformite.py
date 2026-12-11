"""Tests de conformité du TP6 (Docker et Compose) : ils lisent les fichiers, sans lancer Docker.

Le test de réception qui démarre vraiment la pile est scripts/smoke_test.py.
"""
import re
from pathlib import Path

import pytest
import yaml

RACINE = Path(__file__).resolve().parents[1]


def lire(nom: str) -> str:
    chemin = RACINE / nom
    assert chemin.exists(), f"{nom} absent"
    return chemin.read_text(encoding="utf-8")


def instructions(nom: str) -> list[str]:
    """Les instructions d'un Dockerfile, sans commentaires, lignes continuées recollées."""
    texte = re.sub(r"\\\r?\n", " ", lire(nom))
    return [ligne.strip() for ligne in texte.splitlines() if ligne.strip() and not ligne.strip().startswith("#")]


def etape_finale(nom: str = "Dockerfile") -> list[str]:
    lignes = instructions(nom)
    debut = max(i for i, ligne in enumerate(lignes) if ligne.upper().startswith("FROM "))
    return lignes[debut:]


@pytest.fixture(scope="module")
def compose() -> dict:
    return yaml.safe_load(lire("docker-compose.yml"))


# --- T1, T2 : configuration et chemin du modèle ---

def test_gitignore_contient_env():
    assert ".env" in [ligne.strip() for ligne in lire(".gitignore").splitlines()]


def test_chemin_du_modele_lu_dans_l_environnement(monkeypatch, tmp_path):
    from sentiment_app import predict

    monkeypatch.delenv("SENTIMENT_MODELE", raising=False)
    monkeypatch.setenv("MODEL_PATH", str(tmp_path / "ailleurs.joblib"))
    assert predict.chemin_modele() == tmp_path / "ailleurs.joblib"
    assert "MODEL_PATH" in lire("api/model.py")


# --- T3 : contexte de build ---

@pytest.mark.parametrize("motif", [".env", ".venv", ".git", "models/"])
def test_dockerignore_exclut(motif):
    lignes = [ligne.strip() for ligne in lire(".dockerignore").splitlines()]
    assert motif in lignes or motif.rstrip("/") in lignes


# --- T5 : Dockerfile final (cache, pip, utilisateur, sonde, CMD) ---

def test_cache_dependances_avant_code():
    lignes = etape_finale("etapes/Dockerfile.v2")
    install = next(i for i, ligne in enumerate(lignes) if "pip install" in ligne)
    code = next(i for i, ligne in enumerate(lignes) if ligne.startswith("COPY api"))
    copie_requirements = next(i for i, ligne in enumerate(lignes) if ligne.startswith("COPY requirements"))
    assert copie_requirements < install < code


def test_pip_sans_cache():
    assert "PIP_NO_CACHE_DIR=1" in lire("Dockerfile") or "--no-cache-dir" in lire("Dockerfile")


def test_utilisateur_non_root():
    users = [ligne.split()[1] for ligne in etape_finale() if ligne.upper().startswith("USER ")]
    assert users and users[-1] not in ("root", "0")


def test_healthcheck_present():
    assert any(ligne.upper().startswith("HEALTHCHECK") and "/health" in ligne for ligne in etape_finale())


def test_commande_forme_exec():
    cmd = [ligne for ligne in etape_finale() if ligne.upper().startswith("CMD")][-1]
    assert cmd[3:].strip().startswith("[") and '"0.0.0.0"' in cmd


def test_image_de_base_epinglee():
    bases = [ligne.split()[1] for ligne in instructions("Dockerfile") if ligne.upper().startswith("FROM ")]
    assert bases and all(":" in b and not b.endswith(":latest") for b in bases)


# --- T7 : deux étapes ---

def test_construction_en_deux_etapes():
    lignes = instructions("Dockerfile")
    assert sum(ligne.upper().startswith("FROM ") for ligne in lignes) == 2
    assert any(" AS builder" in ligne for ligne in lignes)
    assert any(ligne.startswith("COPY --from=builder") for ligne in lignes)


def test_versions_intermediaires_gardees():
    assert (RACINE / "etapes" / "Dockerfile.v1").exists()
    assert (RACINE / "etapes" / "Dockerfile.v2").exists()


# --- T8 à T11 : Compose ---

def test_compose_services_api_ui(compose):
    assert {"api", "ui"} <= set(compose["services"])
    assert compose["services"]["ui"]["build"]["dockerfile"] == "ui/Dockerfile"


def test_compose_ui_attend_api_healthy(compose):
    assert compose["services"]["ui"]["depends_on"]["api"]["condition"] == "service_healthy"


def test_compose_ui_joint_api_par_son_nom(compose):
    assert compose["services"]["ui"]["environment"]["API_URL"] == "http://api:8000"


def test_compose_modele_en_volume_lecture_seule(compose):
    api = compose["services"]["api"]
    assert "./models:/models:ro" in api["volumes"]
    assert api["environment"]["MODEL_PATH"] == "/models/sentiment.joblib"


def test_compose_ports_et_journaux_configurables(compose):
    assert "${API_PORT:-8000}:8000" in compose["services"]["api"]["ports"]
    assert "${UI_PORT:-8501}:8501" in compose["services"]["ui"]["ports"]
    exemple = lire(".env.example")
    for variable in ("API_PORT", "UI_PORT", "UVICORN_LOG_LEVEL", "MLFLOW_PORT"):
        assert f"{variable}=" in exemple


def test_mlflow_est_facultatif(compose):
    mlflow = compose["services"]["mlflow"]
    assert mlflow["profiles"] == ["tracking"]
    assert "mlflow-data" in compose["volumes"]
