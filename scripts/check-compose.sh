#!/bin/sh
# Run from the project root using an isolated Compose project and free host ports.
set -eu
engine=${1:-docker}
export COMPOSE_PROJECT_NAME=${COMPOSE_PROJECT_NAME:-si220check}
compose() { "$engine" compose "$@"; }
dir=$(mktemp -d)
trap 'rm -f "$dir/cert.pem" "$dir/first.pem" "$dir/first" "$dir/second"; rmdir "$dir"' EXIT
check() {
  count=0
  until compose exec -T web python -c 'import ssl, urllib.request as u; u.urlopen("https://localhost:8443/build",context=ssl.create_default_context(cafile="/certs/cert.pem"),timeout=3)' 2>/dev/null; do
    count=$((count+1))
    if [ "$count" -ge 90 ]; then compose logs --tail=60; exit 1; fi
    sleep 2
  done
  for service in ray web; do
    test "$(compose exec -T "$service" id -u)" = 10001
  done
  test "$(compose port ray 8265)" = 127.0.0.1:8265
  test "$(compose port web 8443)" = 127.0.0.1:8443
  test "$(compose port grafana 3000)" = 127.0.0.1:3000
  test "$(compose port pgadmin 5050)" = 127.0.0.1:5050
  test -z "$(compose port prometheus 9090 2>/dev/null || true)"
  for port in 6379 10001 8080 44217 44227; do
    test -z "$(compose port ray "$port" 2>/dev/null || true)"
  done
  test -z "$(compose port db 5432 2>/dev/null || true)"
  compose exec -T web cat /certs/cert.pem > "$dir/cert.pem"
  compose exec -T ray printenv RAY_AUTH_TOKEN | CERT_DIR="$dir" uv run python scripts/smoke.py > "$dir/$1"
  cat "$dir/$1"
}
compose up -d --build
check first
CERT_DIR="$dir" uv run python scripts/job_controls.py
cp "$dir/cert.pem" "$dir/first.pem"
compose down
compose up -d
check second
cmp "$dir/first.pem" "$dir/cert.pem"
cmp "$dir/first" "$dir/second"
uv run --no-project --with playwright python scripts/browser.py
compose down
