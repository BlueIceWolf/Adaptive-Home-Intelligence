#!/bin/sh
set -eu

data_directory="${AHI_DATA_DIR:-/data}"
case "$data_directory" in
  /*) ;;
  *) echo "AHI_DATA_DIR must be an absolute path" >&2; exit 1 ;;
esac

if [ "$(id -u)" -eq 0 ]; then
  install -d -o ahi -g ahi -m 0700 "$data_directory"
  exec setpriv --reuid=10001 --regid=10001 --init-groups python3 -m engine
fi

exec python3 -m engine
