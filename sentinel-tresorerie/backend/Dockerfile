# Image de production de l'API SENTINEL TREASURY & ALM (backend/app, FastAPI).
# Build : docker build -f backend/Dockerfile -t sentinel-backend:<version> .
# (contexte = racine du dépôt, car backend/app importe via le package "backend")

FROM python:3.12-slim AS builder
WORKDIR /build
COPY requirements-api.txt .
RUN pip install --no-cache-dir --user -r requirements-api.txt

FROM python:3.12-slim
RUN useradd --create-home --uid 10001 sentinel
WORKDIR /app
COPY --from=builder /root/.local /home/sentinel/.local
COPY backend/app ./backend/app
COPY backend/__init__.py ./backend/__init__.py
# NOTE : les migrations Alembic propres au backend (tables lake./silver./gold.,
# cf. ADR 0002 et le backlog T1.1-T1.3) seront copiées ici une fois livrées ;
# l'alembic.ini actuel à la racine pointe encore sur le schéma historique
# pipeline/chargement (MSVT) et ne doit pas être embarqué tel quel dans cette
# image API.
ENV PATH=/home/sentinel/.local/bin:$PATH \
    PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1
USER sentinel
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=3s --retries=5 \
  CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=2)" || exit 1
CMD ["uvicorn", "backend.app.main:app", "--host", "0.0.0.0", "--port", "8000"]
