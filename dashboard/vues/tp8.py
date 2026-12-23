"""Résultats du pipeline Kubeflow du TP8."""

from pathlib import Path

import pandas as pd
import streamlit as st
from tp8_results import analyser_journal

RACINE = Path(__file__).resolve().parents[2]
JOURNAL = RACINE / "tp8" / "journal.txt"
PIPELINE = RACINE / "tp8" / "pipeline.yaml"

st.title("Résultats du pipeline Kubeflow (TP8)")
st.caption(
    "Cette page lit le journal du dernier lancement local. "
    "Elle n'exécute pas le pipeline et ne nécessite pas de cluster Kubeflow."
)

if st.button("Actualiser les résultats", icon=":material/refresh:"):
    st.rerun()

if not JOURNAL.is_file():
    st.info("Aucun journal TP8 trouvé. Lancez le pipeline depuis le dossier tp8.")
    st.code('docker run --rm -v "${PWD}:/app" tp8-kfp python lancer.py', language="powershell")
    st.stop()

try:
    journal = JOURNAL.read_text(encoding="utf-8")
except OSError as exc:
    st.error(f"Impossible de lire le journal TP8 : {exc}")
    st.stop()

resultat = analyser_journal(journal)

if resultat.issue == "promotion":
    st.success("Modèle promu : le meilleur score atteint le seuil.", icon=":material/check_circle:")
elif resultat.issue == "refus":
    st.warning("Modèle refusé : le meilleur score est sous le seuil.", icon=":material/block:")
elif resultat.issue == "cache":
    st.info(
        "Ce lancement a réutilisé le cache et n'a pas réécrit les scores. "
        "Relancez sans --cache pour afficher les métriques."
    )
elif resultat.issue == "inconnu":
    st.warning("Le journal ne contient pas de résultat complet; consultez les détails ci-dessous.")
else:
    st.info("Le pipeline s'est terminé sans promotion ni refus explicite.")

mesures = st.columns(4)
mesures[0].metric("Avis d'entraînement", resultat.entrainement if resultat.entrainement is not None else "—")
mesures[1].metric("Avis de test", resultat.test if resultat.test is not None else "—")
mesures[2].metric("Meilleur F1 macro", f"{resultat.meilleur_f1:.4f}" if resultat.meilleur_f1 is not None else "—")
mesures[3].metric("Durée", f"{resultat.duree_s:.1f} s" if resultat.duree_s is not None else "—")

if resultat.scores:
    st.subheader("Scores par n-gramme")
    st.dataframe(
        [{"ngram_max": ngram, "F1 macro": score} for ngram, score in resultat.scores],
        hide_index=True,
        use_container_width=True,
    )
    st.bar_chart(
        pd.DataFrame({
            "ngram_max": [ngram for ngram, _score in resultat.scores],
            "F1 macro": [score for _ngram, score in resultat.scores],
        }),
        x="ngram_max",
        y="F1 macro",
        y_label="F1 macro",
    )

if resultat.seuil is not None:
    st.caption(
        f"Seuil testé : {resultat.seuil:.2f} · "
        f"Cache : {'actif' if resultat.cache_actif else 'inactif'}"
    )

if PIPELINE.is_file():
    texte_pipeline = PIPELINE.read_text(encoding="utf-8")
    nb_images = sum("image:" in ligne for ligne in texte_pipeline.splitlines())
    nb_conditions = sum("condition:" in ligne for ligne in texte_pipeline.splitlines())
    st.caption(f"Pipeline compilé : {nb_images} composants image · {nb_conditions} conditions")
    with st.expander("Afficher le YAML compilé"):
        st.code(texte_pipeline, language="yaml", wrap_lines=True)

with st.expander("Afficher le journal complet"):
    st.code(journal, language="text", wrap_lines=True)
