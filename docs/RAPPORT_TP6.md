# Rapport TP6 : conteneuriser l'API et la déployer avec Docker Compose

Binôme : ERRACHID MOHCINE et OTHMANE AMAADOUR · Dépôt : `sentiment-app` · Tag : `tp6`

Les mesures ci-dessous sont **les nôtres**, relevées sur Windows avec Docker Desktop (WSL 2), Docker 29.10.1, build c48360f (`docker --version`).

## 1. Ce qui a été livré

| Fichier | Rôle |
|---|---|
| `etapes/Dockerfile.v1` | Version naïve : `COPY . .` avant `pip install`, root, pas de sonde |
| `etapes/Dockerfile.v2` | Dépendances avant le code, `PIP_NO_CACHE_DIR`, utilisateur `appuser` (uid 10001), `HEALTHCHECK` |
| `Dockerfile` | Version finale (v3) en deux étapes : `builder` puis `runtime` |
| `.dockerignore` | Exclut `.git`, `.venv`, `.env`, `models/`, `data/`, `tests/`, la documentation |
| `requirements-api.txt`, `requirements-ui.txt` | Dépendances des images seulement (le `requirements.txt` du dépôt contient MLflow, DVC, sentence-transformers : trop lourd pour l'image) |
| `api/model.py`, `sentiment_app/predict.py` | Chemin du modèle lu dans `MODEL_PATH` (ou `SENTIMENT_MODELE`), journal « Modèle chargé depuis ... » |
| `ui/Dockerfile` | Image de l'interface Streamlit |
| `docker-compose.yml` | Services `api`, `ui`, et `mlflow` (profil `tracking`) |
| `.env.example` | Ports, niveau de journalisation, clés de l'API. `.env` reste hors de Git |
| `scripts/smoke_test.py` | Test de réception (9 vérifications) |
| `tests/test_tp6_conformite.py` | 20 tests de conformité, sans Docker |
| `Dockerfile.autonome` | Extension : image qui embarque le modèle |
| `.github/workflows/ci.yml` | Le job `docker` lance maintenant la pile Compose et le test de réception |

**Adaptation à notre dépôt.** Notre modèle s'appelle `models/sentiment.joblib` (et non `model.joblib`), donc `MODEL_PATH=/models/sentiment.joblib`. Notre API répond `{"status":"OK","model":"..."}` sur `/health`. L'image copie `api/` **et** `sentiment_app/`, car l'API importe le paquet du TP6 précédent. Avant ce TP, notre Dockerfile réentraînait le modèle pendant la construction ; il est maintenant monté en volume, comme le demande l'énoncé.

## 2. Mesures

| Mesure | Commande | Valeur |
|---|---|---|
| Contexte sans `.dockerignore` | `docker build ... --progress=plain` (ligne `transferring context`) | 1,04 Go, transférés en 244 s |
| Contexte avec `.dockerignore` | idem | 5,37 kB |
| `.env` présent dans l'image v1 sans `.dockerignore` ? | `docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app"` | Oui : `.env`, mais aussi `.venv`, `.git`, `mlflow.db` et `mlruns`. Image de 2,17 Go |
| Taille image v1 (avec `.dockerignore`) | `docker image ls sentiment-api` | 712 Mo |
| v1 : rebuild sans changement | `Measure-Command` | 2,3 s |
| v1 : rebuild après un commentaire dans `api/main.py` | `Measure-Command` | 166 s |
| v2 : premier build | `Measure-Command` | 97 s |
| v2 : rebuild après un commentaire dans `api/main.py` | `Measure-Command` (lignes `CACHED`) | 2,5 s |
| v2 : rebuild après modification de `requirements-api.txt` | `Measure-Command` | 105 s |
| Taille image v2 | `docker image ls sentiment-api` | 557 Mo |
| Taille image v3 (deux étapes) | `docker image ls sentiment-api` | 574 Mo |
| Utilisateur dans le conteneur | `docker exec api-tp6 id` | `uid=10001(appuser) gid=10001(appuser)` |
| État de santé | `docker inspect api-tp6 --format "{{.State.Health.Status}}"` | `healthy` |

## 3. Test de réception et tests de conformité

Sortie complète de `python scripts\smoke_test.py` :

```
== Test de réception TP6 ==
1) Démarrage : docker compose up -d --wait --wait-timeout 180 --build
  [OK    ] docker compose up --wait (services healthy)
2) API
  [OK    ] GET /health répond 200 (code 200)
  [OK    ] le modèle est chargé ({"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"})
  [OK    ] POST /predict avis positif ({"label":"POSITIVE","score":0.7872,"text":"Excellent produit je recommande vivem)
  [OK    ] POST /predict avis négatif ({"label":"NEGATIVE","score":0.7221,"text":"Produit cassé, à fuir, très déçu"})
  [OK    ] POST /predict texte vide refusé (422) (code 422)
3) Interface
  [OK    ] Streamlit répond (/_stcore/health) (code 200)
4) Hygiène de l'image
  [OK    ] l'API ne tourne pas en root (uid 10001)
  [OK    ] aucun .env dans l'image
5) Arrêt : docker compose down

Résultat : 9/9 vérifications réussies
```

Sortie de `pytest -q` (dernière ligne) :

```
187 passed, 1 xfailed, 80 warnings in 403.79s (0:06:43)
```

187 tests : les 167 des TP précédents et 20 tests de conformité du TP6.

## 4. Questions de compréhension

**Q1. Cache.** Docker réutilise une couche si son instruction et ses fichiers d'entrée n'ont pas changé, **et** si toutes les couches précédentes ont été réutilisées. Dans la v1, `COPY . .` précède `pip install` : modifier un commentaire de `api/main.py` change le contenu copié, donc cette couche est refaite, et toutes celles qui suivent aussi, dont l'installation des dépendances (166 s mesurées, contre 2,3 s sans modification). Dans la v2, on copie d'abord `requirements-api.txt` seul, puis on installe, puis on copie le code : un changement dans `api/` n'invalide que la dernière couche, l'installation reste `CACHED` (2,5 s au lieu de 166 s). Si l'on modifie `requirements-api.txt`, la couche `COPY requirements-api.txt` change, donc `pip install` et tout ce qui suit sont refaits (105 s) : c'est normal, les dépendances ont changé.

**Q2. Réseau.** (a) Dans un conteneur, `127.0.0.1` désigne le conteneur lui-même. Le port publié avec `-p` arrive sur l'interface réseau du conteneur, pas sur sa boucle locale : un serveur lié à `127.0.0.1` ne reçoit donc rien (panne 2 du T6 reproduite). `0.0.0.0` écoute sur toutes les interfaces. Sur notre poste, `127.0.0.1` suffit car le client est sur la même machine. (b) Dans Compose, chaque service a son propre conteneur. `localhost` dans `ui` désignerait le conteneur de l'interface, où aucune API ne tourne. Sur le réseau `backend`, Compose fournit un DNS interne : le nom du service, `api`, résout vers le conteneur de l'API, d'où `http://api:8000`.

**Q3. Multi-étapes.** Non : v3 = 574 Mo, v2 = 557 Mo. La v3 est même un peu plus grande : l'environnement virtuel `/opt/venv` contient sa propre copie de `pip`, déjà présent dans l'image de base. L'essentiel de l'image, c'est l'image de base `python:3.12-slim` (visible comme première couche dans `docker history`) et les bibliothèques installées (scikit-learn, numpy, scipy). Une construction en deux étapes réduit fortement la taille quand la construction a besoin d'outils lourds qui ne servent pas à l'exécution : compilateur (`gcc`, `build-essential`) pour compiler une dépendance, en-têtes de développement, Node pour construire un frontend, ou un SDK complet (Go, Java) alors que seul le binaire est livré. Ici, toutes nos dépendances arrivent en roues précompilées : il n'y a rien à laisser dans l'étape `builder`.

**Q4. Modèle en volume.** Avantages : (1) on remplace le modèle (réentraînement) sans reconstruire ni republier l'image ; (2) l'image reste légère et ne contient aucune donnée entraînée, donc on peut la partager librement, et le même code sert plusieurs modèles. Inconvénients : (1) l'image seule ne suffit pas, il faut livrer le modèle à côté et monter le bon dossier (si `./models` est absent, Docker le crée vide et l'API plante) ; (2) on perd la garantie qu'une étiquette d'image correspond à un couple code + modèle précis, et la version de scikit-learn du modèle peut diverger de celle de l'image. En production, on préférerait l'embarquer quand le déploiement doit être immuable et traçable (une étiquette = un modèle, retour arrière simple), ou sur une plateforme sans volume persistant (Kubernetes sans stockage partagé, service serverless) : c'est l'objet de l'extension `Dockerfile.autonome`.

