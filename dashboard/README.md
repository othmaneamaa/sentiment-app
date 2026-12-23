# Tableau de bord sentiment-app

Une application Streamlit qui réunit les interfaces du dépôt et affiche les résultats TP8 :

| Page | Ce qu’elle montre | Route appelée |
|---|---|---|
| Accueil | État de l’API sentiment, de l’API RAG, d’Ollama et de MLflow ; commandes de relance | `GET /health`, `GET /v1/rag/stats`, `GET /api/tags` |
| Sentiment | Un avis, un lot CSV, l’historique de la session et la répartition des verdicts | `POST /predict` |
| Assistant RAG | Une question sur le cours : réponse citée ou abstention, citations vérifiées, passages retrouvés | `POST /v1/rag/ask` |
| Résultats TP8 | Scores F1, seuil, décision de promotion/refus et journal du dernier pipeline local | `tp8\journal.txt` |

Après le TP7, une seule API sert les deux pages : `uvicorn api.main:app --port 8000`.
La page TP8 lit le journal créé par `tp8\lancer.py`; elle n'exécute pas le pipeline. Lancez
celui-ci depuis le dossier `tp8` avec Docker avant d'ouvrir la page « Résultats TP8 ».

## Installation

Les fichiers du tableau de bord sont déjà placés à la racine du dépôt. Dans le
nouveau dossier du projet, activez l'environnement virtuel et installez les
dépendances du tableau de bord :

```powershell
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install -r requirements-rag.txt
```

Streamlit 1.40 ou plus est requis. Téléchargez Ollama et l'embedding selon
`docs/RAPPORT_TP7.md`, puis créez et configurez le fichier d'environnement :

```powershell
Copy-Item .env.example .env
notepad .env
```

La valeur `API_KEY` doit correspondre à la clé client déclarée dans `API_KEYS`;
`RAG_ADMIN_API_KEY` doit correspondre à la clé admin. Le tableau de bord envoie
la clé client aux routes RAG protégées.

Comme au TP6, l'API requiert également `models\sentiment.joblib`. L'index RAG doit
avoir été créé avec `python -m rag.ingest --vider`.

## Relancer l’application

### En une commande

```powershell
cd C:\Users\Lenovo\Desktop\IA-DEV-2\Tp1\Tp1\sentiment-app-latest
.\lancer_tableau.ps1
```

Le script vérifie Ollama et le port 8000, ouvre l’API dans une fenêtre, attend qu’elle réponde, puis ouvre le tableau de bord dans une autre fenêtre, sur http://localhost:8503.

### À la main, avec deux terminaux

Terminal 1, l’API :

```powershell
cd C:\Users\Lenovo\Desktop\IA-DEV-2\Tp1\Tp1\sentiment-app-latest
.venv\Scripts\Activate.ps1
docker compose down        # si la pile du TP6 tourne encore : libère le port 8000 et la mémoire
ollama list                # Ollama répond et qwen2.5:3b est présent
uvicorn api.main:app --port 8000
```

Attendre `Application startup complete`.

Terminal 2, le tableau de bord :

```powershell
cd C:\Users\Lenovo\Desktop\IA-DEV-2\Tp1\Tp1\sentiment-app-latest
.venv\Scripts\Activate.ps1
python -m streamlit run dashboard\app.py --server.port 8503
```

### Vérifier

```powershell
curl.exe -s http://localhost:8000/health    # status=OK et nom du modèle chargé
. .\outils_tp7.ps1
Get-RagStats                                # chunks non nul
```

### Arrêter

Ctrl+C dans la fenêtre de l’API, puis dans celle du tableau de bord.

## Les ports

| Port | Service |
|---|---|
| 8000 | API FastAPI (sentiment et RAG) |
| 8501 | Interface Streamlit du TP6 (Compose) |
| 8502 | Interface Streamlit du RAG (`ui\rag_app.py`) |
| 8503 | Ce tableau de bord |
| 11434 | Ollama |
| 5000 | MLflow (facultatif, profil `tracking`) |

## Adresses

Les adresses se changent dans la barre latérale (« Adresses des services ») ou par variable d’environnement avant le lancement : `SENTIMENT_API_URL`, `RAG_API_URL`, `OLLAMA_URL`, `MLFLOW_URL`. Par défaut, tout pointe sur `localhost`.

## Dépannage

| Symptôme | Cause | Correction |
|---|---|---|
| « API injoignable » sur les deux pages | API arrêtée | Terminal 1 : `uvicorn api.main:app --port 8000` |
| Sentiment marche, « Routes RAG absentes » | Routeur RAG non branché dans `api\main.py` | `Select-String -Path api\main.py -Pattern rag_router` |
| « Index vide » | Corpus jamais ingéré | `python -m rag.ingest`, puis redémarrer l’API |
| Ollama en rouge, question RAG sans réponse | Ollama arrêté | Lancer l’application Ollama ou `ollama serve` |
| Port 8000 déjà occupé | Pile Docker du TP6 encore lancée | `docker compose down` |
| `st.navigation` inconnu | Streamlit trop ancien | `python -m pip install -U streamlit` |

Pour ajouter ou retirer des documents du corpus, utiliser l’onglet Corpus de `ui\rag_app.py` ou `ajouter_document.ps1`.
