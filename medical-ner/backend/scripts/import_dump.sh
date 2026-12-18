#!/usr/bin/env bash
# Import the data-only dump medical_ner_data.sql into the current schema.
#
# The dump was taken from an older version of the app, so it is adapted on the fly:
#   - schema comes from `alembic upgrade head` (the dump has no CREATE TABLE)
#   - its alembic_version row (ec66895a8f57, not in this repo's history) is skipped
#   - `SET transaction_timeout` (pg_dump 18) is dropped for PostgreSQL 16
#   - corrections rows have 5 positional values (old table): columns are named,
#     status defaults to 'pending_review'
#   - articles.status / sentences.pipeline_status were stored as enum NAMES
#     (COMPLETED); the app stores VALUES (completed)
# Everything runs in one transaction: on error nothing is imported.
#
# Usage (from medical-ner/backend, venv active, DB empty):
#   scripts/import_dump.sh path/to/medical_ner_data.sql
# PSQL defaults to the docker-compose container; override for a local server:
#   PSQL="psql -h localhost -U medical_user -d medical_ner" scripts/import_dump.sh dump.sql
set -euo pipefail

DUMP="${1:-data/sql/medical_ner_data.sql}"
PSQL="${PSQL:-docker exec -i medical_ner_postgres psql -U medical_user -d medical_ner}"
[ -f "$DUMP" ] || { echo "Dump not found: $DUMP" >&2; exit 1; }

echo "==> Creating schema (alembic upgrade head)"
alembic upgrade head

existing=$($PSQL -Atc "SELECT count(*) FROM articles")
if [ "$existing" != "0" ]; then
  echo "articles already has $existing rows; refusing to import twice." >&2
  exit 1
fi

echo "==> Importing $DUMP"
{
  echo "ALTER TABLE public.corrections ALTER COLUMN status SET DEFAULT 'pending_review';"
  grep -v -e '^INSERT INTO public.alembic_version ' -e '^SET transaction_timeout' "$DUMP" \
    | sed 's/^INSERT INTO public\.corrections VALUES/INSERT INTO public.corrections (id, original_text, original_entities, corrected_entities, created_at) VALUES/'
  echo "ALTER TABLE public.corrections ALTER COLUMN status DROP DEFAULT;"
  echo "UPDATE public.articles SET status = lower(status) WHERE status <> lower(status);"
  echo "UPDATE public.sentences SET pipeline_status = lower(pipeline_status) WHERE pipeline_status <> lower(pipeline_status);"
} | $PSQL -q -v ON_ERROR_STOP=1 --single-transaction >/dev/null

echo "==> Imported:"
$PSQL -c "SELECT 'articles' AS table, count(*) FROM articles UNION ALL SELECT 'sentences', count(*) FROM sentences UNION ALL SELECT 'corrections', count(*) FROM corrections"
echo "Next: python scripts/seed_admin.py"
