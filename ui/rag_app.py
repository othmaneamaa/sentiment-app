"""Interface locale pour interroger et administrer le corpus du RAG."""
import os
from pathlib import Path
from urllib.parse import urlparse

import requests
import streamlit as st
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / ".env")
API_URL = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")
CLIENT_KEY = os.getenv("API_KEY", "")
ADMIN_KEY = os.getenv("RAG_ADMIN_API_KEY", "")
CORPUS = ROOT / "data" / "corpus"
TIMEOUT = 180


def _headers(key: str) -> dict[str, str]:
    if not key:
        raise ValueError("Configurez API_KEY et RAG_ADMIN_API_KEY dans .env.")
    return {"X-API-Key": key}


def _request(method: str, path: str, *, key: str, **kwargs):
    try:
        response = requests.request(
            method, f"{API_URL}{path}", headers=_headers(key), timeout=TIMEOUT, **kwargs
        )
        response.raise_for_status()
        return response.json()
    except (requests.RequestException, ValueError) as exc:
        st.error(f"API RAG indisponible : {exc}")
        return None


def _localhost_only() -> bool:
    return urlparse(API_URL).hostname in {"localhost", "127.0.0.1", "::1"}


st.set_page_config(page_title="Assistant de cours RAG", page_icon="📚")
st.title("Assistant de cours — RAG local")
st.caption("Les réponses sont locales et les citations sont vérifiées par l'API.")

ask_tab, corpus_tab = st.tabs(["Interroger", "Corpus"])
with ask_tab:
    question = st.text_area("Votre question", max_chars=2000)
    tp = st.text_input("Limiter à un TP (ex. TP7), vide = tous")
    if st.button("Interroger le cours", type="primary"):
        if len(question.strip()) < 2:
            st.warning("Saisissez une question d'au moins deux caractères.")
        else:
            body = {"question": question.strip()}
            if tp.strip():
                body["tp"] = tp.strip()
            result = _request("POST", "/v1/rag/ask", key=CLIENT_KEY, json=body)
            if result:
                if result["abstention"]:
                    st.warning(result["answer"])
                else:
                    st.success(result["answer"])
                st.caption(
                    f"Abstention : {result['abstention']} · "
                    f"Modèle appelé : {result['llm_appele']} · "
                    f"Citations rejetées : {len(result['citations_rejetees'])} · "
                    f"Latence : {result['latence_ms']} ms"
                )
                for citation in result["citations"]:
                    st.markdown(
                        f"- **{citation['citation_id']}** — "
                        f"{citation['source']} / {citation['section']}"
                    )
                with st.expander("Passages retrouvés"):
                    for passage in result["passages"]:
                        st.markdown(
                            f"**{passage['citation_id']} · score {passage['score']:.3f}**"
                        )
                        st.write(passage["text"])
                with st.expander("Réponse JSON"):
                    st.json(result)

with corpus_tab:
    if not _localhost_only():
        st.error("La gestion du corpus est autorisée uniquement avec une API locale.")
    else:
        stats = _request("GET", "/v1/rag/stats", key=CLIENT_KEY)
        if stats:
            st.metric("Passages indexés", stats["chunks"])
            st.write("Documents :", stats["documents"])
            st.caption(f"Seuil {stats['seuil']:.2f} · top-k {stats['top_k']}")

        upload = st.file_uploader("Ajouter un document de cours Markdown", type=["md"])
        if upload and st.button("Ajouter et réindexer"):
            CORPUS.mkdir(parents=True, exist_ok=True)
            destination = CORPUS / Path(upload.name).name
            if destination.exists():
                st.error("Ce document existe déjà. Retirez-le avant de le remplacer.")
            else:
                destination.write_bytes(upload.getvalue())
                result = _request("POST", "/v1/rag/ingest", key=ADMIN_KEY)
                if result:
                    st.success(f"Corpus réindexé : {result['chunks']} passages.")

        stats = _request("GET", "/v1/rag/stats", key=CLIENT_KEY)
        if stats and stats["documents"]:
            selected = st.selectbox("Document à retirer", stats["documents"])
            if st.button("Retirer et réindexer", type="secondary"):
                target = (ROOT / selected).resolve()
                if CORPUS.resolve() not in target.parents or target.suffix.lower() != ".md":
                    st.error("Le chemin du document n'est pas autorisé.")
                elif not target.is_file():
                    st.error("Le document n'existe plus sur disque.")
                else:
                    target.unlink()
                    result = _request("POST", "/v1/rag/ingest", key=ADMIN_KEY)
                    if result:
                        st.success(f"Document retiré, {result['chunks']} passages indexés.")
