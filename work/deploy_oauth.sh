#!/bin/bash
set -euo pipefail
workspace=$1
container=lz-erp-v1-web-1
base=lz-erp:1.1.0-mlo-cooldown-fix-20261224
version=lz-erp:1.1.0-ml-oauth-20261224
root=/root/.local/share/lz-erp
release=$root/releases/1.1.0
stage=$(mktemp -d "$root/staging/ml-cooldown-20261224.XXXXXX")
chmod 700 "$stage"
cd "$stage"
mkdir build
cd build
docker cp "$container:/app/server.py" server.py
python3 - <<'PY'
from pathlib import Path
import ast, time, secrets, hashlib, base64, json, sqlite3
from urllib.parse import urlencode, urlsplit, parse_qs
path=Path('server.py')
src=path.read_text()
start=src.index(",'scope':' '.join((",src.index('def ml_oauth_start_url'))
end=src.index(" if cfg.get('pkce'",start)
src=src[:start]+"""}
 # Local sellers grant the configured app permissions on the consent screen.
 if cfg.get('mode')=='CBT':
  params['scope']=' '.join((
   'offline_access','read','urn:ml:mktp:orders-shipments:/read-write',
   'urn:ml:mktp:publish-sync:/read-write','urn:ml:mktp:metrics:/read-only'))
"""+src[end:]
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
  assert ('scope' in query)==(mode=='CBT')
  assert ('code_challenge' in query)==pkce
  assert query['redirect_uri']==[ML_REDIRECT_URI]
  assert db.execute('select count(*) from ml_oauth_states where state=?',query['state']).fetchone()[0]==1
path.write_text(src)
print('6 simulated consent URL tests passed')
PY
printf 'FROM %s\nCOPY --chown=10001:10001 server.py /app/server.py\n' "$base" > Dockerfile
docker build --network none --pull=false --tag "$version" .
docker run --rm --network none --entrypoint python3 "$version" -c 'from ml_suite.safety import Reads; assert Reads().counts["limited"] == 0'
cd "$release"
compose=(docker compose --env-file "$root/config.env" --env-file "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/env.gate-b" -p lz-erp-v1 -f "$release/compose.yaml" -f "$root/remote.yaml" -f "$root/staging/freight-merge/mail-inbox-cd961d-activation/gate-b-20261222T1005Z/private/compose.gate-b-gmail-only.yaml" -f "$root/staging/mlo-20261223T185523Z/compose.mlo-web.yaml" -f "$root/staging/ml-cooldown-20261224.UWLHmn/compose.cooldown-web.yaml")
override="$stage/compose.cooldown-web.yaml"
printf 'services:\n  web:\n    image: %s\n' "$version" > "$override"
test "$(docker inspect -f '{{.Config.Image}}' "$container")" = "$base"
if "${compose[@]}" -f "$override" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web && test "$(docker inspect -f '{{.Config.Image}} {{.State.Health.Status}}' "$container")" = "$version healthy"; then
  printf 'ACTIVE_OVERRIDE=%s\n' "$override"
else
  "${compose[@]}" up -d --no-deps --no-build --pull never --wait --wait-timeout 90 web
  exit 1
fi
