"""TP5 : promotion du meilleur run dans le registre (src/promote.py).

Ignorés si MLflow n'est pas installé.
"""
import pytest

mlflow = pytest.importorskip("mlflow")
import promote  # noqa: E402
from tests.test_mlflow_tracking import lancer, suivi  # noqa: E402, F401  (fixture partagée)


def test_promotion_acceptee_pose_l_alias(suivi):  # noqa: F811
    lancer(1)
    meilleur = lancer(2)
    f1 = suivi.get_run(meilleur).data.metrics["f1_macro"]
    r = promote.promouvoir(min_f1=0.0)
    assert r["promu"] and r["version"] == 1
    version = suivi.get_model_version_by_alias(promote.NOM_MODELE, promote.ALIAS)
    assert version.run_id == suivi.get_run(r["run_id"]).info.run_id
    assert r["f1"] >= f1


def test_refus_sous_le_seuil_sans_alias(suivi):  # noqa: F811
    lancer()
    r = promote.promouvoir(min_f1=1.01)
    assert r["promu"] is False and r["version"] is None
    with pytest.raises(mlflow.exceptions.MlflowException):
        suivi.get_model_version_by_alias(promote.NOM_MODELE, promote.ALIAS)


def test_codes_de_retour(suivi, capsys):  # noqa: F811
    lancer()
    assert promote.main(["--min-f1", "1.01"]) == 1
    assert "Refusé" in capsys.readouterr().out
    assert promote.main(["--min-f1", "0"]) == 0
    assert "Promu : version 1" in capsys.readouterr().out


def test_aucun_run(tmp_path, monkeypatch):
    uri = f"sqlite:///{(tmp_path / 'vide.db').as_posix()}"
    mlflow.set_tracking_uri(uri)
    try:
        with pytest.raises(LookupError):
            promote.promouvoir(0.5, experience="inexistante")
    finally:
        mlflow.set_tracking_uri(None)


def test_le_modele_promu_se_charge_par_son_alias(suivi):  # noqa: F811
    lancer()
    promote.promouvoir(min_f1=0.0)
    from sentiment_app.predict import charger_registre

    modele = charger_registre("models:/sentiment@champion")
    assert list(modele.predict(["produit casse service injoignable"])) == ["negative"]
