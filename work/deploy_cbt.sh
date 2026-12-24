#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-ml-oauth-20261224
version=lz-erp:1.1.0-ml-cbt-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build
docker cp "$container:/app/server.py" server.py
docker cp "$container:/app/ml_suite/operations.py" operations.py
docker cp "$container:/app/ml_suite/workspace.html" workspace.html
python3 - <<'PY'
from pathlib import Path
import time, secrets, hashlib, base64, json, sqlite3
from urllib.parse import urlencode, urlsplit, parse_qs
path=Path('server.py')
src=path.read_text()
start=src.index(' # Local sellers grant')
end=src.index(" if cfg.get('pkce'",start)
src=src[:start]+" # Omit scope to request configured permissions on the seller consent screen.\n"+src[end:]
ops=Path('operations.py')
code=ops.read_text()
marker="    require(site in ('MLM','MLA')"
assert code.count(marker)==1
code=code.replace(marker,"""    if op=='metrics' and site=='CBT':
        data=get('/global/users/seller_reputation')
        require(str(data.get('user_id'))==uid and data.get('site_id')=='CBT','跨境主账号不匹配',403)
        rows=[]
        for market in data['seller_reputation']:
            reputation=market.get('seller_reputation') or {}
            trades=reputation.get('transactions') or {}
            sales=(reputation.get('metrics') or {}).get('sales') or {}
            rows.append([market['site_id'],str(market['user_id']),market.get('logistic_type'),
                         reputation.get('level_id'),trades.get('period'),trades.get('total'),
                         trades.get('completed'),trades.get('canceled'),sales.get('period'),sales.get('completed')])
        return grid('站点 卖家编号 物流 信誉 交易统计期 总交易 已完成 已取消 考核期 考核期成交',rows,
                    notice='跨境店按站点和物流模式展示。historic 表示历史累计，考核期由美客多指定。浏览量需按当地刊登查询。')
"""+marker)
ops.write_text(code)
page=Path('workspace.html')
html=page.read_text()
assert html.count("!['account','promos'].includes(op)")==1
page.write_text(html.replace("!['account','promos'].includes(op)","!['account','promos','metrics'].includes(op)"))
compile(src,'server.py','exec')
ML_REDIRECT_URI='https://example.org/callback'
ML_AUTH='https://auth.mercadolibre.com.mx/authorization'
exec(src[src.index('def ml_oauth_start_url'):src.index('def ml_store_public')])
db=sqlite3.connect(':memory:')
db.execute('create table ml_oauth_states(state text primary key,payload text,expires real)')
for mode in ('MLM','MLA','CBT'):
 for pkce in (True,False):
  url=ml_oauth_start_url(db,dict(mode=mode,client_id='12345',pkce=pkce))
  query=parse_qs(urlsplit(url).query)
  assert 'scope' not in query
  assert ('code_challenge' in query)==pkce
  assert query['redirect_uri']==[ML_REDIRECT_URI]
  assert db.execute('select count(*) from ml_oauth_states where state=?',query['state']).fetchone()[0]==1
path.write_text(src)
print('6 simulated consent URL tests passed')
PY
printf 'FROM %s\nCOPY --chown=10001:10001 server.py /app/server.py\nCOPY --chown=10001:10001 operations.py workspace.html /app/ml_suite/\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run -i --rm --network none --entrypoint python3 "$version" - <<'PY'
from ml_suite.operations import operations,Problem
def fake(path):
    assert path=='/global/users/seller_reputation'
    return dict(user_id=123,site_id='CBT',seller_reputation=[dict(user_id=234,site_id='MLM',seller_reputation=dict(transactions=dict(completed=3,canceled=0),metrics=dict(sales=dict(completed=2)))),dict(user_id=235,site_id='MLB')])
result=operations(fake,'123','CBT',{'action':'metrics'})
assert len(result['rows'])==2 and result['rows'][0][6:]==[3,0,None,2]
try: operations(fake,'999','CBT',{'action':'metrics'})
except Problem as e: assert e.status==403
else: raise AssertionError()
assert operations(lambda *args:dict(results=[],total_visits=0),'123','MLA',{'action':'metrics'})['rows']==[]
print('Metrics simulations passed')
PY
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml" -f "$root/staging/ml-cooldown-20261224.859cAj/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
