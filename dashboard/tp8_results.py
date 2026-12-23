"""Extraction des résultats du dernier lancement local du pipeline TP8."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class ResultatsTP8:
    entrainement: int | None
    test: int | None
    scores: tuple[tuple[int, float], ...]
    meilleur_f1: float | None
    issue: Literal["promotion", "refus", "cache", "termine", "inconnu"]
    duree_s: float | None
    seuil: float | None
    cache_actif: bool | None


def analyser_journal(texte: str) -> ResultatsTP8:
    effectifs = re.search(r"train\s*:\s*(\d+)\s+avis,\s*test\s*:\s*(\d+)\s+avis", texte)
    scores = tuple(sorted(
        (int(ngram), float(score.replace(",", ".")))
        for ngram, score in re.findall(
            r"ngram_max\s*=\s*(\d+)\s*:\s*F1 macro\s*=\s*([\d.,]+)", texte
        )
    ))
    meilleur = re.search(r"Meilleur F1\s*:\s*([\d.,]+)", texte)
    duree = re.search(
        r"Durée\s*:\s*([\d.,]+)\s*s\s*\(seuil\s*([\d.,]+),\s*cache\s+(actif|inactif)\)",
        texte,
    )

    if "Refus :" in texte:
        issue: Literal["promotion", "refus", "cache", "termine", "inconnu"] = "refus"
    elif "Modèle promu (" in texte:
        issue = "promotion"
    elif not scores and duree and duree.group(3) == "actif":
        issue = "cache"
    elif "Pipeline " in texte and "finished with status" in texte:
        issue = "termine"
    else:
        issue = "inconnu"

    return ResultatsTP8(
        entrainement=int(effectifs.group(1)) if effectifs else None,
        test=int(effectifs.group(2)) if effectifs else None,
        scores=scores,
        meilleur_f1=float(meilleur.group(1).replace(",", ".")) if meilleur else None,
        issue=issue,
        duree_s=float(duree.group(1).replace(",", ".")) if duree else None,
        seuil=float(duree.group(2).replace(",", ".")) if duree else None,
        cache_actif=(duree.group(3) == "actif") if duree else None,
    )
