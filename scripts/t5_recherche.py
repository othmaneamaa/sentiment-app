"""TP7 T5 : rechercher des passages sans appeler le modèle génératif."""
import argparse

from rag.retrieve import search

parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument("question")
parser.add_argument("tp", nargs="?")
args = parser.parse_args()
for passage in search(args.question, tp=args.tp):
    print(f"[{passage.citation_id}] score={passage.score:.3f} — {passage.source} / {passage.section}")
    print(passage.text)
    print()
