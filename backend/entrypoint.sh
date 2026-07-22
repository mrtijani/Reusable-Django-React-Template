#!/usr/bin/env bash
# Applies migrations before handing off to the container command.
#
# Compose already guarantees PostgreSQL is *healthy* before this runs, so there
# is deliberately no wait-for-it loop here — if the database is unreachable at
# this point that is a real failure and should surface loudly, not be retried
# into a timeout.
set -euo pipefail

echo "==> Applying database migrations"
python manage.py migrate --noinput

echo "==> Starting: $*"
exec "$@"
