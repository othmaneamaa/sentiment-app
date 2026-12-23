from dashboard.tp8_results import analyser_journal


def test_analyser_journal_extrait_scores_et_refus():
    journal = """
    train : 217 avis, test : 73 avis
    ngram_max = 1 : F1 macro = 0.8445
    ngram_max = 4 : F1 macro = 0.7564
    Meilleur F1 : 0.8445
    Refus : F1 = 0.8445, sous le seuil 0.85
    Durée : 18.8 s (seuil 0.85, cache inactif)
    """

    resultat = analyser_journal(journal)

    assert resultat.entrainement == 217
    assert resultat.test == 73
    assert resultat.scores == ((1, 0.8445), (4, 0.7564))
    assert resultat.meilleur_f1 == 0.8445
    assert resultat.issue == "refus"
    assert resultat.duree_s == 18.8
    assert resultat.seuil == 0.85
    assert resultat.cache_actif is False


def test_analyser_journal_reconnait_cache_sans_scores():
    resultat = analyser_journal(
        "Pipeline 'sentiment-app' finished with status SUCCESS\n"
        "Durée : 0.1 s (seuil 0.8, cache actif)"
    )

    assert resultat.scores == ()
    assert resultat.issue == "cache"
    assert resultat.duree_s == 0.1
    assert resultat.cache_actif is True
