# TP7 : RAG local

## Objectif

Le TP7 ajoute à l'application de sentiment un assistant local qui répond aux questions
sur les documents de cours. Le système combine une recherche vectorielle et un modèle
génératif, sans entraîner ce modèle.

## Modèles et outils

Le serveur Ollama expose une API compatible OpenAI sur
`http://localhost:11434/v1`. Le modèle principal est `qwen2.5:3b`; le modèle de
repli pour les machines ayant peu de mémoire est `llama3.2:1b`. Le modèle
`ibm-granite/granite-embedding-107m-multilingual` produit des vecteurs de dimension
384. ChromaDB conserve localement les passages indexés.

## Pipeline de réponse

La question est transformée en embedding, puis comparée aux passages du corpus avec
une similarité cosinus. Le seuil `RAG_SEUIL` permet de s'abstenir rapidement si les
passages sont trop éloignés. Le modèle reçoit uniquement les passages retenus et
produit un objet JSON validé par Pydantic. Le code refuse les citations qui ne
correspondent pas exactement aux identifiants des passages retrouvés.

Une réponse utile doit s'appuyer sur au moins une citation. Quand les passages sont
insuffisants, quand le modèle s'abstient ou quand une citation est inconnue, le
système renvoie une abstention plutôt qu'une réponse non vérifiable.

## Indexation

Les documents du corpus sont des fichiers Markdown UTF-8 placés dans `data/corpus`.
Ils sont découpés en passages de 150 mots avec un chevauchement de 20 mots, puis
stockés dans `data/chroma`. Après avoir retiré ou modifié un document, l'index doit
être reconstruit avec `python -m rag.ingest --vider`.

## Démarrage

Installer PyTorch CPU puis `requirements-rag.txt`, télécharger les modèles avant
d'activer le mode hors ligne, indexer le corpus, puis lancer l'API FastAPI. Les routes
`/v1/rag/ask` et `/v1/rag/stats` sont réservées aux clés client/admin; l'ingestion
est réservée au rôle admin.
