#!/usr/bin/env bash
# Hand the nightly refresh to Dagster, or back to the systemd timer (docs/deployment.md, "Nightly refresh").
#
#   bash scripts/dagster.sh on     # set Dagster up, prove it with one real refresh, then turn the timer off
#   bash scripts/dagster.sh off    # turn the timer back on and take Dagster's services away
#
# Run it as the user who runs the pipeline; it asks for that user's sudo password. `on` turns the timer off
# last, and if anything before that fails it puts everything back as `off` does. Both can be run again.
set -Eeuo pipefail

root="$(cd "$(dirname "$0")/.." && pwd)"
cd "$root/beara_bones"
user="$(id -un)"
home="$root/data/dagster"
units=/etc/systemd/system
sudoers=/etc/sudoers.d/zz-beara-dagster # sudo goes by the last rule that matches
timer=beara-refresh.timer
python="$root/.venv/bin/python"

say() { printf '%s\n' "$*"; }
stop() { say "$*" >&2; exit 1; }
exists() { systemctl cat "$1" >/dev/null 2>&1; }

# The worker reads .env when it starts. One that is stopped or was never set up stays so.
restart_worker() {
  case "$(systemctl is-active beara-worker || true)" in
    "" | inactive | unknown) ;;
    *) sudo systemctl restart beara-worker ;;
  esac
}

on() { systemctl is-active --quiet "$1"; }

# From here nothing stops the undoing: not a second Ctrl-C, not a lost connection, not a step that fails.
no_way_back() {
  trap - ERR
  trap '' INT TERM HUP PIPE
  set +e
}

# The timer comes first, so that there is never a moment with nothing to run the refresh.
turn_off() {
  sudo -n true 2>/dev/null || sudo -v || return 1
  if exists "$timer"; then
    sudo systemctl enable --quiet --now "$timer" || sudo systemctl enable --quiet --now "$timer"
    on "$timer" || return 1
  fi
  if exists beara-dagster.target; then
    sudo systemctl disable --quiet --now beara-dagster.target || sudo systemctl disable --quiet --now beara-dagster.target
    sudo systemctl stop beara-dagster-web beara-dagster-daemon beara-dagster-code
  fi
  on beara-dagster.target && return 1
  sed -i '/^DAGSTER_HOME=/d' "$root/.env"
  sudo rm -f "$sudoers" "$units/beara-dagster.target" \
    "$units/beara-dagster-code.service" "$units/beara-dagster-daemon.service" "$units/beara-dagster-web.service"
  sudo systemctl daemon-reload
  restart_worker
  return 0
}

# What is true now, whatever was meant to happen.
say_what_runs() {
  if on "$timer" && on beara-dagster.target; then
    say "Both are on. The timer runs the nightly refresh, and Dagster leaves it to the timer."
    say "To clear Dagster away: bash scripts/dagster.sh off"
  elif on "$timer"; then
    say "The timer runs the nightly refresh. Any history Dagster has is still in $home."
  elif on beara-dagster.target; then
    say "Dagster is still on and runs the nightly refresh. To try again: bash scripts/dagster.sh off"
  else
    say "Dagster is off and so is $timer, so nothing runs the nightly refresh."
  fi
}

put_back() {
  no_way_back
  say "That didn't work, so I'm putting everything back. The last messages from Dagster:"
  sudo -n journalctl --no-pager -n 30 -u 'beara-dagster*'
  turn_off || say "I couldn't put everything back."
  say_what_runs
  exit 1
}

# sudo forgets the password after 15 minutes, and the refresh may take longer.
keep_sudo() {
  while sleep 50 && kill -0 $$; do sudo -n -v || exit; done </dev/null >/dev/null 2>&1 &
  keeper=$!
  trap 'kill "$keeper" 2>/dev/null || true' EXIT
}

turn_on() {
  say "1/4 Checking"
  [ "$user" != root ] || stop "Run this as the user who runs the pipeline, not as root."
  [ -f "$root/.env" ] || stop "There is no .env in $root."
  [ -x "$root/.venv/bin/dagster" ] || stop "Dagster isn't installed yet: run make deploy first."
  "$python" -c 'import sys; from football.locking import is_locked; sys.exit(is_locked())' \
    || stop "A refresh is running. Try again when it has finished."
  if ! on beara-dagster.target; then
    for port in 3070 3071; do
      ! (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null || stop "Something else is using port $port."
    done
  fi
  sudo -v
  keep_sudo

  say "2/4 Starting Dagster (about a minute)"
  trap put_back ERR INT TERM HUP
  mkdir -p "$home"
  ln -sfn "$root/deploy/dagster/dagster.yaml" "$home/dagster.yaml"
  work="$(mktemp -d)"
  for file in "$root"/deploy/dagster/beara-dagster*; do
    sed "s#@USER@#$user#; s#@ROOT@#$root#g" "$file" >"$work/$(basename "$file")"
    sudo install -m 644 "$work/$(basename "$file")" "$units/"
  done
  # So that deploys can restart it.
  say "$user ALL=(root) NOPASSWD: $(command -v systemctl) restart beara-dagster.target" >"$work/sudoers"
  sudo visudo -cqf "$work/sudoers"
  sudo install -m 440 "$work/sudoers" "$sudoers"
  sudo -n -l | "$python" "$root/scripts/self_deploy.py" may-restart-dagster \
    || { say "Another sudo rule stops deploys from restarting Dagster without a password."; put_back; }
  # Makes the database once, before three services would try to at the same time.
  DAGSTER_HOME="$home" "$root/.venv/bin/dagster" instance migrate >/dev/null 2>"$work/migrate" \
    || { cat "$work/migrate"; put_back; }
  sudo systemctl daemon-reload
  sudo systemctl stop beara-dagster.target beara-dagster-web beara-dagster-daemon beara-dagster-code
  DAGSTER_HOME="$home" "$python" -m orchestration.switch clear 2>"$work/clear" || { cat "$work/clear"; put_back; }
  sudo systemctl enable --quiet --now beara-dagster.target
  "$python" -m orchestration.switch ready

  say "3/4 Refreshing the football data once through Dagster (a few minutes)"
  DAGSTER_HOME="$home" "$python" -m orchestration.switch refresh

  say "4/4 Turning the old timer off"
  # From here the commands, and the admin's buttons through the worker, record their runs too.
  grep -q '^DAGSTER_HOME=' "$root/.env" || printf '\nDAGSTER_HOME=%s\n' "$home" >>"$root/.env"
  restart_worker
  if exists "$timer"; then
    sudo systemctl disable --quiet --now "$timer"
  fi
  no_way_back
  say ""
  say "Done. Dagster now runs the nightly refresh, at 23:45 Spain time."
  say "Its page, from your home network: http://$(hostname -I | awk '{print $1}'):3070"
}

case "${1:-}" in
  on) turn_on ;;
  off)
    no_way_back
    turn_off
    failed=$?
    say_what_runs
    exit "$failed"
    ;;
  *) stop "Usage: bash scripts/dagster.sh on|off" ;;
esac
