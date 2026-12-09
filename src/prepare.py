#!/usr/bin/env python
"""Prépare les avis pour l'entraînement : nettoyage, doublons, découpage (TP5, étape prepare).

Usage : python src/prepare.py data/demo_reviews.csv
Produit : data/prepared/train.csv et data/prepared/test.csv

Le découpage se fait APRÈS le retrait des doublons : sinon un même avis peut se retrouver
à la fois dans le jeu d'entraînement et dans le jeu de test, et le score de test est faussé.
"""
import argparse
import re
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

RACINE = Path(__file__).resolve().parents[1]
SORTIE = RACINE / "data" / "prepared"
PARAMS = RACINE / "params.yaml"


def lire_params(section: str) -> dict:
    """Lit une section de params.yaml (le fichier que DVC surveille)."""
    import yaml  # importé ici : seul le pipeline en a besoin

    return dict(yaml.safe_load(PARAMS.read_text(encoding="utf-8"))[section])


def nettoyer(texte: object) -> str:
    """Espaces superflus retirés ; une valeur manquante devient une chaîne vide."""
    if not isinstance(texte, str):
        return ""
    return re.sub(r"\s+", " ", texte).strip()


def preparer(df: pd.DataFrame, test_size: float, seed: int) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Nettoie, retire les avis vides et les doublons, puis découpe en gardant les proportions."""
    propre = df.assign(review=df["review"].map(nettoyer))[["review", "label"]]
    propre = propre[propre["review"] != ""].dropna(subset=["label"])
    propre = propre.drop_duplicates(subset="review", keep="first").reset_index(drop=True)
    train, test = train_test_split(
        propre, test_size=test_size, random_state=seed, stratify=propre["label"]
    )
    return train.reset_index(drop=True), test.reset_index(drop=True)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("entree", type=Path, help="CSV avec les colonnes review et label")
    parser.add_argument("--sortie", type=Path, default=SORTIE)
    args = parser.parse_args(argv)

    params = lire_params("prepare")
    df = pd.read_csv(args.entree)
    train, test = preparer(df, float(params["test_size"]), int(params["seed"]))
    args.sortie.mkdir(parents=True, exist_ok=True)
    train.to_csv(args.sortie / "train.csv", index=False)
    test.to_csv(args.sortie / "test.csv", index=False)
    retires = len(df) - len(train) - len(test)
    print(f"{len(df)} avis lus, {retires} retirés (vides ou doublons)")
    try:
        destination = args.sortie.resolve().relative_to(RACINE)
    except ValueError:
        destination = args.sortie
    print(f"train : {len(train)} avis, test : {len(test)} avis -> {destination.as_posix()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
