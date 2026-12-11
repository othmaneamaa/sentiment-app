#!/usr/bin/env python
"""Test de réception du TP6 : démarre la pile Compose, l'interroge comme un client, puis l'arrête.

Usage (depuis la racine du dépôt, Docker démarré, .env créé, models/sentiment.joblib présent) :
  python scripts/smoke_test.py             construit, démarre, vérifie, arrête
  python scripts/smoke_test.py --keep      laisse la pile démarrée à la fin
  python scripts/smoke_test.py --no-build  réutilise les images déjà construites

Seulement la bibliothèque standard : il tourne avec n'importe quel Python 3.10+.
Code de sortie 0 si les 9 vérifications réussissent, 1 sinon (utilisable en CI).
"""
import argparse
import json
import os
import subprocess
import urllib.error
import urllib.request
from pathlib import Path

RACINE = Path(__file__).resolve().parents[1]
resultats: list[bool] = []


def lire_env() -> dict[str, str]:
    """Les ports viennent de .env, comme pour Compose."""
    valeurs: dict[str, str] = {}
    chemin = RACINE / ".env"
    if chemin.exists():
        for ligne in chemin.read_text(encoding="utf-8-sig").splitlines():
            if "=" in ligne and not ligne.lstrip().startswith("#"):
                cle, _, valeur = ligne.partition("=")
                valeurs[cle.strip()] = valeur.strip()
    return valeurs


def verifier(nom: str, ok: bool, detail: str = "") -> None:
    resultats.append(ok)
    etat = "OK    " if ok else "ECHEC "
    print(f"  [{etat}] {nom}" + (f" ({detail})" if detail else ""), flush=True)


def compose(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["docker", "compose", *args], cwd=RACINE,
                          capture_output=True, text=True, encoding="utf-8", errors="replace")


def http(methode: str, url: str, corps: dict | None = None) -> tuple[int, str]:
    donnees = json.dumps(corps).encode("utf-8") if corps is not None else None
    requete = urllib.request.Request(url, data=donnees, method=methode,
                                     headers={"Content-Type": "application/json; charset=utf-8"})
    try:
        with urllib.request.urlopen(requete, timeout=10) as reponse:
            return reponse.status, reponse.read().decode("utf-8")
    except urllib.error.HTTPError as erreur:
        return erreur.code, erreur.read().decode("utf-8", "replace")
    except (urllib.error.URLError, OSError) as erreur:
        return 0, str(erreur)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--keep", action="store_true", help="laisser la pile démarrée")
    parser.add_argument("--no-build", action="store_true", help="réutiliser les images existantes")
    options = parser.parse_args()

    env = lire_env()
    api = f"http://localhost:{env.get('API_PORT') or os.environ.get('API_PORT') or 8000}"
    ui = f"http://localhost:{env.get('UI_PORT') or os.environ.get('UI_PORT') or 8501}"

    print("== Test de réception TP6 ==")
    if not (RACINE / "models" / "sentiment.joblib").exists():
        print("  models/sentiment.joblib absent : lancez d'abord python src/train.py (ou dvc pull)")
        return 1
    if not (RACINE / ".env").exists():
        print("  .env absent : copiez d'abord .env.example en .env")
        return 1

    commande = ["up", "-d", "--wait", "--wait-timeout", "180"] + ([] if options.no_build else ["--build"])
    print("1) Démarrage : docker compose " + " ".join(commande), flush=True)
    sortie = compose(*commande)
    erreur = (sortie.stderr.strip().splitlines() or [""])[-1] if sortie.returncode else ""
    verifier("docker compose up --wait (services healthy)", sortie.returncode == 0, erreur)
    try:
        print("2) API")
        code, texte = http("GET", f"{api}/health")
        verifier("GET /health répond 200", code == 200, f"code {code}")
        verifier("le modèle est chargé", code == 200 and '"status":"OK"' in texte.replace(" ", ""), texte[:80])
        code, texte = http("POST", f"{api}/predict", {"text": "Excellent produit je recommande vivement"})
        verifier("POST /predict avis positif", code == 200 and '"POSITIVE"' in texte, texte[:80])
        code, texte = http("POST", f"{api}/predict", {"text": "Produit cassé, à fuir, très déçu"})
        verifier("POST /predict avis négatif", code == 200 and '"NEGATIVE"' in texte, texte[:80])
        code, _ = http("POST", f"{api}/predict", {"text": ""})
        verifier("POST /predict texte vide refusé (422)", code == 422, f"code {code}")

        print("3) Interface")
        code, _ = http("GET", f"{ui}/_stcore/health")
        verifier("Streamlit répond (/_stcore/health)", code == 200, f"code {code}")

        print("4) Hygiène de l'image")
        uid = compose("exec", "-T", "api", "id", "-u").stdout.strip()
        verifier("l'API ne tourne pas en root", uid not in ("", "0"), f"uid {uid or '?'}")
        absent = compose("exec", "-T", "api", "sh", "-c", "test ! -e /app/.env").returncode == 0
        verifier("aucun .env dans l'image", absent)
    finally:
        if options.keep:
            print("5) Pile laissée démarrée (--keep) : docker compose down pour l'arrêter")
        else:
            print("5) Arrêt : docker compose down")
            compose("down")

    reussis = sum(resultats)
    print(f"\nRésultat : {reussis}/{len(resultats)} vérifications réussies")
    return 0 if reussis == len(resultats) == 9 else 1


if __name__ == "__main__":
    raise SystemExit(main())
