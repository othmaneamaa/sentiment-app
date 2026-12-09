#!/usr/bin/env python
"""Promeut le meilleur run MLflow dans le registre de modèles (TP5, étape 6).

Usage : python src/promote.py
Sortie : « Promu : version N (...) » et code de retour 0,
         ou « Refusé : F1 ... < seuil ... » et code de retour 1.

1. cherche, dans l'expérience sentiment-app, le run terminé au meilleur f1_macro ;
2. compare ce score au seuil promote.min_f1 de params.yaml ;
3. s'il est atteint, enregistre le modèle sous le nom « sentiment » et pose l'alias « champion ».
Le code client charge models:/sentiment@champion : déplacer l'alias change le modèle servi
sans toucher au code.
"""
import argparse
import sys
from pathlib import Path

import mlflow
from mlflow import MlflowClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from prepare import lire_params  # noqa: E402
from train import EXPERIENCE  # noqa: E402

NOM_MODELE = "sentiment"
ALIAS = "champion"


def meilleur_run(experience: str = EXPERIENCE):
    """Le run terminé au meilleur f1_macro, ou None s'il n'y en a aucun."""
    exp = mlflow.get_experiment_by_name(experience)
    if exp is None:
        return None
    runs = mlflow.search_runs(
        experiment_ids=[exp.experiment_id],
        filter_string="attributes.status = 'FINISHED' and metrics.f1_macro > -1",
        order_by=["metrics.f1_macro DESC", "attributes.start_time DESC"],
        max_results=1,
        output_format="list",
    )
    return runs[0] if runs else None


def promouvoir(min_f1: float, experience: str = EXPERIENCE, nom: str = NOM_MODELE,
               alias: str = ALIAS) -> dict:
    """Renvoie {'promu': bool, 'f1': ..., 'run_id': ..., 'version': ... ou None}."""
    run = meilleur_run(experience)
    if run is None:
        raise LookupError(f"aucun run terminé dans l'expérience {experience} : lancez dvc repro")
    f1 = float(run.data.metrics["f1_macro"])
    resultat = {"promu": False, "f1": f1, "run_id": run.info.run_id, "version": None}
    if f1 < min_f1:
        return resultat
    version = mlflow.register_model(f"runs:/{run.info.run_id}/model", nom)
    client = MlflowClient()
    client.set_registered_model_alias(nom, alias, version.version)
    client.set_model_version_tag(nom, version.version, "f1_macro", str(f1))
    return {**resultat, "promu": True, "version": int(version.version)}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--min-f1", type=float, help="remplace promote.min_f1 de params.yaml")
    args = parser.parse_args(argv)
    seuil = args.min_f1 if args.min_f1 is not None else float(lire_params("promote")["min_f1"])

    try:
        r = promouvoir(seuil)
    except LookupError as erreur:
        print(f"Erreur : {erreur}")
        return 2
    if not r["promu"]:
        print(f"Refusé : F1 {r['f1']:.4f} < seuil {seuil} (run {r['run_id']})")
        return 1
    print(f"Promu : version {r['version']} (F1 {r['f1']:.4f}, run {r['run_id']}) "
          f"-> models:/{NOM_MODELE}@{ALIAS}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
