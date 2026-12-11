"""Raccord entre l'API et le module entraine au TP2.

L'API n'entraine rien et ne connait pas scikit-learn : elle appelle la fonction
predict() de sentiment_app/predict.py, qui charge models/sentiment.joblib une seule fois.
"""
import logging
from pathlib import Path
from typing import Literal, TypedDict

from sentiment_app import predict as _module
from sentiment_app.predict import charger_modele, uri_registre
from sentiment_app.predict import predict as _predict

# TP6 : le chemin du modele vient de l'environnement (MODEL_PATH, ou SENTIMENT_MODELE),
# sinon models/sentiment.joblib. Dans le conteneur : /models/sentiment.joblib, monte en volume.
MODEL_PATH: Path = _module.MODELE

logger = logging.getLogger("uvicorn.error")

# Seuil d'abstention : sous ce score, l'API renvoie INDETERMINE au lieu de forcer un verdict.
# Mesure avec src/courbe_seuil.py : a 0.60, 72 % de reponses, exactitude 0.952, 2 erreurs.
SEUIL_ABSTENTION = 0.60

Label = Literal["POSITIVE", "NEGATIVE", "INDETERMINE"]


class PredictionAPI(TypedDict):
    """Sortie typee de SentimentClassifier.predict()."""
    label: Label
    score: float
    text: str


class SentimentClassifier:
    """Enveloppe du module TP2 avec l'interface attendue par l'API."""

    model_name = "tfidf-logreg (TP2, models/sentiment.joblib)"

    def __init__(self) -> None:
        charger_modele()  # echoue immediatement si le joblib manque : on ne demarre pas sans module
        uri = uri_registre()
        if uri:  # TP5 : modele servi depuis le registre MLflow (SENTIMENT_REGISTRE)
            self.model_name = f"tfidf-logreg (registre MLflow, {uri})"
        logger.info("Modèle chargé depuis %s", uri or _module.MODELE)

    def predict(self, text: str) -> PredictionAPI:
        """Renvoie {'label': ..., 'score': ..., 'text': apercu}."""
        r = _predict(text)  # leve ValueError si le texte est vide
        # Correspondance explicite : mypy ne peut pas verifier .upper()
        if r["label"] == "positive":
            label: Label = "POSITIVE"
        elif r["label"] == "negative":
            label = "NEGATIVE"
        else:
            raise ValueError(f"etiquette inconnue : {r['label']!r}")
        score = float(r["score"])
        # Abstention : le module n'est pas assez sur de lui
        if score < SEUIL_ABSTENTION:
            label = "INDETERMINE"
        return {"label": label, "score": score, "text": text[:100]}


def load_model() -> SentimentClassifier:
    """Construit le classifier (le cache de chargement est dans sentiment_app/predict.py)."""
    return SentimentClassifier()