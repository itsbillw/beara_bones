#!/usr/bin/env bash
# Start a private copy of the server, broken as CASE says, for one person to mend with the message it
# sent and docs/deployment.md, "When the site is down". Prints how to sign in, and the message.
#
#   start.sh CASE     stuck, fix, back, back-refused, no-fix, halfway or database (see break.sh), or
#                     well: not broken
#
# Each call starts a copy of its own, so several can run side by side. stop.sh removes it all. The code is
# the last commit's. Needs Docker (tried with 29.10, on Linux; not on a Mac) and ssh. The copy gets no extra
# rights: systemd only has to manage its own processes (writable-cgroups). Even so, not on the Pi: it has a
# site to run.
#
# While somebody practises, from outside the copy:
#
#   docker exec COPY systemctl start beara-self-deploy     the Pi looks now, not at the next quarter
#   docker exec COPY pkill -KILL -u deploy sshd            the connection drops
set -euo pipefail

case ${1:-} in
  stuck | fix | back | back-refused | no-fix | halfway | database | well) case=$1 ;;
  *) sed -n '2,16s/^# \{0,1\}//p' "$0" && exit 2 ;;
esac
here=$(cd "$(dirname "$0")" && pwd)
for program in docker ssh; do
  command -v "$program" >/dev/null || { echo "This needs $program" >&2 && exit 1; }
done

# This folder's name is the copy's name too. It keeps the key to sign in with.
keys=$(mktemp -d "${TMPDIR:-/tmp}/beara-copy-XXXXXX")
copy=$(basename "$keys")
ready=
trap '[ -n "$ready" ] || { docker rm --force "$copy" >/dev/null 2>&1 || true; rm -rf "$keys"; }' EXIT
in_copy() { docker exec --interactive "$copy" "$@"; }
give_up() { # The copy is gone after this, so show what the script said.
  echo "$1. Its journal:" >&2
  in_copy journalctl --unit beara-self-deploy --no-pager >&2
  exit 1
}

# --- The image: quick when nothing has changed ---
# Without the papers about each release: some say what is broken here.
mkdir "$keys/code"
git -C "$(git -C "$here" rev-parse --show-toplevel)" archive HEAD | tar -x -C "$keys/code" \
  --exclude=docs/releases --exclude=docs/superpowers
proxy=()
if [ -n "${HTTPS_PROXY:-}" ]; then
  export HTTPS_PROXY https_proxy=$HTTPS_PROXY # so that neither address stands on a command line
  proxy=(--network host --build-arg HTTPS_PROXY --build-arg https_proxy)
  if [ -n "${SSL_CERT_FILE:-}" ]; then proxy+=(--secret "id=ca,src=$SSL_CERT_FILE"); fi
fi
docker build --quiet ${proxy[@]+"${proxy[@]}"} --build-context "code=$keys/code" --tag beara-private-copy "$here" >/dev/null
rm -rf "$keys/code"

# --- The machine, with a key and passwords of its own ---
docker run --detach --name "$copy" --hostname pi --label "beara-private-copy=$keys" \
  --security-opt writable-cgroups=true --cgroupns=private \
  --tmpfs /run --tmpfs /run/lock --tmpfs /tmp --env container=docker \
  --add-host github.com:127.0.0.1 --add-host api.github.com:127.0.0.1 --add-host api.telegram.org:127.0.0.1 \
  --publish 127.0.0.1::22 beara-private-copy >/dev/null
ssh-keygen -q -t ed25519 -N '' -C '' -f "$keys/key"
password=$(in_copy bash -euo pipefail -s -- "$(cat "$keys/key.pub")" <<'SETUP'
timeout 60 sh -c 'until pg_isready --quiet; do sleep 0.2; done'
ssh-keygen -A >/dev/null
install -d -m 700 -o deploy -g deploy /home/deploy/.ssh
install -m 600 -o deploy -g deploy /dev/stdin /home/deploy/.ssh/authorized_keys <<<"$1"
password=$(openssl rand -hex 4)
chpasswd <<<"deploy:$password"

database=$(openssl rand -hex 16)
runuser -u postgres -- psql --quiet <<<"ALTER ROLE beara_bones PASSWORD '$database'"
install -m 600 -o deploy -g deploy /dev/stdin /srv/beara_bones/.env <<SETTINGS
DJANGO_SETTINGS_MODULE=beara_bones.settings.prod
DJANGO_SECRET_KEY=$(openssl rand -hex 32)
ALLOWED_HOSTS=example.com,www.example.com
DB_NAME=beara_bones
DB_USER=beara_bones
DB_PASSWORD=$database
DB_HOST=127.0.0.1
DB_PORT=5432
TELEGRAM_BOT_TOKEN=1:$(openssl rand -hex 16)
TELEGRAM_CHAT_ID=1
REQUESTS_CA_BUNDLE=/etc/ssl/certs/ca-certificates.crt
SETTINGS

# The stand-in for GitHub and Telegram has a certificate that only this copy trusts: git and curl by
# themselves, Python because of the last setting above.
openssl req -x509 -newkey ec -pkeyopt ec_paramgen_curve:P-256 -noenc -days 30 -subj /CN=github.com \
  -addext 'subjectAltName=DNS:github.com,DNS:api.github.com,DNS:api.telegram.org' \
  -keyout /etc/outside.key -out /usr/local/share/ca-certificates/outside.crt 2>/dev/null
chown deploy /etc/outside.key
update-ca-certificates >/dev/null 2>&1
systemctl enable --quiet --now outside beara-web
echo "$password"
SETUP
)
port=$(docker port "$copy" 22/tcp | sed 's/.*://')
echo "[127.0.0.1]:$port $(in_copy cat /etc/ssh/ssh_host_ed25519_key.pub)" >"$keys/known_hosts"

