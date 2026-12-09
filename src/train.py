#!/usr/bin/env python
"""Entraîne et sauvegarde le modèle de sentiment, et journalise le run dans MLflow.

Usage :
  python src/train.py                 # jeu de démonstration (data/prepared, sinon data/demo_reviews.csv)
  python src/train.py --ngram-max 1   # même chose, en remplaçant train.ngram_max de params.yaml
  python src/train.py --allocine      # vrai jeu public : 20 000 avis Allociné

Produit : models/sentiment.joblib et models/metrics.json
Réglages : params.yaml (sections prepare et train), lus aussi par dvc.yaml.
Si MLflow est installé, chaque exécution crée un run dans l'expérience sentiment-app.
"""
import argparse
import json
import subprocess
from datetime import date
from pathlib import Path

import joblib
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import classification_report
from sklearn.model_selection import StratifiedKFold, cross_val_score
from sklearn.pipeline import Pipeline

from prepare import lire_params, preparer

RACINE = Path(__file__).resolve().parents[1]
DEMO = RACINE / "data" / "demo_reviews.csv"
PREPARE = RACINE / "data" / "prepared"
URL_ALLOCINE = (
    "https://huggingface.co/datasets/tblard/allocine/resolve/main/"
    "allocine/validation-00000-of-00001.parquet"
)
MODELE = RACINE / "models" / "sentiment.joblib"
METRIQUES = RACINE / "models" / "metrics.json"
SEUIL_F1 = 0.85
GRAINE = 42
EXPERIENCE = "sentiment-app"


def charger(allocine: bool) -> tuple[pd.DataFrame, str]:
    if allocine:
        df = pd.read_parquet(URL_ALLOCINE)
        df["label"] = df["label"].map({0: "negative", 1: "positive"})
        return df[["review", "label"]].dropna(), "allocine"
    if not DEMO.exists():
        raise SystemExit("data/demo_reviews.csv absent : lancez python src/make_demo.py (ou dvc pull)")
    return pd.read_csv(DEMO), "demo"


def charger_jeux(allocine: bool = False,
                 donnees: Path = PREPARE) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    """Jeux d'entraînement et de test.

    Dans le pipeline DVC, l'étape prepare les a déjà écrits dans data/prepared.
    Sans elle (CI, Docker, evaluate.py), on applique la même préparation en mémoire :
    mêmes réglages, donc exactement le même découpage.
    """
    if not allocine and (donnees / "train.csv").exists() and (donnees / "test.csv").exists():
        return pd.read_csv(donnees / "train.csv"), pd.read_csv(donnees / "test.csv"), "demo"
    df, source = charger(allocine)
    params = lire_params("prepare")
    train, test = preparer(df, float(params["test_size"]), int(params["seed"]))
    return train, test, source


def construire_pipeline(ngram_max: int = 2, min_df: int = 2, seed: int = GRAINE,
                        C: float = 1.0) -> Pipeline:
    """Vectoriseur et modèle dans un seul objet : la même transformation
    s'applique forcément à l'entraînement et en production."""
    if int(ngram_max) < 1:
        raise ValueError(f"ngram_max doit valoir au moins 1 (reçu {ngram_max})")
    if int(min_df) < 1:
        raise ValueError(f"min_df doit valoir au moins 1 (reçu {min_df})")
    if float(C) <= 0:
        raise ValueError(f"C doit être strictement positif (reçu {C})")
    return Pipeline([
        ("tfidf", TfidfVectorizer(ngram_range=(1, int(ngram_max)), min_df=int(min_df),
                                  sublinear_tf=True)),
        ("clf", LogisticRegression(C=float(C), max_iter=1000, class_weight="balanced",
                                   random_state=int(seed))),
    ])


def entrainer(train: pd.DataFrame, test: pd.DataFrame, ngram_max: int, min_df: int,
              seed: int, C: float = 1.0) -> tuple[Pipeline, dict]:
    """Entraîne sur train, mesure sur test. Renvoie le pipeline et ses mesures.

    f1_cv : validation croisée sur le seul jeu d'entraînement. C'est elle qui sert à
    choisir les réglages ; le jeu de test ne sert qu'à la mesure finale.
    """
    pipeline = construire_pipeline(ngram_max, min_df, seed, C)
    plis = StratifiedKFold(n_splits=5, shuffle=True, random_state=int(seed))
    f1_cv = cross_val_score(pipeline, train["review"], train["label"], cv=plis,
                            scoring="f1_macro").mean()
    pipeline.fit(train["review"], train["label"])
    rapport = classification_report(test["label"], pipeline.predict(test["review"]),
                                    output_dict=True, zero_division=0)
    mesures = {
        "n_train": len(train),
        "n_test": len(test),
        "f1_macro": round(rapport["macro avg"]["f1-score"], 4),
        "f1_cv": round(float(f1_cv), 4),
        "accuracy": round(rapport["accuracy"], 4),
        "recall_negative": round(rapport["negative"]["recall"], 4),
        "vocabulaire": len(pipeline.named_steps["tfidf"].vocabulary_),
    }
    return pipeline, mesures


