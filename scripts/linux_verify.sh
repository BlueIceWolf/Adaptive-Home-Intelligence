#!/usr/bin/env bash
set -Eeuo pipefail

cd "$(dirname "$0")/.."
python="${PYTHON:-python3.14}"
"$python" -c 'import sys; assert sys.platform == "linux"; assert sys.version_info[:2] == (3, 14) and sys.version_info >= (3, 14, 2), sys.version'
command -v openssl >/dev/null
"$python" -m venv .venv-linux
source .venv-linux/bin/activate
python -m pip install --disable-pip-version-check -r requirements-dev.txt
python -m pip check
python scripts/verify.py

if [[ $# -gt 0 ]]; then
  bash scripts/container_smoke.sh "$1"
fi
