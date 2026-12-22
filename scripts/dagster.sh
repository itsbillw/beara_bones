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

turn_off() {
  if exists beara-dagster.target; then
    sudo systemctl disable --quiet --now beara-dagster.target
    sudo systemctl stop beara-dagster-web beara-dagster-daemon beara-dagster-code
  fi
  if exists "$timer"; then
    sudo systemctl enable --quiet --now "$timer"
  fi
  sed -i '/^DAGSTER_HOME=/d' "$root/.env"
  sudo rm -f "$sudoers" "$units/beara-dagster.target" \
    "$units/beara-dagster-code.service" "$units/beara-dagster-daemon.service" "$units/beara-dagster-web.service"
  sudo systemctl daemon-reload
  restart_worker
}

put_back() {
  trap - ERR INT TERM
  say "That didn't work, so I'm putting everything back. The last messages from Dagster:"
  sudo journalctl --no-pager -n 30 -u 'beara-dagster*' || true
  turn_off
  if systemctl is-active --quiet "$timer"; then
    say "The nightly timer is on, as before."
  else
    say "There is no nightly refresh: $timer isn't set up on this machine."
  fi
  exit 1
}

turn_on() {
  say "1/4 Checking"
  [ "$user" != root ] || stop "Run this as the user who runs the pipeline, not as root."
  [ -f "$root/.env" ] || stop "There is no .env in $root."
  [ -x "$root/.venv/bin/dagster" ] || stop "Dagster isn't installed yet: run make deploy first."
  "$python" -c 'import sys; from football.locking import is_locked; sys.exit(is_locked())' \
    || stop "A refresh is running. Try again when it has finished."
  if ! systemctl is-active --quiet beara-dagster.target; then
    for port in 3070 3071; do
      ! (exec 3<>"/dev/tcp/127.0.0.1/$port") 2>/dev/null || stop "Something else is using port $port."
    done
  fi
  sudo -v

  say "2/4 Starting Dagster (about a minute)"
  trap put_back ERR INT TERM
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
  trap - ERR INT TERM
  say ""
  say "Done. Dagster now runs the nightly refresh, at 23:45 Spain time."
  say "Its page, from your home network: http://$(hostname -I | awk '{print $1}'):3070"
}

case "${1:-}" in
  on) turn_on ;;
  off)
    turn_off
    if systemctl is-active --quiet "$timer"; then
      say "Done. The timer runs the nightly refresh again. Dagster's history is still in $home."
    else
      say "Dagster is off, but $timer isn't set up here, so nothing runs the nightly refresh."
    fi
    ;;
  *) stop "Usage: bash scripts/dagster.sh on|off" ;;
esac
