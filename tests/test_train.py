"""TP5 : réglages de l'entraînement (src/train.py), sans MLflow."""
import pandas as pd
import pytest

pytest.importorskip("sklearn")
import train  # noqa: E402
from train import construire_pipeline, entrainer  # noqa: E402

TRAIN = pd.DataFrame({
    "review": [f"livraison rapide produit conforme numero {i}" for i in range(12)]
    + [f"produit casse service injoignable numero {i}" for i in range(12)],
    "label": ["positive"] * 12 + ["negative"] * 12,
})
TEST = pd.DataFrame({"review": ["livraison rapide produit conforme", "produit casse service injoignable"],
                     "label": ["positive", "negative"]})


@pytest.mark.parametrize("ngram_max", [0, -1])
def test_ngram_max_inferieur_a_1_refuse(ngram_max):
    """L'exercice du TP : sans validation, construire_pipeline(0, 2, 42) ne levait rien."""
    with pytest.raises(ValueError, match="ngram_max"):
        construire_pipeline(ngram_max, 2, 42)


def test_min_df_et_C_invalides_refuses():
    with pytest.raises(ValueError, match="min_df"):
        construire_pipeline(2, 0, 42)
    with pytest.raises(ValueError, match="C doit"):
        construire_pipeline(2, 2, 42, C=0)


def test_ngram_max_agrandit_le_vocabulaire():
    tailles = [entrainer(TRAIN, TEST, n, 1, 42)[1]["vocabulaire"] for n in (1, 2, 3)]
    assert tailles[0] < tailles[1] < tailles[2]


def test_mesures_dans_les_bornes():
    _, mesures = entrainer(TRAIN, TEST, 2, 1, 42)
    for cle in ("f1_macro", "f1_cv", "accuracy", "recall_negative"):
        assert 0.0 <= mesures[cle] <= 1.0
    assert (mesures["n_train"], mesures["n_test"]) == (24, 2)


def test_main_refuse_ngram_max_avant_tout_calcul(tmp_path, monkeypatch):
    pytest.importorskip("yaml")
    monkeypatch.setattr(train, "MODELE", tmp_path / "m.joblib")
    with pytest.raises(ValueError, match="ngram_max"):
        train.main(["--ngram-max", "0"])
    assert not (tmp_path / "m.joblib").exists()


def test_main_sans_mlflow_ecrit_modele_et_metriques(tmp_path, monkeypatch):
    """Comme dans la CI de base : MLflow absent, l'entraînement marche quand même."""
    pytest.importorskip("yaml")
    import builtins
    import json

    vrai_import = builtins.__import__

    def sans_mlflow(nom, *args, **kwargs):
        if nom == "mlflow" or nom.startswith("mlflow."):
            raise ImportError(nom)
        return vrai_import(nom, *args, **kwargs)

    donnees = tmp_path / "prepared"
    donnees.mkdir()
    TRAIN.to_csv(donnees / "train.csv", index=False)
    TEST.to_csv(donnees / "test.csv", index=False)
    monkeypatch.setattr(train, "MODELE", tmp_path / "models" / "sentiment.joblib")
    monkeypatch.setattr(train, "METRIQUES", tmp_path / "models" / "metrics.json")
    monkeypatch.setattr(train, "RACINE", tmp_path)
    monkeypatch.setattr(builtins, "__import__", sans_mlflow)
    assert train.main(["--donnees", str(donnees), "--ngram-max", "1"]) == 0
    metriques = json.loads((tmp_path / "models" / "metrics.json").read_text(encoding="utf-8"))
    assert "run_mlflow" not in metriques
    assert metriques["ngram_max"] == 1
    assert (tmp_path / "models" / "sentiment.joblib").exists()
