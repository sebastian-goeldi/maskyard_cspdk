#!/bin/sh
set -eu
: "${RAY_AUTH_TOKEN:?Set RAY_AUTH_TOKEN before starting Ray}"
exec ray start --head --port=6379 --metrics-export-port=8080 \
  --include-dashboard=true --dashboard-host=0.0.0.0 --dashboard-port=8265 \
  --num-cpus="${RAY_CPUS:-4}" --object-store-memory="${OBJECT_STORE_BYTES:-536870912}" --block
