"""Évaluation simple du retrieval et du pipeline RAG."""
from __future__ import annotations

import argparse

from rag.config import settings
from rag.generate import answer_question
from rag.retrieve import search

QUESTIONS_IN = [
    ("TP7", "Quel modèle de langage local est utilisé pour le TP7 ?"),
    ("TP7", "Quelle est la dimension du modèle d'embedding ?"),
    ("TP7", "Pourquoi les citations sont-elles vérifiées par le code ?"),
    ("TP7", "Quelle commande indexe le corpus Markdown ?"),
    ("TP7", "Comment démarrer Ollama sous Windows ?"),
    ("TP7", "Quel est le port de l'interface Streamlit RAG ?"),
    ("TP7", "Que fait le seuil de similarité dans le pipeline ?"),
    ("TP7", "Quelles variables configurent le client OpenAI local ?"),
    ("TP7", "Comment supprimer les passages d'un document retiré ?"),
    ("TP7", "Quel est le modèle de repli pour une machine avec peu de mémoire ?"),
    ("TP7", "Quel comportement est attendu si les passages sont insuffisants ?"),
]
QUESTIONS_OUT = [
    ("", "Quelle est la recette traditionnelle du couscous ?"),
    ("", "Qui a gagné le dernier match de football ?"),
    ("", "Quelle est la météo aujourd'hui à Paris ?"),
    ("", "Comment réparer un moteur de voiture ?"),
    ("", "Quel est le dernier prix du Bitcoin ?"),
    ("", "Raconte une histoire sans rapport avec le cours."),
]


def evaluate_retrieval() -> tuple[float | None, float | None]:
    inside_scores = [
        passages[0].score for tp, question in QUESTIONS_IN
        if (passages := search(question, tp=tp))
    ]
    outside_scores = [
        passages[0].score for _tp, question in QUESTIONS_OUT
        if (passages := search(question))
    ]
    minimum = min(inside_scores) if inside_scores else None
    maximum = max(outside_scores) if outside_scores else None
    print(f"Questions dans le corpus : {len(inside_scores)}/{len(QUESTIONS_IN)}")
    print(f"Questions hors sujet évaluées : {len(outside_scores)}/{len(QUESTIONS_OUT)}")
    print(f"score_top_min_in={minimum!r} ; score_top_max_out={maximum!r}")
    if minimum is not None:
        print(f"RAG_SEUIL actuel={settings.rag_threshold:.2f}")
        if settings.rag_threshold >= minimum:
            print("ATTENTION : RAG_SEUIL doit être inférieur à score_top_min_in.")
    return minimum, maximum


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--recherche", action="store_true", help="Évalue uniquement la recherche vectorielle.")
    args = parser.parse_args()
    evaluate_retrieval()
    if not args.recherche:
        completed = 0
        for tp, question in QUESTIONS_IN:
            result = answer_question(question, tp=tp)
            completed += int(not result.abstention)
        print(f"Réponses avec citations vérifiées : {completed}/{len(QUESTIONS_IN)}")


if __name__ == "__main__":
    main()
