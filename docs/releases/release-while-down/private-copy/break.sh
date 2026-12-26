#!/usr/bin/env bash
# Break a private copy that start.sh started. start.sh calls this itself.
#
#   break.sh CASE COPY
#
#   stuck          the site answers nothing and ignores the request to stop; a harmless new version waits
#   fix            the site crashes at every start; a fix waits
#   back           the site crashes at every start; nothing waits. Of the two pull requests in the live
#                  version, the older one added a column to a table
#   back-refused   the same, but it removed a column
#   no-fix         as back, and a harmless new version waits, which doesn't mend it
#   halfway        the site is well; somebody pulled a harmless new version and never released it
#   database       the database is stopped; nothing waits
#
# back-refused needs a copy that was started for it, back and no-fix one that wasn't.
set -euo pipefail

case=${1:?see the top of this file} copy=${2:?which copy? start.sh prints its name}
as_deploy() { docker exec --interactive --user deploy "$copy" "$@"; }

crash() {
  local site
  site=$(as_deploy systemctl show --property MainPID --value beara-web)
  if [ "$site" = 0 ]; then
    echo "The site isn't running in $copy, so it can't be broken. Start another copy with start.sh $case" >&2
    exit 1
  fi
  as_deploy bash -c 'echo "[" > /tmp/beara-notices.json'
  # From inside: `systemctl kill` would note in the site's log that somebody asked for it.
  as_deploy bash -c 'kill -KILL "$1"' - "$site"
}
harmless() {
  docker exec --interactive --user deploy --env AGE=20 "$copy" \
    github merge "Say in the README how often the data is refreshed" readme-refresh >/dev/null <<'CHANGE'
printf '\nThe football data is refreshed every night.\n' >> README.md
CHANGE
}
# The change of the database that start.sh put in the live version.
needs() {
  as_deploy git log --format=%s | grep -- "/$1\$" >/dev/null ||
    { echo "$copy was started for another case: start one with start.sh $case" >&2 && exit 1; }
}

case $case in
  stuck)
    as_deploy touch /tmp/beara-notices.lock
    harmless
    ;;
  fix)
    crash
    docker exec --interactive --user deploy --env AGE=20 "$copy" \
      github merge "Start the site also when a notice can't be read" unreadable-notice >/dev/null <<'CHANGE'
sed -i 's/^notices = \(.*\) if .*/try:\n    notices = \1\nexcept (OSError, ValueError):\n    notices = []/' beara_bones/home/notices.py
grep -q '^except' beara_bones/home/notices.py
CHANGE
    ;;
  back) needs league-country; crash ;;
  back-refused) needs leagues-by-name; crash ;;
  no-fix) needs league-country; crash; harmless ;;
  halfway) harmless; as_deploy git pull --quiet --ff-only ;;
  database) docker exec "$copy" systemctl stop postgresql ;;
  *) echo "There is no case $case" >&2 && exit 2 ;;
esac
