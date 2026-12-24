#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-ml-cbt-20261224
version=lz-erp:1.1.0-ml-global-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build

docker cp "$container:/app/ml_suite/operations.py" operations.py
docker cp "$container:/app/ml_suite/workspace.html" workspace.html
cp "$workspace/work/crossborder.py" .
python3 - <<'PY'
from pathlib import Path
ops=Path('operations.py')
src=ops.read_text()
anchor="    if op=='metrics' and site=='CBT':"
assert src.count(anchor)==1
ops.write_text(src.replace(anchor,"""    if site=='CBT' and (op!='metrics' or p.get('input')):
        from .crossborder import query
        return query(get,uid,op,p.get('input',''),params,grid)
"""+anchor))
file=Path('workspace.html')
html=file.read_text()
def replace(old,new):
    global html
    assert html.count(old)==1,old
    html=html.replace(old,new)
replace("const prompts={","const localPrompts={")
replace("function switchTo(key,selectedId){","""let prompts=localPrompts
function switchTo(key,selectedId){
 const globalShop=$('shop').selectedOptions[0]?.dataset.site==='CBT'
 prompts=globalShop?{...localPrompts,billing:'订单号',ads:'站点-广告主编号，留空查列表',metrics:'CBT 刊登号，留空查店铺信誉'}:localPrompts
 $('sectionTitle').textContent=$('shop').value==='*'?'全部店铺待办':actions[key]
""")
replace("$('query').type=op==='billing'?'month':'text'","$('query').type=op==='billing'&&!globalShop?'month':'text'")
replace(next(line for line in html.splitlines() if '此查询暂仅支持本土店' in line),'')
replace("function actionsFor(row,d,tr){","""function actionsFor(row,d,tr){
 if($('shop').selectedOptions[0].dataset.site==='CBT'){
  const item=op==='items', account=op==='ads'&&d.head[0]==='查询编号'
  if(item||account){
   const cell=el('td','')
   const button=el('button',item?'查看访问量':'查看活动')
   button.onclick=()=>{
    if(item){
     op='metrics'
     plans()
     $('sectionTitle').textContent=actions[op]
     for(const node of document.querySelectorAll('nav button'))node.classList.toggle('on',node.dataset.key===op)
     $('query').hidden=false
     $('query').placeholder=prompts.metrics
     $('reload').textContent='查询'
    }
    offset=0
    $('query').value=row[0]
    load()
   }
   cell.append(button)
   tr.append(cell)
  }
  return
 }
""")
replace('h.append(el("th","操作 · 模拟"))','h.append(el("th",$("shop").selectedOptions[0].dataset.site==="CBT"?"查询":"操作 · 模拟"))')
replace('<h1>美客多工作台</h1>','<h1 id="sectionTitle">美客多工作台</h1>')
file.write_text(html)
PY

cp workspace.html "$workspace/work/preview.html"
(cd "$workspace" && "/mnt/c/Program Files/nodejs/node.exe" -e "const html=require('fs').readFileSync('work/preview.html','utf8'); for(const part of html.split('<script>').slice(1)) new Function(part.split('</script>')[0])")
printf 'FROM %s\nCOPY --chown=10001:10001 crossborder.py operations.py workspace.html /app/ml_suite/\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_global.py"
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.859cAj/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.kO1IQ5/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
