#!/usr/bin/env python
"""Prediction unitaire : la fonction que l'API de la semaine 3 appellera.

Usage :
  python src/predict.py "Livraison rapide, tres satisfait"
  >>> from predict import predict ; predict("texte")

Le modele est cherchable par la variable d'environnement MODEL_PATH (TP6, Docker)
ou SENTIMENT_MODELE ; sinon, on utilise models/sentiment.joblib a la racine du depot.

TP5 (MLflow) : avec SENTIMENT_REGISTRE=models:/sentiment@champion, le modele vient du
registre MLflow, et l'API sert la version qui porte l'alias champion.
  python src/predict.py --registre "Livraison rapide, tres satisfait"
"""
import os
import sys
from functools import lru_cache
from pathlib import Path
from typing import Literal, TypedDict

import joblib

RACINE = Path(__file__).resolve().parents[1]


def chemin_modele() -> Path:
    """MODEL_PATH ou SENTIMENT_MODELE si l'une est definie, sinon le modele entraine dans le depot.

    TP6 : dans le conteneur, MODEL_PATH=/models/sentiment.joblib (dossier monte en volume).
    """
    valeur = os.environ.get("MODEL_PATH") or os.environ.get("SENTIMENT_MODELE")
    return Path(valeur) if valeur else RACINE / "models" / "sentiment.joblib"


MODELE = chemin_modele()
URI_REGISTRE = "models:/sentiment@champion"


def uri_registre() -> str | None:
    """SENTIMENT_REGISTRE si elle est definie : le modele est alors lu dans le registre MLflow."""
    return os.environ.get("SENTIMENT_REGISTRE") or None


def charger_registre(uri: str = URI_REGISTRE):
    """Charge la version du registre designee par son alias, sans citer de numero de version.

    mlflow.sklearn (et non mlflow.pyfunc) : on retrouve le pipeline scikit-learn, donc
    predict_proba, qui donne le score de confiance et l'abstention.
    """
    import mlflow.sklearn  # importe ici : MLflow n'est pas une dependance du paquet

    return mlflow.sklearn.load_model(uri)


class Prediction(TypedDict):
    """Sortie typee de predict() : etiquette et confiance."""
    label: Literal["positive", "negative"]
    score: float


@lru_cache(maxsize=1)
def charger_modele():
    """Charge une seule fois par processus, pas a chaque appel."""
    uri = uri_registre()
    if uri:
        return charger_registre(uri)
    if not MODELE.exists():
        raise FileNotFoundError(
    f"modèle introuvable : {MODELE} absent. "
    "Lancez python src/train.py, ou definissez MODEL_PATH (ou SENTIMENT_MODELE)"
)
    return joblib.load(MODELE)


def predict(texte: str) -> Prediction:
    """Renvoie {'label': 'positive'|'negative', 'score': float}."""
    if not isinstance(texte, str) or not texte.strip():
        raise ValueError("texte vide")
    pipeline = charger_modele()
    etiquette = pipeline.predict([texte])[0]
    score = float(pipeline.predict_proba([texte]).max())
    return {"label": etiquette, "score": round(score, 4)}


def main() -> int:
    if len(sys.argv) >= 2 and sys.argv[1] == "--registre":
        os.environ.setdefault("SENTIMENT_REGISTRE", URI_REGISTRE)
        del sys.argv[1]
    if len(sys.argv) < 2:
        print(__doc__)
        return 2
    resultat = predict(" ".join(sys.argv[1:]))
    print(f"{resultat['label']} (confiance {resultat['score']:.0%})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
