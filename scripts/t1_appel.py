"""TP7 T1 : premier appel au modèle local compatible OpenAI."""
from llm.client import complete

text, usage = complete("Réponds en une phrase : qu'est-ce qu'une API ?")
print(text)
print(usage)
