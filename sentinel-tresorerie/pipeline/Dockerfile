# Image batch/ETL (datalake médaillon bronze/silver/gold, ADR 0002) et pipeline
# BMS historique. Dépendances analytiques complètes (pandas, pandera, scikit-learn,
# statsmodels, hmmlearn) — jamais mélangées à l'image API (backend/Dockerfile).
# Build : docker build -f pipeline/Dockerfile -t sentinel-pipeline:<version> .
# Exécution : docker run --rm sentinel-pipeline:<version> python -m pipeline.lake.bronze_ingest ...

FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements.txt .
RUN pip install --no-cache-dir --user -r requirements.txt

FROM python:3.12-slim
RUN useradd --create-home --uid 10002 sentinel
WORKDIR /app
COPY --from=builder /root/.local /home/sentinel/.local
COPY pipeline ./pipeline
COPY modeles ./modeles
COPY alembic.ini .
COPY migrations ./migrations
ENV PATH=/home/sentinel/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
USER sentinel
# Pas de CMD par défaut : cette image n'est qu'un runtime pour des jobs batch
# explicites, ex. `docker run --rm sentinel-pipeline:<version> -m pipeline.lake.bronze_ingest ...`
ENTRYPOINT ["python"]
