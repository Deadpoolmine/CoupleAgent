#!/bin/bash
set -euo pipefail
repo=$(cd "$(dirname "$0")/../.." && pwd)
target=${PI_HOME:-$HOME/shiguang}
mkdir -p "$target"
cd "$target"
if [[ -e compose.yaml || -e state || -e keys || -e app ]]; then
  echo "Existing device directory. Choose an empty PI_HOME." >&2
  exit 1
fi
if [[ -n "$(ls -A)" ]]; then
  echo "Please choose an empty PI_HOME." >&2
  exit 1
fi
umask 077
mkdir state keys app app/web
cp "$repo"/deploy/pi/{compose.yaml,Dockerfile} "$repo/requirements-web.txt" .
printf 'PI_PORT=%s\nPI_BIND=%s\n' "${PI_PORT:-8766}" "${PI_BIND:-0.0.0.0}" >.env
printf 'PI_UID=%s\nPI_GID=%s\n' "$(id -u)" "$(id -g)" >>.env
printf '*\n!requirements-web.txt\n!Dockerfile\n' >.dockerignore
openssl rand -hex 10 >keys/admin
openssl rand -hex 10 >keys/hotspot
san="DNS:$(hostname).local,IP:10.42.0.1,IP:127.0.0.1"
for addr in $(ip -4 -o addr show scope global | awk '$2=="wlan0" || $2=="eth0" {split($4,a,"/");print a[1]}'); do
  san="$san,IP:$addr"
done
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:prime256v1 -nodes -days 365 \
  -keyout keys/tls.key -out keys/tls.crt -subj "/CN=$(hostname).local" -addext "subjectAltName=$san"
cp -R "$repo/couple" "$repo/plugins" app/
cp "$repo"/deploy/pi/{serve.py,check.py} app/
(cd "$repo/web" && npm ci --no-audit --no-fund && npm run build)
cp -R "$repo"/web/{dist,decode.cjs} app/web/
mkdir app/web/node_modules
cp -R "$repo/web/node_modules/silk-wasm" app/web/node_modules/
if [[ -n "${PI_PYTHON_HOME:-}" ]]; then
  test -x "$PI_PYTHON_HOME/pyenv/bin/python" || test -L "$PI_PYTHON_HOME/pyenv/bin/python"
  docker image inspect shiguang:pi-runtime >/dev/null
  cat >compose.override.yaml <<EOF
services:
  journal:
    image: shiguang:pi-runtime
    volumes:
      - "$PI_PYTHON_HOME/python:/build/python:ro"
      - "$PI_PYTHON_HOME/pyenv:/build/pyenv:ro"
EOF
else
  docker compose build
fi
docker compose run --rm -T journal python -m couple.plugin
docker compose up -d --wait --wait-timeout 180
docker compose exec -T journal python check.py --pdf
echo "https://$(hostname).local:${PI_PORT:-8766}/   shiguang   $PWD/keys/admin"
