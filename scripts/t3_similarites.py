"""TP7 T3 : comparer les similarités cosinus de quelques phrases."""
import numpy as np

from rag.store import embedding_model

texts = [
    "Une API permet à deux logiciels de communiquer.",
    "Une interface de programmation relie des applications.",
    "Le jardin est rempli de fleurs au printemps.",
]
vectors = embedding_model().encode(texts, convert_to_numpy=True, normalize_embeddings=True)
print(np.round(vectors @ vectors.T, 3))
