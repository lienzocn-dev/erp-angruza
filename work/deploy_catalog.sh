#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-ml-status-20261224
version=lz-erp:1.1.0-ml-catalog-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build

docker cp "$container:/app/ml_suite/workspace.html" .
cmp workspace.html "$workspace/work/status_check.html"
for file in operations.py owner_actions.py; do docker cp "$container:/app/ml_suite/$file" .; done
cmp operations.py "$workspace/work/current_ops.py"
cmp owner_actions.py "$workspace/work/current_owner.py"
cp "$workspace/work/"{catalog.js,catalog.css,catalog_edit.py,variants.part} .
python3 "$workspace/work/integrate.py"
cp workspace.html "$workspace/work/catalog_check.html"
(cd "$workspace/work" && "/mnt/c/Program Files/nodejs/node.exe" -e "const html=require('fs').readFileSync('catalog_check.html','utf8'); for(const part of html.split('<script>').slice(1)) new Function(part.split('</script>')[0])" && "/mnt/c/Program Files/nodejs/node.exe" catalog_test.cjs)
printf 'FROM %s\nCOPY --chown=10001:10001 workspace.html operations.py catalog_edit.py owner_actions.py /app/ml_suite/\n' "$base" > Dockerfile
docker build --quiet --network none --pull=false --tag "$version" .
docker run --rm --network none --entrypoint python3 "$version" -c 'compile(open("server.py").read(),"server.py","exec")'
for suite in test_catalog test_listing test_pages test_images test_click; do docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/$suite.py"; done
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.859cAj/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.kO1IQ5/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.Mn4YCb/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.XTwBCl/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.rH1WIy/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.SS9KKU/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.unZS0G/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.FoBG19/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.qdbYe3/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.LXYG45/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.lnoywK/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.rjkESu/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.opIc5k/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
