"""TP5 : l'API peut servir le modèle du registre MLflow (variable SENTIMENT_REGISTRE)."""
import api.model
import predict
from api.model import SentimentClassifier


def test_sans_variable_le_joblib_local(monkeypatch):
    monkeypatch.delenv("SENTIMENT_REGISTRE", raising=False)
    assert predict.uri_registre() is None


def test_nom_du_modele_indique_le_registre(monkeypatch):
    monkeypatch.setenv("SENTIMENT_REGISTRE", "models:/sentiment@champion")
    monkeypatch.setattr(api.model, "charger_modele", lambda: None)
    assert predict.uri_registre() == "models:/sentiment@champion"
    assert SentimentClassifier().model_name == "tfidf-logreg (registre MLflow, models:/sentiment@champion)"


def test_charger_modele_passe_par_le_registre(monkeypatch):
    monkeypatch.setenv("SENTIMENT_REGISTRE", "models:/sentiment@champion")
    monkeypatch.setattr(predict, "charger_registre", lambda uri: f"modele de {uri}")
    predict.charger_modele.cache_clear()
    try:
        assert predict.charger_modele() == "modele de models:/sentiment@champion"
    finally:
        predict.charger_modele.cache_clear()