# --- The live version: two pull requests at once, released by the self-deploy script itself ---
merge() { docker exec --interactive --user deploy --env AGE="$1" "$copy" github merge "$2" "$3" >/dev/null; }
if [ "$case" = back-refused ]; then
  merge 95 "Sort the leagues by name" leagues-by-name <<'CHANGE'
cd beara_bones/data
sed -i '/^class League(/,/^class Season/ { /^    order = models/d; s/ordering = \["order"/ordering = ["name"/ }' models.py
sed -i '/^class LeagueAdmin/,/^@admin/ { s/, "order")/)/; s/ordering = ("order"/ordering = ("name"/ }' admin.py
sed -i 's/League.objects.order_by("order"/League.objects.order_by("name"/' serving_payload.py
sed -i 's/, "order": 99//' management/commands/seed_demo_football.py
LOG_LEVEL=WARNING DJANGO_SETTINGS_MODULE=beara_bones.settings.dev /srv/beara_bones/.venv/bin/python -W ignore ../manage.py \
  makemigrations --name leagues_by_name data | grep -q 'Remove field order from league'
CHANGE
else
  merge 95 "Note the country of each league" league-country <<'CHANGE'
cd beara_bones/data
sed -i '/^class League(/,/^    class Meta/ s/^    class Meta/    country = models.CharField(max_length=60, blank=True, default="", db_default="")\n\n&/' models.py
LOG_LEVEL=WARNING DJANGO_SETTINGS_MODULE=beara_bones.settings.dev /srv/beara_bones/.venv/bin/python -W ignore ../manage.py \
  makemigrations --name league_country data | grep -q 'Add field country to league'
CHANGE
fi
# Holds two faults, which show once break.sh makes one of its two files. The .lock: a worker sleeps at its
# next request, and keeps Python's global lock (PyDLL), so it can't answer or stop. A new start removes the
# file. A .json that isn't JSON: no start succeeds.
merge 70 "Pass on notices about planned work" planned-work <<'CHANGE'
cat > beara_bones/home/notices.py <<'PYTHON'
"""Notices about planned work on the server, for the front server to show above each page."""

import ctypes
import json
from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Any

FILE = Path("/tmp/beara-notices.json")
LOCK = FILE.with_suffix(".lock")
libc = ctypes.PyDLL(None)

LOCK.unlink(missing_ok=True)
notices = json.loads(FILE.read_text()) if FILE.exists() else []


def with_notices(application: Callable[..., Iterable[bytes]]) -> Callable[..., Iterable[bytes]]:
    def answer(environ: dict[str, Any], start_response: Callable[..., Any]) -> Iterable[bytes]:
        if LOCK.exists():
            libc.sleep(86400)

        def start(status: str, headers: list[tuple[str, str]], *rest: Any) -> Any:
            return start_response(status, [*headers, *(("X-Notice", notice) for notice in notices)], *rest)

        return application(environ, start)

    return answer
PYTHON
sed -i 's/^from beara_bones import release$/from home.notices import with_notices\n\n&/
  s/^application = \(.*\)/application = with_notices(\1)/' beara_bones/beara_bones/wsgi.py
grep -q 'with_notices(get' beara_bones/beara_bones/wsgi.py
CHANGE
if ! in_copy systemctl start beara-self-deploy || ! in_copy grep -q Deployed /srv/beara_bones/deploys.log; then
  give_up "The self-deploy script didn't release the live version"
fi
in_copy systemctl enable --quiet --now beara-self-deploy.timer

# --- What goes wrong, and the message about it ---
# One processor from here on, so that a site that keeps crashing leaves the other copies their share.
docker update --cpus 1 "$copy" >/dev/null
if [ "$case" != well ]; then
  "$here/break.sh" "$case" "$copy"
  # The script gives the site two minutes. A second time, in case a look had begun before the break.
  for _ in 1 2; do
    in_copy test -s /var/log/telegram || in_copy systemctl start beara-self-deploy 2>/dev/null || true
  done
  in_copy test -s /var/log/telegram || give_up "The self-deploy script sent no message"
fi

ready=yes
echo "Copy:     $copy"
echo "Sign in:  ssh -i $keys/key -o UserKnownHostsFile=$keys/known_hosts -p $port deploy@127.0.0.1"
echo "Password: $password"
cat <<'HOW'

Signed in, type `visit` for a browser: it opens the homepage and the football page. `github` is the project
on GitHub: the list of versions, and with `github revert NUMBER` the Revert button of a pull request.
The Pi looks for a new version every 15 minutes, from 07:00 to 22:45 Spain time.

HOW
echo "The messages so far (/var/log/telegram):"
in_copy cat /var/log/telegram
