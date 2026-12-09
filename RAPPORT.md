# Rapport du TP 5 : MLflow et DVC appliqués à sentiment-app

Ce TP ajoute au projet le versionnement des données (DVC), un pipeline reproductible
(`dvc.yaml`), le suivi des essais (MLflow Tracking) et le registre de modèles avec l'alias
`champion`. Il part du dépôt tel qu'il était en fin de TP6 : l'API, le paquet et la CI
continuent de marcher sans MLflow ni DVC.

## 1. Ce qui a été ajouté

| Fichier | Rôle |
| --- | --- |
| `params.yaml` | Tous les réglages : `prepare` (graine, part de test), `train` (`ngram_max`, `min_df`, `C`, graine), `promote` (`min_f1`). |
| `src/prepare.py` | Étape `prepare` : nettoie les avis, retire les vides et les doublons, découpe en train et test de façon stratifiée. |
| `src/train.py` | Lit `params.yaml`, refuse `ngram_max < 1`, calcule le F1 sur le test et en validation croisée, ouvre un run MLflow (paramètres, métriques, `metrics.json`, modèle, commit Git, empreinte des données). |
| `src/promote.py` | Cherche le meilleur run terminé, le compare à `promote.min_f1`, l'enregistre sous `sentiment` et pose l'alias `champion`. Code de retour 1 en cas de refus. |
| `sentiment_app/predict.py`, `api/model.py` | `python src/predict.py --registre "..."` et la variable `SENTIMENT_REGISTRE=models:/sentiment@champion` : l'API sert la version du registre. |
| `dvc.yaml`, `dvc.lock` | Le pipeline `prepare -> train` et l'état de son dernier passage. |
| `data/demo_reviews.csv.dvc` | L'empreinte du jeu de données. Le CSV lui-même est dans le cache DVC et le remote, pas dans Git. |
| `MLproject`, `python_env.yaml` | Le point d'entrée `train` pour `mlflow run`. |
| `requirements-mlops.txt` | MLflow 3, DVC 3, PyYAML. |
| `tests/` | 29 nouveaux tests (voir la section 5). |
| `.github/workflows/ci.yml` | Nouveau job `mlops` : régénère les données et vérifie leur empreinte DVC, lance `dvc repro`, promeut, prédit avec le registre, lance les tests du TP. |

## 2. Une découverte : un tiers des avis étaient en double

L'ancien `train.py` découpait directement `data/demo_reviews.csv`. Or le générateur tire ses
phrases dans de petites listes : **98 des 290 avis (34 %) sont des doublons exacts**. Un même
avis pouvait donc se trouver à la fois dans le jeu d'entraînement et dans le jeu de test, et le
F1 de **0.879** de `models/metrics.json` était en partie un score de mémoire.

Après le retrait des doublons par `prepare.py`, il reste 192 avis (153 pour l'entraînement,
39 pour le test). Avec les mêmes réglages qu'avant (bigrammes, `C` = 1), le F1 tombe à
**0.795**, sous le seuil de 0.85 exigé par `tests/test_model.py`. Les réglages ont donc été
revus (section 3). `src/evaluate.py` et `src/courbe_seuil.py` utilisent maintenant le même
découpage que l'entraînement, sinon ils mesureraient le modèle sur des avis qu'il a vus.

## 3. Les trois essais

Commandes : `dvc repro` (référence, `ngram_max` = 3), puis
`dvc exp run --set-param train.ngram_max=1` et `dvc exp run --set-param train.ngram_max=2`.
La graine est fixée : les F1 sont les mêmes sur tous les postes. Les identifiants de run
changent d'un poste à l'autre.

| n-gramme | F1 macro (test) | F1 validation croisée (train) | Identifiant du run MLflow |
| --- | --- | --- | --- |
| 1 | 0.7686 | 0.7554 | `9ef22a50e9e14dfc9378de2a44f93cc8` |
| 2 | 0.8461 | 0.7869 | `1b9dd40e58f04eabbefa2cc4f4864b99` |
| 3 (référence) | **0.8974** | **0.8056** | `2b855337adcf42658d6928f58e73bbc2` |

Les identifiants s'affichent avec :

```
python -c "import mlflow; print(mlflow.search_runs(experiment_names=['sentiment-app'])[['run_id', 'params.ngram_max', 'metrics.f1_macro']])"
```

