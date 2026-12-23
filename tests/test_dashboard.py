"""Adaptation du contrat HTTP existant pour le tableau de bord fourni."""
from types import SimpleNamespace

from dashboard import commun


def test_predire_adapte_label_et_score_de_l_api(monkeypatch):
    class Response:
        status_code = 200

        @staticmethod
        def json():
            return {"label": "INDETERMINE", "score": 0.58}

    monkeypatch.setattr(commun.requests, "post", lambda *_args, **_kwargs: Response())

    result = commun.predire("http://api", "avis")

    assert result["label"] == "indetermine"
    assert result["confidence"] == 0.58


def test_normaliser_reponse_rag_conserve_passages_et_citations():
    raw = {
        "answer": "Réponse fondée",
        "abstention": False,
        "llm_appele": True,
        "citations": [{"citation_id": "TP7_cours#p1", "source": "data/corpus/TP7_cours.md",
                       "section": "Objectif"}],
        "citations_rejetees": [],
        "passages": [{"citation_id": "TP7_cours#p1", "source": "data/corpus/TP7_cours.md",
                      "section": "Objectif", "tp": "TP7", "text": "contenu", "score": 0.8}],
        "latence_ms": 1200,
    }

    result = commun.normaliser_reponse_rag(raw)

    assert result["answer"]["reponse"] == "Réponse fondée"
    assert result["answer"]["hors_corpus"] is False
    assert result["answer"]["citations"][0]["extrait"] == "contenu"
    assert result["sources"][0]["tp"] == "TP7"
    assert result["citations_rejetees"] == 0
    assert result["latence_s"] == 1.2


def test_question_rag_envoie_la_cle_api(monkeypatch):
    captured = {}
    monkeypatch.setattr(commun, "API_KEY", "cle-test")

    def fake_post(_url, **kwargs):
        captured.update(kwargs)
        return SimpleNamespace(status_code=200, json=lambda: {"answer": "ok"})

    monkeypatch.setattr(commun.requests, "post", fake_post)
    commun.poser_question("http://api", {"question": "question"})

    assert captured["headers"]["X-API-Key"] == "cle-test"
