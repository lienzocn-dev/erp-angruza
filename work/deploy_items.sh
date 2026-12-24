#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-ml-click-20261224
version=lz-erp:1.1.0-ml-items-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build

docker cp "$container:/app/ml_suite/operations.py" .
docker cp "$container:/app/ml_suite/crossborder.py" .
cp "$workspace/work/product_details.py" .
python3 - <<'PY'
from pathlib import Path
p=Path('operations.py')
s=p.read_text()
a=s.index("    if op=='items':")
b=s.index("    if op=='metrics':",a)
s=s[:a]+s[b:]
a=s.index("    if site=='CBT' and (op!='metrics'")
s=s[:a]+"""    if op=='items':
        from .product_details import products
        return products(get,uid,site,params,grid)
"""+s[a:]
s=s.replace("('preview','alerts','context')","('preview','alerts','context','items')")
p.write_text(s)
p=Path('crossborder.py')
s=p.read_text()
s=s[:s.index('def products(')]+s[s.index('def campaigns('):]
s=s.replace("    if op=='items':\n        return products(get,uid,params,grid)\n",'')
p.write_text(s)
PY
printf 'FROM %s\nCOPY --chown=10001:10001 product_details.py operations.py crossborder.py /app/ml_suite/\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_details.py"
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_click.py"
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.859cAj/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.kO1IQ5/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.Mn4YCb/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.XTwBCl/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.rH1WIy/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.SS9KKU/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.unZS0G/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.FoBG19/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