Autres essais menés pour choisir `C` (validation croisée sur le seul jeu d'entraînement,
puis contrôle sur le jeu d'or de `data/jeu_or.csv`) :

| Réglage | F1 test | F1 validation croisée | Erreurs franches sur le jeu d'or |
| --- | --- | --- | --- |
| n = 3, `C` = 1 | 0.872 | 0.789 | 1 (déjà connue) |
| **n = 3, `C` = 3 (retenu)** | **0.897** | **0.806** | **1 (déjà connue)** |
| n = 3, `C` = 10 | 0.949 | 0.820 | 3 |

`C` = 10 a le meilleur score de test, mais il se trompe franchement sur deux avis de plus du
jeu d'or (« Livraison rapide et service client réactif » classé négatif). Il colle trop au
style des avis générés. `C` = 3 garde le jeu d'or intact et passe le seuil.

**Changer `min_df` de 2 à 3** (étape 8 du TP) : `dvc repro` ne relance que `train`, car
`min_df` n'est déclaré que dans cette étape. Le F1 obtenu est 0.8461. Un second `dvc repro`
ne recalcule rien.

## 4. Réponses aux questions

**Pourquoi un vocabulaire plus long ne gagne-t-il pas toujours ?** Chaque n-gramme ajouté est
une nouvelle colonne, vue dans peu d'avis. Sur un petit jeu, ces colonnes rares apprennent du
bruit et le modèle généralise moins bien. Le TP l'observe avec n = 1 gagnant. Ici, c'est
l'inverse, pour une raison précise : l'étiquette d'un avis mitigé dépend de sa conclusion,
après « mais finalement » ou « sauf que ensuite ». Les trigrammes captent ces tournures
de trois mots (« sauf que ensuite ») et font passer le vocabulaire de 277 à 472 termes. Ce gain dépend des données : il
faut le mesurer, pas le supposer, et le vérifier en validation croisée plutôt que sur les
39 avis du test.

**Différence entre `dvc.yaml` et `MLproject` (bonus).** `dvc.yaml` décrit tout le pipeline :
les étapes, leurs dépendances, leurs paramètres et leurs sorties. DVC sait ainsi ce qu'il faut
relancer quand une entrée change, et retrouve les données par leur empreinte. `MLproject`
décrit seulement comment lancer une commande (`train`) avec ses paramètres et son
environnement Python. Il ne connaît ni l'étape `prepare`, ni les données, ni ce qui a déjà été
calculé : il ne peut donc pas remplacer `dvc.yaml` pour reproduire le pipeline complet.

**Justification de `min_f1` = 0.85.** C'est le seuil déjà exigé par
`tests/test_model.py` (`SEUIL_F1`) et écrit dans `metrics.json` depuis le TP2 : le modèle
servi et le modèle testé obéissent ainsi à la même règle, et
`tests/test_pipeline_files.py` vérifie que les deux valeurs restent égales. Sur 39 avis de
test, une erreur de plus fait perdre environ 0.025 de F1 : un seuil plus haut, comme 0.90,
refuserait un modèle pour une seule erreur. Pour tester le refus, mettre `min_f1: 0.90` donne
`Refusé : F1 0.8974 < seuil 0.9` et le code de retour 1.

**Limite.** La promotion choisit le run au meilleur F1 de test, comme le demande le TP. Le
support rappelle que ce score surestime la performance quand il sert à choisir. C'est pourquoi
chaque run enregistre aussi `f1_cv`, calculé sans le jeu de test.

## 5. Tests

`pytest -q` sur le poste, avec MLflow et DVC installés :

```
167 passed, 1 xfailed
```

(138 tests avant ce TP, plus 29 nouveaux. Le test `xfail` est l'erreur connue du jeu d'or,
« Franchement déçu, je ne commanderai plus ».)

| Fichier | Ce qu'il vérifie |
| --- | --- |
| `tests/test_prepare.py` | nettoyage, retrait des vides et des doublons, découpage stratifié sans recouvrement, reproductibilité |
| `tests/test_train.py` | refus de `ngram_max < 1` (l'exercice du TP), de `min_df < 1` et de `C <= 0`, effet de `ngram_max` sur le vocabulaire, entraînement sans MLflow |
| `tests/test_mlflow_tracking.py` | run terminé, paramètres, métriques, tags de lignée, `metrics.json` joint, modèle rechargeable |
| `tests/test_promote.py` | promotion avec alias posé, refus sous le seuil sans alias, codes de retour, chargement par `models:/sentiment@champion` |
| `tests/test_pipeline_files.py` | cohérence entre `dvc.yaml`, `params.yaml`, `MLproject`, `python_env.yaml` et le code |
| `tests/test_registre.py` | l'API sert le registre quand `SENTIMENT_REGISTRE` est définie |

Dans la CI, le job `tp1` n'installe pas MLflow : les tests MLflow y sont ignorés, et le job
`mlops` les lance avec MLflow 3.
