# Image de l'API de sentiment (TP6, version 3 finale) : construction en deux étapes.
#
#   docker build -t sentiment-api:tp6 .
#   docker run --rm -p 8000:8000 -v "${PWD}/models:/models:ro" sentiment-api:tp6
#
# Le modèle n'est ni dans Git ni dans l'image : il est monté en volume dans /models.
# Versions intermédiaires : etapes/Dockerfile.v1 et etapes/Dockerfile.v2.

# --- Étape 1 : construction des dépendances dans un environnement virtuel ---
FROM python:3.12-slim AS builder
ENV PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
WORKDIR /build
COPY requirements-api.txt .
RUN pip install -r requirements-api.txt

# --- Étape 2 : image d'exécution, sans outils de construction ---
FROM python:3.12-slim AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    MODEL_PATH=/models/sentiment.joblib

RUN useradd --create-home --uid 10001 appuser
WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY sentiment_app ./sentiment_app
COPY api ./api
COPY rag ./rag
COPY llm ./llm

USER appuser
EXPOSE 8000

HEALTHCHECK --interval=10s --timeout=3s --start-period=10s --retries=5 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:8000/health', timeout=2)"]

CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]
