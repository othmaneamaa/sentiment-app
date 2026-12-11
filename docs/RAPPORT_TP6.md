# Rapport TP6 : conteneuriser l'API et la déployer avec Docker Compose

Binôme : ERRACHID MOHCINE et OTHMANE AMAADOUR · Dépôt : `sentiment-app` · Tag : `tp6`

Les mesures ci-dessous sont **les nôtres**, relevées sur ____ (système), Docker ____ (`docker --version`).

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
| Contexte sans `.dockerignore` | `docker build ... --progress=plain` (ligne `transferring context`) | ____ |
| Contexte avec `.dockerignore` | idem | ____ |
| `.env` présent dans l'image v1 sans `.dockerignore` ? | `docker run --rm --entrypoint sh sentiment-api:v1 -c "ls -a /app"` | ____ |
| Taille image v1 | `docker image ls sentiment-api` | ____ |
| v1 : rebuild sans changement | `Measure-Command` | ____ s |
| v1 : rebuild après un commentaire dans `api/main.py` | `Measure-Command` | ____ s |
| v2 : premier build | `Measure-Command` | ____ s |
| v2 : rebuild après un commentaire dans `api/main.py` | `Measure-Command` (lignes `CACHED`) | ____ s |
| v2 : rebuild après modification de `requirements-api.txt` | `Measure-Command` | ____ s |
| Taille image v2 | `docker image ls sentiment-api` | ____ |
| Taille image v3 (deux étapes) | `docker image ls sentiment-api` | ____ |
| Utilisateur dans le conteneur | `docker exec api-tp6 id` | ____ |
| État de santé | `docker inspect api-tp6 --format "{{.State.Health.Status}}"` | ____ |

## 3. Test de réception et tests de conformité

Sortie complète de `python scripts\smoke_test.py` :

```
(coller ici)
```

Sortie de `pytest -q` (dernière ligne) :

```
(coller ici)
```

## 4. Questions de compréhension

**Q1. Cache.** Docker réutilise une couche si son instruction et ses fichiers d'entrée n'ont pas changé, **et** si toutes les couches précédentes ont été réutilisées. Dans la v1, `COPY . .` précède `pip install` : modifier un commentaire de `api/main.py` change le contenu copié, donc cette couche est refaite, et toutes celles qui suivent aussi, dont l'installation des dépendances (____ s mesurées). Dans la v2, on copie d'abord `requirements-api.txt` seul, puis on installe, puis on copie le code : un changement dans `api/` n'invalide que la dernière couche, l'installation reste `CACHED` (____ s). Si l'on modifie `requirements-api.txt`, la couche `COPY requirements-api.txt` change, donc `pip install` et tout ce qui suit sont refaits (____ s) : c'est normal, les dépendances ont changé.

**Q2. Réseau.** (a) Dans un conteneur, `127.0.0.1` désigne le conteneur lui-même. Le port publié avec `-p` arrive sur l'interface réseau du conteneur, pas sur sa boucle locale : un serveur lié à `127.0.0.1` ne reçoit donc rien (panne 2 du T6 reproduite). `0.0.0.0` écoute sur toutes les interfaces. Sur notre poste, `127.0.0.1` suffit car le client est sur la même machine. (b) Dans Compose, chaque service a son propre conteneur. `localhost` dans `ui` désignerait le conteneur de l'interface, où aucune API ne tourne. Sur le réseau `backend`, Compose fournit un DNS interne : le nom du service, `api`, résout vers le conteneur de l'API, d'où `http://api:8000`.

