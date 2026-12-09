# Journal des versions

Le numéro de version suit les TP : 0.N.0 à la fin du TP N. Chaque version publiée porte une étiquette Git `v0.N.0`.

## Non publié

- TP5 MLflow et DVC (voir `RAPPORT.md`) : données versionnées avec DVC, pipeline `prepare -> train` dans `dvc.yaml`, réglages dans `params.yaml`, chaque entraînement journalisé dans MLflow (paramètres, F1, validation croisée, commit Git, empreinte des données, modèle), promotion du meilleur run sous `models:/sentiment@champion` (`src/promote.py`), `python src/predict.py --registre` et `SENTIMENT_REGISTRE` pour que l'API serve le registre, `MLproject`, 29 tests, job CI `mlops`.
- Données : `prepare.py` retire les 98 doublons du jeu de démonstration avant le découpage. L'ancien F1 de 0.879 comptait des avis présents à la fois dans le train et le test ; le modèle retenu (trigrammes, `C` = 3) atteint 0.897 sans cette fuite.
- Tests des routes `/v1` et de l'authentification par clé : la couverture de `api/` remonte de 76 % à plus de 95 %, la CI repasse au vert.
- `POST /v1/predict/lot` : jusqu'à 100 avis en un appel, un verdict par avis et le résumé du lot.
- `GET /v1/modele` : le nom du modèle, le seuil d'abstention et les mesures de `models/metrics.json`.
- `Dockerfile` : l'image de l'API, qui entraîne le modèle pendant sa construction ; la CI construit l'image, la lance et l'interroge.
- Client web (`web/`) refait : thème sombre animé, jauge de confiance, historique des derniers avis, onglet « lot » qui appelle `POST /v1/predict/lot` (saisie ou import CSV, bilan et export CSV), onglet « modèle » qui lit `GET /v1/modele`, état de l'API en direct. Les erreurs de l'API sont traduites d'après le statut HTTP (401, 403, 422, 503).

## 0.6.0 (TP6) : le paquet

- *À compléter par le binôme : ce qui a changé pour celui qui installe, pour celui qui développe, pour la CI.*

## 0.5.0 (TP5) : l'interface

- Page Streamlit : un avis, ou un fichier d'avis ; le client HTTP traduit chaque réponse de l'API.

## 0.4.0 (TP4) : tests et qualité

- Contrat d'entrée testé, abstention `INDETERMINE`, jeu d'or, tests d'intégration, contrat typé, ruff, mypy, pre-commit.

## 0.3.0 (TP3) : l'API

- FastAPI : `/health`, `/predict`, contrat Pydantic ; la CI entraîne le modèle avant les tests.

## 0.2.0 (TP2) : le modèle

- TF-IDF et régression logistique ; les métriques sont versionnées, le modèle ne l'est pas.

## 0.1.0 (TP1) : le cadrage

- Environnement Python 3.11, structure du dépôt, trois fiches de cadrage, dépôt GitHub à deux auteurs.
