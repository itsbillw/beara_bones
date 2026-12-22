#!/usr/bin/env bash
# Try Dagster on this machine, on a copy of the football warehouse, and print what it costs.
# It changes nothing outside its own folder: no service, database, store or API is used.
#   bash dagster_trial/run.sh [the live checkout, default ~/website/beara_bones]
set -euo pipefail
cd "$(dirname "$0")/.."
live="${1:-$HOME/website/beara_bones}"
source_db="$live/data/football/football.duckdb"
[ -f "$source_db" ] || { echo "No warehouse at $source_db"; exit 1; }
free_mb="$(df --output=avail -m . | tail -1 | tr -d ' ')"
[ "$free_mb" -gt 4000 ] || { echo "Only ${free_mb} MB of disk free; the trial wants 4000"; exit 1; }
memory_mb="$(awk '/MemAvailable/ {print int($2 / 1024)}' /proc/meminfo)"
[ "$memory_mb" -gt 2000 ] || { echo "Only ${memory_mb} MB of memory free; the trial needs up to 1300, so it might slow the live site"; exit 1; }
unset VIRTUAL_ENV
echo "1/4 Installing (a few minutes the first time)"
began=$SECONDS
uv sync --quiet --locked --no-dev
echo "    took $((SECONDS - began)) s; the environment is $(du -sm .venv | cut -f1) MB, against $(du -sm "$live/.venv" 2>/dev/null | cut -f1 || echo '?') MB for today's"
echo "2/4 Copying the warehouse"
# Two copies, each named as the original: the views inside it use the name.
rm -rf ./trial-data
mkdir -p trial-data/direct trial-data/dagster
# The pipeline's own lock, so that no refresh writes to the file while it is copied.
flock --nonblock "$live/data/football/.refresh.lock" cp "$source_db" trial-data/direct/football.duckdb \
  || { echo "A refresh is running. Try again when it has finished."; exit 1; }
cp trial-data/direct/football.duckdb trial-data/dagster/football.duckdb
exec .venv/bin/python dagster_trial/measure.py
