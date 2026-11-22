#!/usr/bin/env bash
set -e

echo "=== Starting Hisaab Backend Service ==="

# Execute database migrations (fail fast if migration fails)
echo "Applying database migrations with Alembic..."
alembic upgrade head

# Start production uvicorn server
echo "Starting Uvicorn server on port ${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 2
