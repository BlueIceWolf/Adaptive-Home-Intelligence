#!/usr/bin/env bash
set -Eeuo pipefail

image="${1:?Usage: app_options_smoke.sh IMAGE}"
name="ahi-app-options-$$"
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
for attempt in 1 2; do
  # Supervisor recreates its private root-owned options before an App starts.
  docker run --rm --volume "$volume:/data" --entrypoint /bin/sh "$image" -c '
    printf "%s" "{\"pairing_enabled\":false,\"pairing_code\":\"\"}" > /data/options.json
    chown 0:0 /data/options.json
    chmod 0600 /data/options.json
  '
  if [ "$attempt" -eq 1 ]; then
    docker run --detach --name "$name" --volume "$volume:/data" \
      --env SUPERVISOR_TOKEN=smoke-supervisor-token \
      --add-host supervisor:127.0.0.1 --publish 127.0.0.1::8443 "$image" >/dev/null
  else
    docker start "$name" >/dev/null
  fi

  binding="$(docker port "$name" 8443/tcp | head -n 1)"
  url="https://127.0.0.1:${binding##*:}"
  ready=false
  for _ in $(seq 1 30); do
    if docker cp "$name:/data/certificates/server.crt" \
      "$temporary_directory/server.crt" >/dev/null 2>&1 && \
      curl --silent --fail --cacert "$temporary_directory/server.crt" \
        "$url/health" > "$temporary_directory/health.json"; then
      ready=true
      break
    fi
    sleep 1
  done
  test "$ready" = true
  docker exec "$name" python3 -m engine.healthcheck
  test "$(docker exec "$name" awk '/^Uid:/ {print $2}' /proc/1/status)" = "10001"
  test "$(docker exec "$name" stat -c '%u:%g:%a' /data/options.json)" = "0:10001:640"
  docker exec --user 10001 "$name" test -r /data/options.json
  docker exec --user 65534 "$name" sh -c 'test ! -r /data/options.json'
  docker logs "$name" > "$temporary_directory/app.log" 2>&1
  if grep -Fq 'smoke-supervisor-token' "$temporary_directory/app.log"; then
    echo "App logs exposed the Supervisor token" >&2
    exit 1
  fi
  docker stop --time 30 "$name" >/dev/null
  test "$(docker inspect --format '{{.State.ExitCode}}' "$name")" = "0"
done

# A replaced options symlink must not cause privileged changes to its target.
docker run --rm --env SUPERVISOR_TOKEN=smoke-supervisor-token \
  --entrypoint /bin/sh "$image" -c '
    set -eu
    printf protected > /data/protected
    chmod 0600 /data/protected
    ln -s /data/protected /data/options.json
    result=0
    timeout 5 /usr/local/bin/ahi-entrypoint || result=$?
    test "$result" -eq 1
    test "$(stat -c "%u:%g:%a" /data/protected)" = "0:0:600"
  '

echo "App options permissions smoke test passed for $image"
