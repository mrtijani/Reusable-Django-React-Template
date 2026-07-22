#!/usr/bin/env bash
# Applies migrations before handing off to the container command.
#
# Compose already guarantees PostgreSQL is *healthy* before this runs, so there
# is deliberately no wait-for-it loop here — if the database is unreachable at
# this point that is a real failure and should surface loudly, not be retried
# into a timeout.
set -euo pipefail

# Only ONE service may migrate. The worker and beat are built from this same
# image and start alongside the backend; when all three ran migrate together,
# first boot raced on creating django_migrations itself and beat died with
# MigrationSchemaMissing. Django's advisory lock does not cover that initial
# table creation. The backend sets RUN_MIGRATIONS=true; worker and beat wait
# for the backend to be healthy, so migrations are already applied when they
# start.
if [ "${RUN_MIGRATIONS:-false}" = "true" ]; then
    echo "==> Applying database migrations"
    python manage.py migrate --noinput
else
    echo "==> Skipping migrations (RUN_MIGRATIONS is not 'true')"
fi

echo "==> Starting: $*"
exec "$@"
