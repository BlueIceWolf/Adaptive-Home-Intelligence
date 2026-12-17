#!/usr/bin/env bash
set -Eeuo pipefail

image="${1:?Usage: container_smoke.sh IMAGE}"
name="ahi-smoke-$$"
volume="${name}-data"
temporary_directory="$(mktemp -d)"

cleanup() {
  result=$?
  if [ "$result" -ne 0 ] && docker inspect "$name" >/dev/null 2>&1; then
    docker logs "$name" >&2 || true
  fi
  docker rm -f "$name" >/dev/null 2>&1 || true
  docker volume rm "$volume" >/dev/null 2>&1 || true
  rm -rf "$temporary_directory"
  exit "$result"
}
trap cleanup EXIT

docker volume create "$volume" >/dev/null
docker run --detach \
  --name "$name" \
  --volume "$volume:/data" \
  --publish 127.0.0.1::8443 \
  "$image" >/dev/null

binding="$(docker port "$name" 8443/tcp | head -n 1)"
port="${binding##*:}"
url="https://127.0.0.1:${port}"

for _ in $(seq 1 30); do
  if docker exec "$name" test -s /data/certificates/server.crt 2>/dev/null; then
    break
  fi
  sleep 1
done
docker cp "$name:/data/certificates/server.crt" "$temporary_directory/server.crt"

ready=false
for _ in $(seq 1 30); do
  if curl --silent --fail --cacert "$temporary_directory/server.crt" \
    "$url/health" >"$temporary_directory/health.json"; then
    ready=true
    break
  fi
  sleep 1
done
if [ "$ready" != true ]; then
  echo "Engine health endpoint did not become ready" >&2
  exit 1
fi

python - "$temporary_directory/health.json" <<'PY'
import json
import sys

with open(sys.argv[1], encoding="utf-8") as handle:
    health = json.load(handle)
assert health["status"] == "ok"
assert health["protocol"] == {"major": 1, "minor": 0}
assert isinstance(health["engine_id"], str) and health["engine_id"]
PY

docker exec "$name" python3 -m engine.healthcheck
test "$(docker image inspect --format '{{index .Config.Labels "io.hass.type"}}' "$image")" = "app"
case "$(docker image inspect --format '{{.Architecture}}' "$image")" in
  amd64) expected_arch=amd64 ;;
  arm64) expected_arch=aarch64 ;;
  *) echo "Unsupported image architecture" >&2; exit 1 ;;
esac
test "$(docker image inspect --format '{{index .Config.Labels "io.hass.arch"}}' "$image")" = "$expected_arch"

docker exec --user 10001 "$name" sh -c \
  'test "$(id -u)" -eq 10001 && test -w /data && touch /data/.smoke-write && rm /data/.smoke-write'
test "$(docker exec "$name" awk '/^Uid:/ {print $2}' /proc/1/status)" = "10001"
docker exec "$name" sh -c 'tr "\000" " " < /proc/1/cmdline' | grep -q 'python3 -m engine'
test "$(docker exec "$name" stat -c '%a' /data)" = "700"
test "$(docker exec "$name" stat -c '%a' /data/engine_identity.json)" = "600"
test "$(docker exec "$name" stat -c '%a' /data/certificates/server.key)" = "600"

tls_result="$(openssl s_client \
  -connect "127.0.0.1:${port}" \
  -tls1_3 \
  -CAfile "$temporary_directory/server.crt" \
  -verify_return_error \
  -brief </dev/null 2>&1)"
grep -q "Protocol version: TLSv1.3" <<<"$tls_result"

unauthorized_status="$(curl --silent --output /dev/null --write-out '%{http_code}' \
  --cacert "$temporary_directory/server.crt" "$url/protocol")"
test "$unauthorized_status" = "401"
docker logs "$name" >"$temporary_directory/container.log" 2>&1
if grep -Eiq 'access_key|x-ahi-access-key|pairing_code' \
  "$temporary_directory/container.log"; then
  echo "Container logs contain credential-related output" >&2
  exit 1
fi

engine_id="$(python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["engine_id"])' \
  "$temporary_directory/health.json")"
certificate_digest="$(sha256sum "$temporary_directory/server.crt" | cut -d ' ' -f 1)"
docker stop --time 10 "$name" >/dev/null
test "$(docker inspect --format '{{.State.ExitCode}}' "$name")" = "0"
docker start "$name" >/dev/null

# Docker may allocate another ephemeral host port when restarting the container.
binding="$(docker port "$name" 8443/tcp | head -n 1)"
port="${binding##*:}"
url="https://127.0.0.1:${port}"
ready=false
for _ in $(seq 1 30); do
  if curl --silent --fail --cacert "$temporary_directory/server.crt" \
    "$url/health" >"$temporary_directory/restarted-health.json"; then
    ready=true
    break
  fi
  sleep 1
done
if [ "$ready" != true ]; then
  echo "Restarted Engine health endpoint did not become ready" >&2
  exit 1
fi

test "$(python -c 'import json,sys; print(json.load(open(sys.argv[1], encoding="utf-8"))["engine_id"])' \
  "$temporary_directory/restarted-health.json")" = "$engine_id"
docker cp "$name:/data/certificates/server.crt" "$temporary_directory/restarted-server.crt"
test "$(sha256sum "$temporary_directory/restarted-server.crt" | cut -d ' ' -f 1)" = "$certificate_digest"

bash scripts/app_options_smoke.sh "$image"

echo "Container smoke test passed for $image"
