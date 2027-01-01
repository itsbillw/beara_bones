#!/usr/bin/env bash
# Check the pages against their speed budgets (lighthouserc.cjs) on a copy of the site served as in
# production: hashed files, compression, Granian. It has its own database, holding the demo league
# and the made-up About me page, which is dropped afterwards. The reports stay in .lighthouseci/.
set -euo pipefail
cd "$(dirname "$0")/.."

tmp="$(mktemp -d)"
export LIGHTHOUSE_TMP="$tmp" DJANGO_SETTINGS_MODULE=beara_bones.settings.lighthouse
export FOOTBALL_DUCKDB_PATH="$tmp/football.duckdb" PIPELINE_LOCK_FILE="$tmp/refresh.lock"
# No object store: the site draws its own crests. Set but empty, so that .env's isn't used.
export S3_ENDPOINT=""
manage() { uv run --quiet python beara_bones/manage.py "$@"; }

# CREATE or DROP this run's database (DROP if it is there), over a connection to the usual one.
database() {
  LIGHTHOUSE_DB="$name" uv run --quiet python - "$1" <<'PY'
import os
import sys

import django

sys.path.insert(0, "beara_bones")
django.setup()
from django.db import connection
from psycopg import sql

with connection.cursor() as cursor:
    cursor.execute(sql.SQL({"CREATE": "CREATE DATABASE {}", "DROP": "DROP DATABASE IF EXISTS {}"}[sys.argv[1]]).format(sql.Identifier(os.environ["LIGHTHOUSE_DB"])))
PY
}

name="beara_lighthouse_$$"
server=""
created=""
finish() {
  trap "" INT TERM HUP # a second Ctrl-C mustn't stop the tidying up
  if [ -n "$server" ]; then kill "$server" 2>/dev/null && wait "$server" 2>/dev/null || true; fi
  unset DB_NAME
  if [ -n "$usual" ]; then export DB_NAME="$usual"; fi
  if [ -n "$created" ]; then database DROP || echo "Could not drop the database $name" >&2; fi
  rm -rf "$tmp"
}
usual="${DB_NAME:-}"
trap finish EXIT

created=yes
database CREATE
export DB_NAME="$name"
manage migrate --verbosity 0
manage collectstatic --noinput --verbosity 0
manage seed_demo_football --force
manage seed_demo_about_me --force

port="$(uv run --quiet python -c 'import socket; s = socket.socket(); s.bind(("127.0.0.1", 0)); print(s.getsockname()[1])')"
export LIGHTHOUSE_SITE="http://127.0.0.1:$port"
uv run --quiet granian --interface wsgi --workers 2 --blocking-threads 4 --host 127.0.0.1 --port "$port" \
  --working-dir beara_bones beara_bones.wsgi:application >"$tmp/server.log" 2>&1 &
server=$!
for page in / "/data?league=990000" /about /about/me; do # also fills the caches, so that every run finds them full
  if ! curl --silent --fail --output /dev/null --noproxy '*' \
    --retry 30 --retry-delay 1 --retry-connrefused "$LIGHTHOUSE_SITE$page"; then
    cat "$tmp/server.log" >&2
    exit 1
  fi
done

rm -rf .lighthouseci
npx --no-install lhci collect
npx --no-install lhci assert

# lhci passes over a page with no budget, and a budget with no page, without a word.
node - <<'JS'
const fs = require("node:fs");
const { assertMatrix } = require("./lighthouserc.cjs").ci.assert;
const reports = fs.readdirSync(".lighthouseci").filter((name) => /^lhr-.*\.json$/.test(name));
const urls = new Set(reports.map((name) => JSON.parse(fs.readFileSync(`.lighthouseci/${name}`, "utf8")).finalUrl));
const patterns = assertMatrix.map((entry) => new RegExp(entry.matchingUrlPattern));
const unchecked = [...urls].filter((url) => patterns.filter((pattern) => pattern.test(url)).length !== 1);
const unused = patterns.filter((pattern) => ![...urls].some((url) => pattern.test(url)));
if (unchecked.length || unused.length) {
  console.error("Pages without exactly one budget:", unchecked, "Budgets without a page:", unused);
  process.exit(1);
}
JS
