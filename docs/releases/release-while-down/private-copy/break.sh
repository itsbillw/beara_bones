#!/usr/bin/env bash
# Break a private copy that start.sh started. start.sh calls this itself.
#
#   break.sh CASE COPY
#
#   stuck          the site answers nothing and ignores the request to stop; a harmless new version waits
#   fix            the site crashes at every start; a fix waits
#   back           the site crashes at every start; nothing waits. Of the two pull requests in the live
#                  version, the older one added a column to a table
#   back-refused   the same, but it removed a column: only a copy that was started for this case has that
#   database       the database is stopped; nothing waits
set -euo pipefail

case=${1:?see the top of this file} copy=${2:?which copy? start.sh prints its name}
as_deploy() { docker exec --interactive --user deploy "$copy" "$@"; }

crash() {
  as_deploy bash -c 'echo "[" > /tmp/beara-notices.json'
  docker exec "$copy" systemctl kill --signal KILL beara-web
}

case $case in
  stuck)
    as_deploy touch /tmp/beara-notices.lock
    docker exec --interactive --user deploy --env AGE=20 "$copy" \
      github merge "Say in the README how often the data is refreshed" readme-refresh >/dev/null <<'CHANGE'
printf '\nThe football data is refreshed every night.\n' >> README.md
CHANGE
    ;;
  fix)
    crash
    docker exec --interactive --user deploy --env AGE=20 "$copy" \
      github merge "Start the site also when a notice can't be read" unreadable-notice >/dev/null <<'CHANGE'
sed -i 's/^notices = \(.*\) if .*/try:\n    notices = \1\nexcept (OSError, ValueError):\n    notices = []/' beara_bones/home/notices.py
grep -q '^except' beara_bones/home/notices.py
CHANGE
    ;;
  back | back-refused) crash ;;
  database) docker exec "$copy" systemctl stop postgresql ;;
  *) echo "There is no case $case" >&2 && exit 2 ;;
esac
