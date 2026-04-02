#!/usr/bin/env bash
# scripts/setup.sh — One-command setup: ensure pgvector, migrate, seed, run
set -euo pipefail

echo "==> Waiting for PostgreSQL..."
until pg_isready -h "${PGHOST:-db}" -U slo -d slo_advisor 2>/dev/null; do
  sleep 1
done

echo "==> Enabling pgvector extension..."
PGPASSWORD=slo_dev_password psql -h "${PGHOST:-db}" -U slo -d slo_advisor \
  -c "CREATE EXTENSION IF NOT EXISTS vector;" 2>/dev/null || true

echo "==> Running database migrations..."
alembic upgrade head 2>/dev/null || echo "Alembic migration skipped (tables may already exist)"

echo "==> Seeding data..."
python -m seed.loader

echo "==> Starting SLO Advisor API on port 8000..."
echo "    Swagger UI: http://localhost:8000/docs"
echo "    API Key:    demo-api-key-123"
echo ""
uvicorn src.main:app --host 0.0.0.0 --port 8000 --reload
