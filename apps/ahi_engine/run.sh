#!/bin/sh
set -eu

export AHI_HOST=0.0.0.0
export AHI_PORT="$(python3 -c 'import json; print(json.load(open("/data/options.json"))["port"])')"
export AHI_PAIRING_ENABLED="$(python3 -c 'import json; print("true" if json.load(open("/data/options.json")).get("pairing_enabled", False) else "false")')"
export AHI_DATA_DIR=/data

exec python3 -m engine
