"""TP5 : cohérence entre dvc.yaml, params.yaml, MLproject et python_env.yaml."""
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

RACINE = Path(__file__).resolve().parents[1]


def lire(nom: str) -> dict:
    return yaml.safe_load((RACINE / nom).read_text(encoding="utf-8"))


def test_chaque_parametre_du_pipeline_existe_dans_params_yaml():
    params = lire("params.yaml")
    for nom, etape in lire("dvc.yaml")["stages"].items():
        for cle in etape.get("params", []):
            section, reglage = cle.split(".")
            assert reglage in params[section], f"{nom} : {cle} absent de params.yaml"


def test_les_scripts_et_entrees_declares_existent():
    for etape in lire("dvc.yaml")["stages"].values():
        script = etape["cmd"].split()[1]
        assert (RACINE / script).exists(), script
        assert script in etape["deps"], f"{script} doit être une dépendance de son étape"


def test_train_depend_de_la_sortie_de_prepare():
    etapes = lire("dvc.yaml")["stages"]
    assert "data/prepared" in etapes["prepare"]["outs"]
    assert "data/prepared" in etapes["train"]["deps"]


def test_sorties_de_train_identiques_au_code():
    import train

    etape = lire("dvc.yaml")["stages"]["train"]
    assert train.MODELE.relative_to(RACINE).as_posix() in etape["outs"]
    metriques = [next(iter(m)) if isinstance(m, dict) else m for m in etape["metrics"]]
    assert train.METRIQUES.relative_to(RACINE).as_posix() in metriques


def test_mlproject_et_son_environnement():
    projet = lire("MLproject")
    assert (RACINE / projet["python_env"]).exists()
    entree = projet["entry_points"]["train"]
    assert "ngram_max" in entree["parameters"]
    assert "{ngram_max}" in entree["command"]
    assert entree["parameters"]["ngram_max"]["default"] == lire("params.yaml")["train"]["ngram_max"]
    env = lire("python_env.yaml")
    assert any(dep.lower().startswith("mlflow") for dep in env["dependencies"])


def test_seuil_de_promotion_coherent_avec_test_model():
    from tests.test_model import SEUIL_F1

    assert lire("params.yaml")["promote"]["min_f1"] == SEUIL_F1
