#!/bin/sh
# Let the preconfigured server connect with the Compose database password.
set -eu
umask 077
printf 'db:5432:*:si220:%s\n' "$PGPASSWORD" > /var/lib/pgadmin/pgpass
exec /entrypoint.sh "$@"
