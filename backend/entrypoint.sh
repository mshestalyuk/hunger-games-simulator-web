#!/bin/sh
set -e

echo "Running migrations..."
alembic upgrade head

echo "Seeding arenas..."
python -m app.seed

# Extra args (e.g. --reload from docker-compose.dev.yml) are passed to uvicorn
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 "$@"
