#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-ml-owner2-20261224
version=lz-erp:1.1.0-ml-owner3-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build

source=$(docker create --network none lz-erp:1.1.0-ml-global-20261224)
trap 'docker rm "$source" >/dev/null' EXIT
docker cp "$source:/app/ml_suite/operations.py" operations.py
docker cp "$source:/app/ml_suite/workspace.html" workspace.html
docker cp "$source:/app/ml_suite/communication.py" communication.py
docker rm "$source" >/dev/null
trap - EXIT
docker cp "$container:/app/server.py" server.py
cp "$workspace/work/owner_actions.py" .
cp "$workspace/work/owner.js" .
python3 - <<'PY'
from pathlib import Path
def edit(name, changes):
    path=Path(name)
    src=path.read_text()
    for old,new in changes:
        assert src.count(old)==1,old
        src=src.replace(old,new)
    path.write_text(src)

edit('communication.py',[
 ('"""ERP owner workspace. All production transport calls are GET only."""','"""Read transport and reply validation."""'),
 ('def question(q,seller):','''def question(q,seller):
    require(isinstance(q,dict) and q.get('id') and q.get('status'),'平台问题缺少编号或状态',424)
    answer=q.get('answer')
    if isinstance(answer,dict):
        answer=answer.get('text') or answer.get('text_translated')
    require(answer is None or isinstance(answer,str),'平台回答格式异常',424)'''),
 ("text=q.get('text') or '',date=", "text=q.get('text') or q.get('text_translated') or '',date="),
 ("answer=(q.get('answer') or {}).get('text',''),","answer=answer or '',"),
 ("""        rows=[question(q,uid) for q in data['questions']]
        return page(rows,rows and offset+len(rows)<int(data.get('total',data.get('paging',{}).get('total',0))))""","""        if cbt and isinstance(data,list):
            data={'questions':data}
        require(isinstance(data,dict),'问题列表格式异常',424)
        paging=data.get('paging') or {}
        total=data.get('total')
        if total is None:
            total=paging.get('total')
        entries=data.get('questions',data.get('results') if cbt else None)
        if entries is None and str(total)=='0':
            entries=[]
        require(isinstance(entries,list),'平台未返回问题列表，请核对跨境账号及接口版本',424)
        rows=[question(q,uid) for q in entries]
        more=len(rows)==20 if total is None else bool(rows) and offset+len(rows)<int(total)
        return page(rows,more)""")])
edit('server.py',[("need(0<int(self.headers.get('Content-Length','0'))<=16384,'请求过大',413)",'''limit=1360000 if self.headers.get('X-ERP-Invoice')=='pdf' else 16384
     need(0<int(self.headers.get('Content-Length','0'))<=limit,'请求过大',413)''')])
edit('operations.py',[
 ("all(isinstance(v,str) and len(v)<=3000 for v in p.values())","all(isinstance(v,str) and len(v)<=(1333336 if k=='pdf' and p.get('kind')=='invoice' and p.get('action') in ('review_live','commit_live') else 3000) for k,v in p.items())"),
 ("        a=stores[uid]",'''        a=stores[uid]
        if p.get('action')=='live_history':
            from .owner_actions import history
            return history(db,uid)'''),
 ("        if p.get('action')=='alerts' and make is reader:", """        if p.get('action') in ('review_live','commit_live'):
            from .owner_actions import process
            require(make is reader,'此环境禁止提交',403)
            return process(dbopen,str(user['id']),a,p,collect)
        if p.get('action')=='alerts' and make is reader:""")])
edit('workspace.html',[
 ("let res=await fetch('/api/ml/workbench',{signal:AbortSignal.timeout(60000),method:'POST',headers:{'Content-Type':'application/json'}","let res=await fetch('/api/ml/workbench',{signal:AbortSignal.timeout(60000),method:'POST',headers:{'Content-Type':'application/json',...(params.kind==='invoice'?{'X-ERP-Invoice':'pdf'}:{})}"),
 (" const all=$('shop').value==='*'",''' localControls(key)
 $('newGlobal')?.remove()
 if(globalShop&&key==='items'){
  const create=ownerButton('新建跨境刊登','publish','CBT',[
   ['market','站点代码（例如 MLM）'],['category','CBT 类目编号'],['title','新品标题'],
   ['listing','刊登类型 gold_special 或 gold_pro'],['quantity','库存'],['value','价格 USD'],
   ['pictures','美客多图片编号（逗号分隔）'],['attributes','类目属性 JSON，例如 {"SELLER_SKU":"SKU01"}']])
  create.id='newGlobal'
  $('reload').after(create)
 }
 const all=$('shop').value==='*' '''),
 ('function actionsFor(row,d,tr){',Path('owner.js').read_text()+'\nfunction actionsFor(row,d,tr){'),
 ('actionsFor(row,d,r);t.append(r)','actionsFor(row,d,r);addOwnerActions(row,d,r);t.append(r)'),
 ('$("shop").selectedOptions[0].dataset.site==="CBT"?"查询":"操作 · 模拟"','"操作 · 真实提交需逐笔核对"'),
 ("out.append(document.createElement('br'),send)","out.append(document.createElement('br'),send,ownerButton('回复',kind,id,[],{last:String(d.rows.at(-1).id),text:v.text}))"),
 ("const add=(label,fn)=>{let btn=el('button',label);","const add=(label,fn)=>{let btn=el('button',label==='活动商品'?label:'模拟 · '+label);"),
 ("按需读取 · 不自动发送消息或修改店铺","真实操作需老板逐笔确认 · 模拟操作不提交平台")])
PY

cp workspace.html "$workspace/work/preview.html"
(cd "$workspace" && "/mnt/c/Program Files/nodejs/node.exe" -e "const html=require('fs').readFileSync('work/preview.html','utf8'); for(const part of html.split('<script>').slice(1)) new Function(part.split('</script>')[0])")
printf 'FROM %s\nCOPY --chown=10001:10001 server.py /app/server.py\nCOPY --chown=10001:10001 owner_actions.py communication.py operations.py workspace.html /app/ml_suite/\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_global.py"
docker run -i --rm --network none --entrypoint python3 "$version" - < "$workspace/work/test_owner.py"
docker run --rm --network none --entrypoint python3 "$version" -c 'compile(open("server.py").read(),"server.py","exec")'
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.859cAj/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.kO1IQ5/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.Mn4YCb/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.XTwBCl/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.rH1WIy/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
