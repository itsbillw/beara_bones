#!/usr/bin/env bash
# Run a command with a throwaway Garage (the S3 store production uses) in Docker, its address, keys
# and container in TEST_STORE_*. The container is removed afterwards, and everything in it.
set -euo pipefail

image=dxflrs/garage:v2.6.0
cd "$(dirname "$0")/.."

key="GK$(openssl rand -hex 12)"
secret="$(openssl rand -hex 32)"
rpc_secret="$(openssl rand -hex 32)"
container="beara-garage-$$-$RANDOM"
trap 'docker rm --force "$container" >/dev/null 2>&1 || true' EXIT

did_not_start() {
  docker logs "$container" >&2 || true
  echo "Garage did not start" >&2
  exit 1
}

GARAGE_DEFAULT_ACCESS_KEY="$key" GARAGE_DEFAULT_SECRET_KEY="$secret" GARAGE_RPC_SECRET="$rpc_secret" \
  docker run --detach --name "$container" --publish 127.0.0.1::3900 \
  --env GARAGE_DEFAULT_ACCESS_KEY --env GARAGE_DEFAULT_SECRET_KEY --env GARAGE_RPC_SECRET \
  --volume "$PWD/tests/garage.toml:/etc/garage.toml:ro" \
  "$image" /garage server --single-node --default-access-key >/dev/null

address="$(docker port "$container" 3900/tcp | head -n 1)" || did_not_start
for attempt in $(seq 1 30); do
  # Any answer will do: an unsigned request is refused, but by a store that is up.
  curl --silent --max-time 2 --output /dev/null --noproxy '*' "http://$address/" && break
  if [ "$attempt" = 30 ]; then did_not_start; fi
  sleep 0.5
done

export TEST_STORE_ENDPOINT="http://$address" TEST_STORE_ACCESS_KEY="$key" TEST_STORE_SECRET_KEY="$secret"
# Its own, so that a command which pauses or stops the store can't pick another one.
export TEST_STORE_CONTAINER="$container"
"$@"
