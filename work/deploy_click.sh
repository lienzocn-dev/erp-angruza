#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-ml-owner4-20261224
version=lz-erp:1.1.0-ml-click-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build

docker cp "$container:/app/ml_suite/owner_actions.py" .
docker cp "$container:/app/ml_suite/workspace.html" .
python3 - <<'PY'
from pathlib import Path
page=Path('workspace.html')
s=page.read_text()
a=s.index("    const phrase='确认提交 '")
b=s.index("    const submit=el('button','老板确认",a)
s=s[:a]+s[b:]
s=s.replace('老板确认并提交至美客多','确认提交至美客多').replace('真实操作需老板逐笔确认','真实操作核对后点击提交')
a=s.index('    submit.disabled=true\n    input.oninput')
b=s.index('    const preview=',a)
s=s[:a]+s[b:]
s=s.replace("el('p','3 分钟内输入「'+phrase+'」后逐笔提交'),input,submit","el('p','请核对以上内容，3 分钟内点击提交。'),submit")
s=s.replace('||input.value!==phrase','||submit.disabled').replace('input.disabled=submit.disabled=close.disabled=true','submit.disabled=close.disabled=true').replace('confirm:phrase',"confirm:'submit'")
assert 'phrase' not in s and '确认提交至美客多' in s and "confirm:'submit'" in s
page.write_text(s)
backend=Path('owner_actions.py')
src=backend.read_text()
old="require(p.get('confirm')=='确认提交 '+target,'请输入确认文字')"
assert src.count(old)==1
backend.write_text(src.replace(old,"require(p.get('confirm')=='submit','请核对后点击提交')"))
PY
cp workspace.html "$workspace/work/preview.html"
(cd "$workspace" && "/mnt/c/Program Files/nodejs/node.exe" -e "const html=require('fs').readFileSync('work/preview.html','utf8'); for(const part of html.split('<script>').slice(1)) new Function(part.split('</script>')[0])")
printf 'FROM %s\nCOPY --chown=10001:10001 owner_actions.py workspace.html /app/ml_suite/\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_global.py"
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_click.py"
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.859cAj/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.kO1IQ5/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.Mn4YCb/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.XTwBCl/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.rH1WIy/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.SS9KKU/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.unZS0G/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
