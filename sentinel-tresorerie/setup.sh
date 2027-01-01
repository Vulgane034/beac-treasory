#!/usr/bin/env bash
# Installe l'environnement de développement SENTINEL TREASURY & ALM et initialise la base.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"

echo "== Python =="
python3 -m venv .venv
source .venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
pre-commit install

echo "== Frontend =="
(cd frontend && npm install)

echo "== Infrastructure (PostgreSQL) =="
docker compose up -d postgres
echo "Attente de PostgreSQL..."
until docker compose exec -T postgres pg_isready -U "${POSTGRES_USER:-sentinel}" >/dev/null 2>&1; do
  sleep 1
done

echo "== Initialisation de la base =="
alembic upgrade head
python -m pipeline.chargement.init_db

echo "Prêt. 'docker compose --profile phase3 up -d' active ChromaDB/Ollama (phase RAG optionnelle)."