**Q3. Multi-étapes.** Non : v3 = ____, v2 = ____. La v3 est même un peu plus grande : l'environnement virtuel `/opt/venv` contient sa propre copie de `pip`, déjà présent dans l'image de base. L'essentiel de l'image, c'est l'image de base `python:3.12-slim` (environ ____ d'après `docker history`) et les bibliothèques installées (scikit-learn, numpy, scipy). Une construction en deux étapes réduit fortement la taille quand la construction a besoin d'outils lourds qui ne servent pas à l'exécution : compilateur (`gcc`, `build-essential`) pour compiler une dépendance, en-têtes de développement, Node pour construire un frontend, ou un SDK complet (Go, Java) alors que seul le binaire est livré. Ici, toutes nos dépendances arrivent en roues précompilées : il n'y a rien à laisser dans l'étape `builder`.

**Q4. Modèle en volume.** Avantages : (1) on remplace le modèle (réentraînement) sans reconstruire ni republier l'image ; (2) l'image reste légère et ne contient aucune donnée entraînée, donc on peut la partager librement, et le même code sert plusieurs modèles. Inconvénients : (1) l'image seule ne suffit pas, il faut livrer le modèle à côté et monter le bon dossier (si `./models` est absent, Docker le crée vide et l'API plante) ; (2) on perd la garantie qu'une étiquette d'image correspond à un couple code + modèle précis, et la version de scikit-learn du modèle peut diverger de celle de l'image. En production, on préférerait l'embarquer quand le déploiement doit être immuable et traçable (une étiquette = un modèle, retour arrière simple), ou sur une plateforme sans volume persistant (Kubernetes sans stockage partagé, service serverless) : c'est l'objet de l'extension `Dockerfile.autonome`.

**Q5. Hygiène et secrets.** Observé au T3 sans `.dockerignore` : (1) `.env` est copié dans l'image, donc nos clés d'API (`API_KEYS`) partent avec l'image chez quiconque la récupère, et restent dans une couche même si on les supprime plus loin ; (2) `.venv` et `.git` sont envoyés : contexte de ____ au lieu de ____, image beaucoup plus grosse, build lent, et tout l'historique Git (avec d'éventuels anciens secrets) se retrouve dans l'image. Une clé secrète se fournit **à l'exécution** : variable d'environnement lue depuis `.env` (hors Git) avec `env_file`, ou mieux un secret Compose (`secrets:` monté dans `/run/secrets/...`) ou le gestionnaire de secrets de la plateforme (secrets GitHub Actions en CI). Jamais dans `ENV` ou `ARG` du Dockerfile, qui restent visibles avec `docker history` et `docker inspect`.

## 5. Extension : image autonome

`docker build -f Dockerfile.autonome -t sentiment-api:autonome .` puis `docker run --rm -p 8002:8000 sentiment-api:autonome` : `/health` répond ____ sans `-v`.

**Première tentative en échec** (sans `Dockerfile.autonome.dockerignore`) : `"/models/sentiment.joblib": not found`. Cause : `.dockerignore` exclut `models/`, donc le modèle n'est jamais envoyé à Docker et `COPY` ne le trouve pas. **Correction sans toucher à `.dockerignore`** : BuildKit utilise en priorité un fichier d'exclusions propre au Dockerfile, `Dockerfile.autonome.dockerignore`, qui exclut tout sauf `models/sentiment.joblib` et `models/metrics.json`. Le modèle appartient à `appuser` grâce à `COPY --chown=appuser:appuser`.

## 6. Difficultés rencontrées

| Symptôme (message exact) | Cause | Correction |
|---|---|---|
| Notre `requirements.txt` installe MLflow, DVC et sentence-transformers (PyTorch) | Il sert à tout le projet, pas seulement à l'API | `requirements-api.txt` et `requirements-ui.txt`, limités à ce que chaque image exécute |
| `FileNotFoundError: modèle introuvable : /models/absent.joblib absent` puis `Application startup failed. Exiting.` | `MODEL_PATH` cassé volontairement (T9) | `ui` n'a jamais démarré grâce à `service_healthy` ; chemin rétabli |
| `"/models/sentiment.joblib": not found` (extension) | `.dockerignore` exclut `models/` | `Dockerfile.autonome.dockerignore` |
| ____ | ____ | ____ |

## 7. Répartition du travail

| Membre | Contribution |
|---|---|
| ____ | ____ |
| ____ | ____ |
