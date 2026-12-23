"""TP7 T2 : demander une réponse JSON et la valider avec Pydantic."""
from llm.client import generate_json

answer, usage = generate_json(
    [
        {
            "role": "system",
            "content": "Retourne un objet JSON avec answer, citations et abstention.",
        },
        {"role": "user", "content": "Explique en une phrase ce qu'est une API."},
    ]
)
print(answer.model_dump_json(indent=2))
print(usage)
