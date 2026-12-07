#!/bin/sh
# Entrypoint: wait for PostgreSQL, apply migrations, collect static files, then run CMD
set -e

DB_HOST="${DB_HOST:-db}"
DB_PORT="${DB_PORT:-5432}"

echo "Waiting for PostgreSQL at ${DB_HOST}:${DB_PORT}..."
until nc -z "$DB_HOST" "$DB_PORT"; do
  sleep 1
done
echo "PostgreSQL is up."

# safe_migrate = migrate under a PostgreSQL advisory lock, so several
# replicas (Kubernetes pods) starting at once do not run migrations in parallel
python manage.py safe_migrate
python manage.py collectstatic --noinput

exec "$@"
