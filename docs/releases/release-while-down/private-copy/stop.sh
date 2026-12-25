#!/usr/bin/env bash
# Remove the private copies that start.sh started, with their keys. Nothing else.
#
#   stop.sh          all of them
#   stop.sh COPY     this one
set -euo pipefail

docker ps --all --quiet --filter label=beara-private-copy ${1:+--filter "name=^$1\$"} | while read -r copy; do
  keys=$(docker inspect --format '{{index .Config.Labels "beara-private-copy"}}' "$copy")
  docker rm --force --volumes "$copy" >/dev/null
  case $keys in */beara-copy-??????) rm -rf "$keys" ;; esac
  echo "Removed $(basename "$keys")"
done
