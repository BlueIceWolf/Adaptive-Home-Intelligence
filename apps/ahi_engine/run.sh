#!/bin/sh
set -eu

export AHI_HOST=0.0.0.0
export AHI_PORT="$(python3 -c 'import json; print(json.load(open("/data/options.json"))["port"])')"
export AHI_PAIRING_ENABLED="$(python3 -c 'import json; print("true" if json.load(open("/data/options.json")).get("pairing_enabled", False) else "false")')"
export AHI_PAIRING_CODE="$(python3 -c 'import json; print(json.load(open("/data/options.json")).get("pairing_code", ""))')"
export AHI_DATA_DIR=/data

DISCOVERY_UUID=""
if [ -n "${SUPERVISOR_TOKEN:-}" ] || [ -n "${HASSIO_TOKEN:-}" ]; then
  DISCOVERY_UUID="$(python3 - <<'PY'
import json
import os
import sys
from pathlib import Path
from urllib.error import URLError
from urllib.request import Request, urlopen

token = os.getenv("SUPERVISOR_TOKEN") or os.getenv("HASSIO_TOKEN")
engine_id = "unknown"
identity = Path("/data/engine_identity.json")
if identity.exists():
    data = json.loads(identity.read_text(encoding="utf-8"))
    if isinstance(data, dict):
        engine_id = str(data.get("engine_id", "unknown"))
payload = json.dumps({
    "service": "adaptive_home_intelligence",
    "config": {"host": "ahi-engine", "port": 8443, "engine_id": engine_id},
}).encode("utf-8")
request = Request(
    "http://supervisor/discovery",
    data=payload,
    headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
    method="POST",
)
try:
    with urlopen(request, timeout=5) as response:
        print(json.load(response).get("uuid", ""))
except (OSError, ValueError, URLError):
    print("Supervisor discovery registration failed", file=sys.stderr)
    print("")
PY
)"
fi

cleanup() {
  trap - EXIT TERM INT
  if [ -n "${ENGINE_PID:-}" ]; then
    kill -TERM "$ENGINE_PID" 2>/dev/null || true
    wait "$ENGINE_PID" 2>/dev/null || true
  fi
  if [ -n "$DISCOVERY_UUID" ]; then
    DISCOVERY_UUID="$DISCOVERY_UUID" python3 - <<'PY'
import os
from urllib.request import Request, urlopen

token = os.getenv("SUPERVISOR_TOKEN") or os.getenv("HASSIO_TOKEN")
uuid = os.getenv("DISCOVERY_UUID")
if token and uuid:
    request = Request(
        f"http://supervisor/discovery/{uuid}",
        headers={"Authorization": f"Bearer {token}", "Content-Type": "application/json"},
        method="DELETE",
    )
    try:
        urlopen(request, timeout=5).close()
    except (OSError, URLError):
        print("Supervisor discovery cleanup failed", file=sys.stderr)
PY
  fi
}
trap cleanup EXIT TERM INT

python3 -m engine &
ENGINE_PID=$!
wait "$ENGINE_PID"
