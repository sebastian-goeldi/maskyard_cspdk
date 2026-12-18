#!/bin/sh
set -eu
docker/generate-cert.sh
exec uvicorn maskyard_cspdk.web:app --host 0.0.0.0 --port 8443 \
  --ssl-keyfile "${CERT_DIR:-/certs}/key.pem" --ssl-certfile "${CERT_DIR:-/certs}/cert.pem"
