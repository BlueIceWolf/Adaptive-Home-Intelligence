#!/bin/sh
set -eu

if [ "$(id -u)" -eq 0 ]; then
  install -d -o ahi -g ahi -m 0700 /data
  exec setpriv --reuid=10001 --regid=10001 --init-groups python3 -m engine
fi

exec python3 -m engine