def ecrire_metriques(metriques: dict) -> None:
    METRIQUES.parent.mkdir(parents=True, exist_ok=True)
    texte = json.dumps(metriques, indent=2, ensure_ascii=False) + "\n"
    METRIQUES.write_text(texte, encoding="utf-8")


def version_donnees() -> str:
    """Empreinte du CSV notée par DVC (data/demo_reviews.csv.dvc) : relie le run aux données."""
    fichier_dvc = DEMO.with_name(DEMO.name + ".dvc")
    if not fichier_dvc.exists():
        return "non suivie par DVC"
    import yaml

    return str(yaml.safe_load(fichier_dvc.read_text(encoding="utf-8"))["outs"][0]["md5"])


def commit_git() -> str:
    try:
        sortie = subprocess.run(["git", "rev-parse", "HEAD"], cwd=RACINE, capture_output=True,
                                text=True, check=True)
    except (OSError, subprocess.CalledProcessError):
        return "inconnu"
    return sortie.stdout.strip()


def journaliser(pipeline: Pipeline, params: dict, metriques: dict) -> str | None:
    """Ouvre un run MLflow : paramètres, métriques, metrics.json et modèle.

    Sans MLflow installé (CI de base, image Docker), écrit seulement metrics.json.
    Renvoie l'identifiant du run, ou None.
    """
    try:
        import mlflow
        import mlflow.sklearn
    except ImportError:
        ecrire_metriques(metriques)  # pas de clé run_mlflow : aucun run
        print("MLflow non installé : run non journalisé (pip install -r requirements-mlops.txt)")
        return None

    mlflow.set_experiment(EXPERIENCE)
    with mlflow.start_run(run_name=f"tfidf-logreg-ngram{params['ngram_max']}") as run:
        mlflow.log_params(params)
        mlflow.log_metrics({k: metriques[k] for k in ("f1_macro", "f1_cv", "accuracy", "recall_negative")})
        # La lignée : de quel commit et de quelles données vient ce modèle (support, section 5.4)
        mlflow.set_tags({"git_commit": commit_git(), "donnees_md5": version_donnees(),
                         "source": metriques["source"]})
        ecrire_metriques({**metriques, "run_mlflow": run.info.run_id})
        mlflow.log_artifact(str(METRIQUES))
        try:
            mlflow.sklearn.log_model(pipeline, name="model")             # MLflow 3
        except TypeError:
            mlflow.sklearn.log_model(pipeline, artifact_path="model")    # MLflow 2
        return str(run.info.run_id)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--allocine", action="store_true", help="utiliser le jeu public Allociné")
    parser.add_argument("--ngram-max", type=int, help="remplace train.ngram_max de params.yaml")
    parser.add_argument("--donnees", type=Path, default=PREPARE, help="dossier écrit par prepare.py")
    args = parser.parse_args(argv)

    reglages = lire_params("train")
    if args.ngram_max is not None:
        reglages["ngram_max"] = args.ngram_max
    ngram_max = int(reglages["ngram_max"])
    min_df = int(reglages["min_df"])
    seed = int(reglages["seed"])
    C = float(reglages.get("C", 1.0))
    construire_pipeline(ngram_max, min_df, seed, C)  # refuse un réglage invalide avant tout calcul

    train, test, source = charger_jeux(args.allocine, args.donnees)
    print(f"Source : {source}, {len(train)} avis d'entraînement, {len(test)} de test")

    pipeline, mesures = entrainer(train, test, ngram_max, min_df, seed, C)
    print(f"Vocabulaire : {mesures['vocabulaire']} termes (ngram_max={ngram_max}, min_df={min_df}, C={C})")

    MODELE.parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipeline, MODELE)
    metriques = {"source": source, "date": date.today().isoformat(), **mesures,
                 "ngram_max": ngram_max, "min_df": min_df, "C": C, "seuil_f1": SEUIL_F1}
    params_run = {"ngram_max": ngram_max, "min_df": min_df, "C": C, "seed": seed, "source": source,
                  "n_train": len(train), "n_test": len(test)}
    run_id = journaliser(pipeline, params_run, metriques)
    print(f"F1 macro (test) : {mesures['f1_macro']:.4f} (validation croisée : {mesures['f1_cv']:.4f})"
          f" | run MLflow : {run_id or '-'}")
    print(f"Modèle : {MODELE.relative_to(RACINE).as_posix()}")
    print(f"Métriques : {METRIQUES.relative_to(RACINE).as_posix()} (versionné dans Git)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
