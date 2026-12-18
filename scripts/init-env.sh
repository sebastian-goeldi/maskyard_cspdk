#!/bin/sh
# Keep an existing deployment's credentials when invoked again.
set -eu
umask 077
for key in RAY_AUTH_TOKEN POSTGRES_PASSWORD; do
  if ! grep -q "^$key=." .env 2>/dev/null; then
    value=$(openssl rand -hex 32)
    printf '\n%s=%s\n' "$key" "$value" >> .env
  fi
done
