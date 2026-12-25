#!/usr/bin/env bash
# Remove what start.sh made. Nothing else.
#
#   stop.sh          every private copy with its key, and the image they are made from
#   stop.sh COPY     this copy with its key. The image stays, for the next one
#
# Docker keeps the steps of the build for a quicker start next time. `docker builder prune` removes them,
# but those of every other project too.
set -euo pipefail

copies=$(docker ps --all --filter label=beara-private-copy --format '{{.Names}}')
case $# in
  0) ;;
  1)
    if [ -z "$1" ] || ! grep --quiet --line-regexp --fixed-strings -- "$1" <<<"$copies"; then
      there=${copies//$'\n'/, }
      echo "There is no copy called \"$1\". There is: ${there:-none}" >&2
      exit 1
    fi
    copies=$1
    ;;
  *) sed -n '2,8s/^# \{0,1\}//p' "$0" && exit 2 ;;
esac

for copy in $copies; do
  keys=$(docker inspect --format '{{index .Config.Labels "beara-private-copy"}}' "$copy")
  docker rm --force --volumes "$copy" >/dev/null
  case $keys in */beara-copy-??????) rm -rf "$keys" ;; esac
  echo "Removed $copy"
done

if [ $# = 0 ]; then
  # By its label too: an older build loses its name to the next one.
  images=$({
    docker images --quiet --no-trunc beara-private-copy
    docker images --all --quiet --no-trunc --filter label=beara-private-copy-image
  } | sort --unique)
  for image in $images; do
    docker image rm --force "$image" >/dev/null
    echo "Removed the image ${image:7:12}"
  done
fi
