#!/usr/bin/env bash
# Two APISIX planes + real model-catalog. Only the upstream data and entitlement lookup are synthetic.
set -euo pipefail
cd "$(dirname "$0")/.."
work=$(mktemp -d /var/tmp/catalog-chain.XXXXXXXX)
name=catalog-chain-$$
cleanup() {
  for part in front inner source; do podman rm -f "$name-$part" >/dev/null 2>&1 || true; done
  rm -rf "$work"
}
trap cleanup EXIT
if [ -n "${PI_CATALOG_CLI:-}" ]; then
  # Use clean archives and their matching dependencies, never the caller's agent home.
  : "${CATALOG_CURRENT:?current companion archive}" "${CATALOG_OLD:?old companion archive}"
  for peer in "$CATALOG_CURRENT" "$CATALOG_OLD"; do
    test -d "$peer/node_modules" && test -f "$peer/index.ts" || exit 1
  done
  git show bfdb558:services/firewall/apisix/lua/model_list_intersection.lua > "$work/previous.lua"
fi
python3 - "$work" <<'PY'
from pathlib import Path
import sys, re
work = Path(sys.argv[1])
for name, plane in [('front', 'services/firewall/apisix'), ('inner', 'services/routing/apisix-models')]:
    config = Path(plane, 'config.yaml').read_text()
    ports = [9080, 9083] if name == 'front' else [9081]
    listeners = ''.join(f'    - ip: 127.0.0.1\n      port: {p}\n' for p in ports)
    config = re.sub(r'(?m)^  node_listen:\n(?:    .*\n)+', '  node_listen:\n' + listeners, config, count=1)
    (work / f'{name}.yaml').write_text(config)
    routes = Path(plane, 'apisix.yaml').read_text()
    for host in ('model-catalog', 'aisix', 'ai-sse-keepalive-ingress-relay'):
        routes = routes.replace(f'"{host}:', '"127.0.0.1:')
    (work / f'{name}-routes.yaml').write_text(routes)
def localize(source, output):
    lua = source.read_text().replace('"ai-sse-keepalive-ingress-relay"', '"127.0.0.1"').replace('"apisix-models"', '"127.0.0.1"')
    output.write_text(lua.replace('ORIGINAL_UPSTREAM_PORT = 9080', 'ORIGINAL_UPSTREAM_PORT = 9081'))
localize(Path('services/firewall/apisix/lua/model_list_intersection.lua'), work / 'model_list_intersection.lua')
if (work / 'previous.lua').exists():
    localize(work / 'previous.lua', work / 'old.lua')
PY
chmod -R a+rX "$work"
source_dir="$PWD/services/routing/model-catalog"
test -d "$source_dir/node_modules"
podman run -d --pull=never --name "$name-source" --network none -w /ci \
  -v "$source_dir:/services/routing/model-catalog:ro" -v "$PWD/ci/catalog-chain.mjs:/ci/chain.mjs:ro" \
  docker.io/library/node:24-alpine node chain.mjs serve >/dev/null
start_plane() {
  local part=$1 handler=$2
  podman run -d --pull=never --name "$name-$part" --network "container:$name-source" \
    -e APISIX_STAND_ALONE=true \
    -v "$work/$part.yaml:/usr/local/apisix/conf/config.yaml:ro" \
    -v "$work/$part-routes.yaml:/usr/local/apisix/conf/apisix.yaml:ro" \
    -v "$work/$handler.lua:/opt/apisix/custom/model_list_intersection.lua:ro" \
    docker.io/apache/apisix:3.20.0-debian >/dev/null
}
start_plane inner model_list_intersection
start_plane front model_list_intersection
podman exec "$name-source" node chain.mjs check
if [ -n "${PI_CATALOG_CLI:-}" ]; then
  blocked=0
  for mode in optimized previous; do
    if [ "$mode" = previous ]; then
      podman rm -f "$name-front" >/dev/null
      start_plane front old
      podman exec "$name-source" node chain.mjs ready
    fi
    podman run --rm --pull=never --network "container:$name-source" \
      -v "$PI_CATALOG_CLI:/usr/local/bin/pi:ro" -v "$CATALOG_CURRENT:/current:ro" -v "$CATALOG_OLD:/old:ro" \
      -v "$PWD/ci/catalog-cli.py:/probe.py:ro" docker.io/library/python:3.13-slim-bookworm python3 /probe.py "$mode" || {
        rc=$?
        # A denied legacy client retaining rows must not hide the other front's verdict.
        if [ "$rc" != 2 ]; then exit "$rc"; fi
        blocked=2
      }
  done
  exit "$blocked"
fi
