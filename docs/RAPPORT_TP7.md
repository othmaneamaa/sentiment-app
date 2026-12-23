# TP7 — Assistant RAG local

## Objectif

Ajouter un assistant documentaire local au projet de sentiment. Le pipeline retrouve
des passages du corpus Markdown, envoie seulement ces passages au modèle Ollama,
valide la réponse JSON et ne conserve que les citations correspondant aux passages
retrouvés. Le modèle n'est pas entraîné.

## Architecture

1. `rag.chunking` découpe les fichiers Markdown par titre, en passages de 150 mots
   avec un chevauchement de 20 mots.
2. `rag.ingest` calcule les embeddings et les écrit dans une collection ChromaDB
   persistante sous `data/chroma`.
3. `rag.retrieve` recherche les passages les plus proches par similarité cosinus et
   applique le filtre de TP éventuel.
4. `rag.generate` applique le seuil `RAG_SEUIL`, marque le texte du corpus comme
   donnée non fiable et contrôle les identifiants de citation rendus par le modèle.
5. `api.rag_router` expose `/v1/rag/ask`, `/stats` et `/ingest`. La lecture requiert
   une clé client ou admin; l'indexation requiert une clé admin.

Les index vectoriels et les identifiants de clés restent hors de Git. Le corpus
initial est `data/corpus/TP7_cours.md`; ajoutez les documents de cours autorisés
dans ce dossier avant de lancer l'indexation.

## Installation et lancement

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install torch --index-url https://download.pytorch.org/whl/cpu
pip install -r requirements-rag.txt
ollama pull qwen2.5:3b
python -c "from sentence_transformers import SentenceTransformer as S; print(S('ibm-granite/granite-embedding-107m-multilingual').encode(['test']).shape[1])"
Copy-Item .env.example .env
python verif_tp7.py
python -m rag.ingest --vider
uvicorn api.main:app --port 8000
```

Configurez dans `.env` des clés client et admin distinctes dans `API_KEYS`, ainsi que
`API_KEY` et `RAG_ADMIN_API_KEY` pour les clients Streamlit/PowerShell. Ne commitez
jamais `.env`. Si le modèle a moins de mémoire disponible, téléchargez
`llama3.2:1b` et remplacez `LLM_MODEL`.

Comme au TP6, l'API requiert également `models/sentiment.joblib`, qui n'est pas
versionné. Restaurez l'artefact du TP6 ou exécutez `python src/train.py` après avoir
rendu `data/demo_reviews.csv` disponible.

Dans les terminaux de commandes, chargez les fonctions PowerShell avec
`. .\outils_tp7.ps1`. Démarrez l'interface avec
`python -m streamlit run ui\rag_app.py --server.port 8502`. Pour ajouter ou retirer
un document dans le corpus, utilisez `.\ajouter_document.ps1`; l'API doit déjà
tourner et `RAG_ADMIN_API_KEY` doit être défini dans le terminal.

## Contrôles

```powershell
python -m rag.ingest --vider
python -m rag.eval --recherche
python scripts/tester_rag_app.py --sans-llm
python scripts/tester_rag_app.py
pytest -q tests\test_rag.py
pytest -q
```

`RAG_SEUIL` doit rester inférieur à `score_top_min_in` pour que les questions
pertinentes ne soient pas rejetées. Les mesures dépendent du corpus, du cache des
modèles et de la machine; elles ne sont pas déclarées ici comme exécutées.
