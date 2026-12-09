"""TP5 : l'étape prepare du pipeline DVC (src/prepare.py)."""
import pandas as pd
import pytest

pytest.importorskip("sklearn")
from prepare import nettoyer, preparer  # noqa: E402


def jeu(n: int = 40) -> pd.DataFrame:
    avis = [f"Avis numero {i} plutot {'bien' if i % 2 else 'mal'}" for i in range(n)]
    labels = ["positive" if i % 2 else "negative" for i in range(n)]
    return pd.DataFrame({"review": avis, "label": labels})


def test_nettoyer_espaces_et_valeurs_manquantes():
    assert nettoyer("  Très   bien\n livré  ") == "Très bien livré"
    assert nettoyer(None) == ""
    assert nettoyer(float("nan")) == ""


def test_preparer_retire_vides_et_doublons():
    df = jeu()
    sales = pd.DataFrame({"review": ["   ", None, df.review[0], f"  {df.review[1]}  "],
                          "label": ["positive", "negative", df.label[0], df.label[1]]})
    train, test = preparer(pd.concat([df, sales], ignore_index=True), 0.25, 42)
    tous = pd.concat([train, test])
    assert len(tous) == len(df)
    assert tous["review"].is_unique
    assert (tous["review"].str.strip() != "").all()


def test_decoupage_stratifie_sans_recouvrement():
    train, test = preparer(jeu(40), 0.25, 42)
    assert (len(train), len(test)) == (30, 10)
    assert set(train["review"]).isdisjoint(test["review"])
    assert test["label"].value_counts().to_dict() == {"negative": 5, "positive": 5}


def test_decoupage_reproductible():
    a, _ = preparer(jeu(), 0.25, 42)
    b, _ = preparer(jeu(), 0.25, 42)
    c, _ = preparer(jeu(), 0.25, 7)
    assert a.equals(b)
    assert not a.equals(c)


def test_main_ecrit_les_deux_fichiers(tmp_path, capsys):
    pytest.importorskip("yaml")
    from prepare import main

    entree = tmp_path / "avis.csv"
    jeu(50).to_csv(entree, index=False)
    assert main([str(entree), "--sortie", str(tmp_path / "prepared")]) == 0
    assert {p.name for p in (tmp_path / "prepared").iterdir()} == {"train.csv", "test.csv"}
    assert "train : 40 avis, test : 10 avis" in capsys.readouterr().out
