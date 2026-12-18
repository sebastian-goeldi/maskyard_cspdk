#!/bin/sh
set -eu
dir=${CERT_DIR:-/certs}
umask 077
mkdir -p "$dir"
if [ ! -s "$dir/key.pem" ] || ! openssl x509 -in "$dir/cert.pem" -checkend 86400 -noout >/dev/null 2>&1; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 365 -subj /CN=localhost \
    -addext "subjectAltName=DNS:localhost,IP:127.0.0.1" \
    -keyout "$dir/key.pem" -out "$dir/cert.pem"
fi
