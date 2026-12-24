#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-mlo-20261223T185523Z
version=lz-erp:1.1.0-mlo-cooldown-fix-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir -p build/ml_suite
docker cp "$container:/app/ml_suite/safety.py" build/ml_suite/safety.py
cd build
git apply --check "$workspace/outputs/mercadolibre-cooldown.patch"
git apply "$workspace/outputs/mercadolibre-cooldown.patch"
printf 'FROM %s\nCOPY --chown=10001:10001 ml_suite/safety.py /app/ml_suite/safety.py\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run --rm --network none --entrypoint python3 "$version" -c 'from ml_suite.safety import Reads; assert Reads().counts["limited"] == 0'
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
