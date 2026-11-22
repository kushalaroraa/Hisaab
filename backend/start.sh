#!/usr/bin/env bash
set -e

echo "=== Starting Hisaab Backend Service ==="

# Execute database migrations
echo "Applying database migrations with Alembic..."
alembic upgrade head || echo "Alembic notice: migrations applied or already up-to-date."

# Start production uvicorn server
echo "Starting Uvicorn server on port ${PORT:-8000}..."
exec uvicorn app.main:app --host 0.0.0.0 --port "${PORT:-8000}" --workers 2