**Q5. Hygiène et secrets.** Observé au T3 sans `.dockerignore` : (1) `.env` est copié dans l'image, donc nos clés d'API (`API_KEYS`) partent avec l'image chez quiconque la récupère, et restent dans une couche même si on les supprime plus loin ; (2) `.venv` et `.git` sont envoyés : contexte de 1,04 Go (244 s de transfert) au lieu de 5,37 kB, image de 2,17 Go au lieu de 712 Mo, et tout l'historique Git (avec d'éventuels anciens secrets) se retrouve dans l'image. Une clé secrète se fournit **à l'exécution** : variable d'environnement lue depuis `.env` (hors Git) avec `env_file`, ou mieux un secret Compose (`secrets:` monté dans `/run/secrets/...`) ou le gestionnaire de secrets de la plateforme (secrets GitHub Actions en CI). Jamais dans `ENV` ou `ARG` du Dockerfile, qui restent visibles avec `docker history` et `docker inspect`.

## 5. Extension : image autonome

`docker build -f Dockerfile.autonome -t sentiment-api:autonome .` puis `docker run --rm -p 8002:8000 sentiment-api:autonome` : `/health` répond `{"status":"OK","model":"tfidf-logreg (TP2, models/sentiment.joblib)"}` sans `-v`.

**Première tentative en échec** (sans `Dockerfile.autonome.dockerignore`) : `"/models/sentiment.joblib": not found`. Cause : `.dockerignore` exclut `models/`, donc le modèle n'est jamais envoyé à Docker et `COPY` ne le trouve pas. **Correction sans toucher à `.dockerignore`** : BuildKit utilise en priorité un fichier d'exclusions propre au Dockerfile, `Dockerfile.autonome.dockerignore`, qui exclut tout sauf `models/sentiment.joblib` et `models/metrics.json`. Le modèle appartient à `appuser` grâce à `COPY --chown=appuser:appuser`.

## 6. Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
|---|---|---|
| Notre `requirements.txt` installe MLflow, DVC et sentence-transformers (PyTorch) | Il sert à tout le projet, pas seulement à l'API | `requirements-api.txt` et `requirements-ui.txt`, limités à ce que chaque image exécute |
| `FileNotFoundError: modèle introuvable : /models/absent.joblib absent` puis `Application startup failed. Exiting.` | `MODEL_PATH` cassé volontairement (T9) | `ui` n'a jamais démarré grâce à `service_healthy` ; chemin rétabli |
| `"/models/sentiment.joblib": not found` (extension) | `.dockerignore` exclut `models/` | `Dockerfile.autonome.dockerignore` |
| Transfert du contexte très long (244 s) et rebuild v1 de 166 s | `.venv` envoyé sans `.dockerignore` ; puis `pip install` refait à chaque modification, sur un réseau lent | `.dockerignore`, puis l'ordre des couches de la v2 |
| Erreur de `git apply` : `can't open patch` | Les patchs étaient restés dans Téléchargements | Copie dans `C:\IA-DEV\patches-tp6\` |

## 7. Répartition du travail

| Membre | Contribution |
|---|---|
| Mohcine Errachid | TP6 : `MODEL_PATH`, Dockerfile v1, v2 et v3, `.dockerignore`, Docker Compose (`api`, `ui`, `mlflow`), test de réception, tests de conformité, job CI, image autonome, mesures et rapport |
| Othmane Amaadour | API, interface et modèle des TP précédents, sur lesquels le TP6 s'appuie |
