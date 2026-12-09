"""TP5 : chaque entraînement crée un run MLflow complet (paramètres, métriques, modèle).

Ignorés si MLflow n'est pas installé (pip install -r requirements-mlops.txt).
"""
import pandas as pd
import pytest

mlflow = pytest.importorskip("mlflow")
import train  # noqa: E402

TRAIN = pd.DataFrame({
    "review": [f"livraison rapide produit conforme numero {i}" for i in range(10)]
    + [f"produit casse service injoignable numero {i}" for i in range(10)],
    "label": ["positive"] * 10 + ["negative"] * 10,
})
TEST = TRAIN.iloc[[0, 10]]


@pytest.fixture
def suivi(tmp_path, monkeypatch):
    """Base MLflow jetable : les essais des tests ne polluent pas celle du poste."""
    uri = f"sqlite:///{(tmp_path / 'mlflow.db').as_posix()}"
    monkeypatch.setenv("MLFLOW_TRACKING_URI", uri)
    mlflow.set_tracking_uri(uri)
    mlflow.create_experiment(train.EXPERIENCE, artifact_location=(tmp_path / "artefacts").as_uri())
    monkeypatch.setattr(train, "METRIQUES", tmp_path / "metrics.json")
    yield mlflow.MlflowClient()
    mlflow.set_tracking_uri(None)


def lancer(ngram_max: int = 2) -> str:
    pipeline, mesures = train.entrainer(TRAIN, TEST, ngram_max, 1, 42)
    params = {"ngram_max": ngram_max, "min_df": 1, "C": 1.0, "seed": 42, "source": "test"}
    run_id = train.journaliser(pipeline, params, {"source": "test", **mesures})
    assert run_id is not None
    return run_id


def test_run_termine_avec_parametres_et_metriques(suivi):
    run = suivi.get_run(lancer(3))
    assert run.info.status == "FINISHED"
    assert run.info.run_name == "tfidf-logreg-ngram3"
    assert run.data.params["ngram_max"] == "3"
    assert 0.0 <= run.data.metrics["f1_macro"] <= 1.0
    assert "f1_cv" in run.data.metrics
    assert {"git_commit", "donnees_md5"} <= set(run.data.tags)


def test_metrics_json_joint_au_run_et_relie_au_run(suivi):
    run_id = lancer()
    assert "metrics.json" in [a.path for a in suivi.list_artifacts(run_id)]
    assert run_id in train.METRIQUES.read_text(encoding="utf-8")


def test_modele_rechargeable(suivi):
    modele = mlflow.sklearn.load_model(f"runs:/{lancer()}/model")
    assert list(modele.predict(["livraison rapide produit conforme"])) == ["positive"]
    assert modele.predict_proba(["produit casse"]).shape == (1, 2)
