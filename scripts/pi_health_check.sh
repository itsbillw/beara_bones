#!/usr/bin/env bash
#
# A read-only health check of the beara_bones server. Run it on the Raspberry Pi:
#
#     bash pi_health_check.sh          as the user who runs the site (best)
#     sudo bash pi_health_check.sh     also works, and can read more of the system's logs
#
# WHAT IT DOES: looks at the machine, the services, the last deploys, the backups, the database and
# the pages, and prints what it finds. It takes under about 30 seconds.
#
# WHAT IT DOESN'T DO: it changes nothing. It writes no files, restarts nothing, installs nothing and
# deletes nothing. It opens the database read-only. It contacts nothing but this machine (127.0.0.1).
# It asks the site for its public pages, as a visitor's browser would.
#
# SAFE TO PASTE: it never prints a password, key, address, computer or user name, e-mail, member's
# name or note title. It reads the settings file (.env) to say which settings are "set" or "not set",
# and uses the database's name and password from it to count rows, but never prints them.
#
# "skipped" means that this user may not look at something. That is fine; the rest still runs.

set +x # never echo commands, which could show a setting
set -u
export LC_ALL=C PATH="$PATH:/usr/sbin:/sbin:/usr/local/bin"

# --- Helpers ---

say() { printf '  %s\n' "$*"; }
have() { command -v "$1" >/dev/null 2>&1; }
# Every outside command that could hang gets a time limit.
limit() {
  if have timeout; then timeout "$@"; else shift && "$@"; fi
}

# Print a title, then run a check on its own, so that one that fails doesn't stop the rest.
check() {
  printf '\n== %s ==\n' "$1"
  ("$2") 2>/dev/null || say "(this check could not finish)"
}

# The last safety net: whatever a check prints, blank out anything that looks like an address, a link,
# an e-mail or a long key.
scrub() {
  sed -E \
    -e 's#[a-z]+://[^[:space:]]+#[link removed]#g' \
    -e 's/[[:alnum:]._%+-]+@[[:alnum:]-]+\.[[:alnum:].-]+/[e-mail removed]/g' \
    -e 's/(^|[^0-9.])([0-9]{1,3}\.){3}[0-9]{1,3}([^0-9.]|$)/\1[address removed]\3/g' \
    -e 's/([[:xdigit:]]{0,4}:){4,}[[:xdigit:]]{0,4}/[address removed]/g' \
    -e 's/[[:alnum:]-]{24,}|[[:alnum:]_-]{45,}/[long code removed]/g'
}

unit_value() { limit 5 systemctl show --property="$2" --value "$1" 2>/dev/null; }
unit_exists() { [ "$(unit_value "$1" LoadState)" = loaded ]; }
unit_active() { [ "$(limit 5 systemctl is-active "$1" 2>/dev/null)" = active ]; }

size_mb() { [ -e "$1" ] && limit 8 du -smL "$1" 2>/dev/null | cut -f1; }
hours_since() { echo $((($(date +%s) - $1) / 3600)); }
clock() { date -d "@${1%.*}" '+%Y-%m-%d %H:%M' 2>/dev/null; }

# The project's folder: from the web service, or the place the guide uses.
find_root() {
  local folder
  folder="$(unit_value beara-web WorkingDirectory)"
  for folder in "${BEARA_ROOT:-}" "${folder%/*}" /srv/beara_bones; do
    if [ -n "$folder" ] && [ -f "$folder/beara_bones/manage.py" ]; then
      printf '%s' "$folder"
      return
    fi
  done
}
ROOT="$(find_root)"
ENV_FILE="${BEARA_ENV_FILE:-$ROOT/.env}"

# One value from the settings file, for use inside this script only. Never print what this returns.
env_value() {
  local value
  [ -r "$ENV_FILE" ] || return 0
  value="$(sed -nE "s/^[[:space:]]*(export[[:space:]]+)?$1[[:space:]]*=[[:space:]]*//p" "$ENV_FILE" | tail -n 1)"
  value="${value%$'\r'}"
  case "$value" in
    \"*) value="${value#\"}" && value="${value%%\"*}" ;;
    \'*) value="${value#\'}" && value="${value%%\'*}" ;;
    \#*) value="" ;;
    *) value="${value%%[[:space:]]#*}" && value="${value%"${value##*[![:space:]]}"}" ;;
  esac
  printf '%s' "$value"
}

can_read_logs() {
  have journalctl || return 1
  [ "$(id -u)" = 0 ] || id -nG | tr ' ' '\n' | grep -qxE 'adm|systemd-journal'
}
logs() { limit 10 journalctl --quiet --no-pager "$@" 2>/dev/null; }

# --- The machine ---

machine() {
  [ -r /proc/device-tree/model ] && say "Model: $(tr -d '\0' </proc/device-tree/model)"
  say "System: $(sed -n 's/^PRETTY_NAME="\(.*\)"/\1/p' /etc/os-release), kernel $(uname -r), $(uname -m)"
  if [ -r /boot/dietpi/.version ]; then
    say "DietPi: $(sed -nE 's/^G_DIETPI_VERSION_(CORE|SUB|RC)=([0-9]+).*/\2/p' /boot/dietpi/.version | paste -sd.)"
  fi
  say "Up for: $(awk '{printf "%d days %d hours", $1/86400, ($1%86400)/3600}' /proc/uptime)"
  say "Load (1, 5, 15 minutes): $(cut -d' ' -f1-3 /proc/loadavg) on $(nproc) cores"
  [ -e /run/reboot-required ] && say "The system is asking for a restart, to finish an update"
  return 0
}

memory() {
  awk '/^MemTotal/{t=$2} /^MemAvailable/{a=$2} /^SwapTotal/{s=$2} /^SwapFree/{f=$2}
    END {printf "  Memory: %d MB in all, %d MB available now\n  Swap: %d MB in all, %d MB used\n",
      t/1024, a/1024, s/1024, (s-f)/1024}' /proc/meminfo
  if grep -qw memory /sys/fs/cgroup/cgroup.controllers; then
    say "Memory limits for each service: possible"
  else
    say "Memory limits for each service: not possible (switched off in the system's start-up settings)"
  fi
  if can_read_logs; then
    say "Times in 7 days that memory ran out and a program was stopped: $(logs -k --since=-7d | grep -c 'Out of memory')"
  fi
}

# The kind of disk a folder is on. Prints no device or folder names.
disk_line() {
  local label="$1" folder device parent kind
  folder="$(readlink -f "$2")"
  [ -d "$folder" ] || return 0
  device="$(findmnt -nvo SOURCE -T "$folder" | head -n 1)"
  parent="$(lsblk -no PKNAME "$device" 2>/dev/null | head -n 1)"
  parent="${parent:-${device##*/}}"
  case "$parent" in
    mmcblk*) kind="SD card or built-in memory ($(cat "/sys/block/$parent/device/type" 2>/dev/null))" ;;
    nvme*) kind="SSD (NVMe)" ;;
    sd*) if [ "$(cat "/sys/block/$parent/queue/rotational" 2>/dev/null)" = 0 ]; then kind="SSD or USB stick"; else kind="hard disk, or a USB disk that doesn't say"; fi ;;
    *) kind="another kind" ;;
  esac
  say "$label: $kind, $(df -PBM "$folder" | awk 'NR==2 {printf "%d MB free of %d MB (%s used)", $4, $2, $5}')"
}

disks() {
  disk_line "The system" /
  [ -n "$ROOT" ] && disk_line "The project and its backups" "$ROOT"
  disk_line "The database" /var/lib/postgresql
  if [ -n "$ROOT" ] && [ -d /var/lib/postgresql ]; then
    if [ "$(stat -Lc %d "$ROOT")" = "$(stat -Lc %d /var/lib/postgresql)" ]; then
      say "The database and its local backups are on the same disk"
    else
      say "The database and its local backups are on different file systems"
    fi
  fi
}

heat() {
  local raw flags
  raw="$(cat /sys/class/thermal/thermal_zone0/temp)"
  if [ -n "$raw" ]; then say "Temperature: $((raw / 1000)) C"; else say "Temperature: not available"; fi
  flags="$(cat /sys/devices/platform/soc/soc:firmware/get_throttled 2>/dev/null)"
  [ -z "$flags" ] && have vcgencmd && flags="$(limit 3 vcgencmd get_throttled | sed -n 's/.*=0x//p')"
  if [[ ! "$flags" =~ ^[0-9a-fA-F]+$ ]]; then
    say "Throttling: skipped (this user can't read it)"
    return 0
  fi
  flags=$((16#$flags))
  say "Low voltage: now $(yes_no $((flags & 0x1))), since start-up $(yes_no $((flags & 0x10000)))"
  say "Slowed down by heat or power: now $(yes_no $((flags & 0xE))), since start-up $(yes_no $((flags & 0xE0000)))"
}
yes_no() { if [ "$1" -ne 0 ]; then echo yes; else echo no; fi; }

# --- The services ---

# The memory of a service's processes, in MB: their fair share if we may read it, or all they touch.
unit_memory() {
  local group pid
  group="$(unit_value "$1" ControlGroup)"
  [ -n "$group" ] || return 0
  find "/sys/fs/cgroup$group" "/sys/fs/cgroup/systemd$group" -name cgroup.procs -exec cat {} + 2>/dev/null |
    sort -u | while read -r pid; do
    awk '/^Pss:/{print $2}' "/proc/$pid/smaps_rollup" 2>/dev/null | grep . ||
      awk '/^VmRSS:/{print $2}' "/proc/$pid/status" 2>/dev/null
  done | awk '{s+=$1} END {if (NR) printf "%d", s/1024}'
}

service_line() { # the service, and a plainer name for it if it needs one
  local memory
  if ! unit_exists "$1"; then
    say "${2:-$1}: not installed"
    return 0
  fi
  memory="$(unit_memory "$1")"
  say "${2:-$1}: $(unit_value "$1" ActiveState), since $(unit_value "$1" ActiveEnterTimestamp), restarted by itself $(unit_value "$1" NRestarts) times, about ${memory:-?} MB"
}

job_line() {
  local start end took=""
  if ! unit_exists "$1.service"; then
    say "$1: not installed"
    return 0
  fi
  start="$(unit_value "$1.service" ExecMainStartTimestampMonotonic)"
  end="$(unit_value "$1.service" ExecMainExitTimestampMonotonic)"
  if [ "${start:-0}" -gt 0 ] && [ "${end:-0}" -ge "$start" ]; then took=", took $(((end - start) / 1000000)) s"; fi
  if [ "${start:-0}" -gt 0 ]; then
    say "$1: last run $(unit_value "$1.service" ExecMainStartTimestamp)$took, result: $(unit_value "$1.service" Result)"
  else
    say "$1: has not run since the machine started"
  fi
  if unit_exists "$1.timer"; then
    say "    its timer is $(unit_value "$1.timer" ActiveState); last fired: $(unit_value "$1.timer" LastTriggerUSec); next: $(unit_value "$1.timer" NextElapseUSecRealtime)"
  else
    say "    it has no timer"
  fi
}

services() {
  local unit database others
  database="$(limit 5 systemctl list-units --no-legend --plain 'postgresql@*' | awk 'NR==1 {print $1}')"
  if ! have systemctl; then
    say "skipped: this machine has no systemd"
    return 0
  fi
  for unit in beara-web beara-worker beara-dagster-code beara-dagster-daemon beara-dagster-web garage nginx; do
    service_line "$unit"
  done
  service_line "${database:-postgresql}" "the database (PostgreSQL)"
  say "Memory is a rough figure: too high for services that run as another user, unless you used sudo."
  others="$(limit 5 systemctl list-unit-files --no-legend 'beara-*' | awk '{print $1}' |
    grep -cvE '^beara-(web|worker|refresh|dagster|dagster-code|dagster-daemon|dagster-web|offsite-backup|restore-test|self-deploy)\.(service|timer|target)$')"
  say "Other beara-* services that the guide doesn't mention: $others"
  if unit_active uptime-kuma || pgrep -f 'uptime-kuma' >/dev/null; then
    say "Uptime Kuma runs on this same machine: yes"
  else
    say "Uptime Kuma runs on this same machine: not seen"
  fi
}

jobs_and_timers() {
  local unit
  for unit in beara-refresh beara-offsite-backup beara-restore-test beara-self-deploy; do job_line "$unit"; done
}

who_refreshes() {
  local timer=off dagster=off
  if ! have systemctl; then
    say "skipped: this machine has no systemd"
    return 0
  fi
  unit_active beara-refresh.timer && timer=on
  unit_active beara-dagster.target && dagster=on
  case "$dagster $timer" in
    "on off") say "Dagster runs the nightly refresh" ;;
    "off on") say "The simple timer runs the nightly refresh" ;;
    "on on") say "Both are on. The timer does the refresh, and Dagster leaves it to the timer" ;;
    *) say "NEITHER is on: nothing runs the nightly refresh" ;;
  esac
  [ -n "$ROOT" ] && [ -d "$ROOT/data/dagster" ] && say "Dagster's history: $(size_mb "$ROOT/data/dagster") MB"
  return 0
}

# --- Releases ---

# Look, but don't touch: without this, git may refresh a file of its own.
repo_git() { GIT_OPTIONAL_LOCKS=0 limit 5 git -c safe.directory="$ROOT" -C "$ROOT" "$@" 2>/dev/null; }

releases() {
  local state="$ROOT/.self-deploy.json" failed misses
  if [ -z "$ROOT" ]; then
    say "skipped: the project's folder was not found. Try: BEARA_ROOT=/the/folder bash pi_health_check.sh"
    return 0
  fi
  say "Checked out: $(repo_git rev-parse --short=7 HEAD) from $(repo_git show -s --format=%cd --date=format:'%Y-%m-%d %H:%M' HEAD)"
  say "GitHub's main, when last looked at: $(repo_git rev-parse --short=7 origin/main); commits not here yet: $(repo_git rev-list --count HEAD..origin/main)"
  [ -e "$ROOT/.git/FETCH_HEAD" ] && say "Last looked at GitHub: $(hours_since "$(stat -c %Y "$ROOT/.git/FETCH_HEAD")") hours ago"
  if [ "$(repo_git rev-parse --abbrev-ref HEAD)" = main ]; then say "On the main branch: yes"; else say "On the main branch: NO, so releases have stopped"; fi
  say "Changed files in the project's folder: $(repo_git status --porcelain --untracked-files=no | grep -c .)"
  if [ -e "$ROOT/.deploy-hold" ]; then
    say "Releases are PAUSED (.deploy-hold), for $(hours_since "$(stat -c %Y "$ROOT/.deploy-hold")") hours"
  else
    say "Releases are paused: no"
  fi
  if [ -r "$state" ]; then
    failed="$(grep -oE '"failed": "[0-9a-f]{7}' "$state" | tail -c 8)"
    misses="$(grep -oE '"misses": [0-9]+' "$state" | grep -oE '[0-9]+$')"
    say "Release that failed and is not tried again: ${failed:-none}"
    say "Known to be running a broken version: $(if grep -qE '"broken": "' "$state"; then echo YES; else echo no; fi)"
    say "Waiting for a person to fix something: $(if grep -qE '"told": "' "$state"; then echo YES; else echo no; fi)"
    say "Looks in a row that got no answer: ${misses:-0}"
  fi
}

deploy_log() {
  local log="$ROOT/deploys.log"
  if [ -z "$ROOT" ] || [ ! -r "$log" ]; then
    say "skipped: no deploys.log, or this user can't read it"
    return 0
  fi
  say "In all: $(grep -c ' Deployed ' "$log") worked, $(grep -c ' Deploying ' "$log") failed. The last ones (UTC):"
  tail -n 12 "$log" | awk '
    $1 !~ /^20[0-9][0-9]-[0-9T:+-]+$/ {next}
    / Deployed / {print "    " $1 "  worked"; next}
    /The site is back on/ {print "    " $1 "  FAILED, and went back to the version before"; next}
    / Deploying / {print "    " $1 "  FAILED, and needed a person"}'
}

deploy_times() {
  if ! can_read_logs; then
    say "skipped: this user can't read the system's logs. sudo would help"
    return 0
  fi
  logs -o short-unix --since=-14d -u beara-self-deploy | awk '
    /Running make deploy for/ {start = $1}
    start && / Deployed [0-9a-f]+ \(was/ {n++; took = $1 - start; sum += took; if (took > most) most = took; start = 0}
    END {if (n) printf "  %d releases in the logs: %d s on average, %d s at most\n", n, sum/n, most
         else print "  No release in the logs that are left"}'
}

# --- Backups ---

backups() {
  local newest count last
  if [ -n "$ROOT" ] && [ -r "$ROOT/backups" ]; then
    newest="$(find "$ROOT/backups" -maxdepth 1 -name '*.sql.gz' -printf '%T@ %s\n' | sort -n | tail -n 1)"
    count="$(find "$ROOT/backups" -maxdepth 1 -name '*.sql.gz' | grep -c .)"
    if [ -n "$newest" ]; then
      say "Local copies of the database: $count. The newest is $(hours_since "${newest%%.*}") hours old, $((${newest##* } / 1024)) KB"
      last="$(find "$ROOT/backups" -maxdepth 1 -name '*.sql.gz' -printf '%T@\n' | sort -n | head -n 1)"
      say "The oldest of them is $(hours_since "${last%%.*}") hours old"
    else
      say "Local copies of the database: NONE"
    fi
  else
    say "Local copies: skipped (only the user who runs the site can look)"
  fi
  say "Off-site copy, BACKUP_REMOTE: $(set_or_not BACKUP_REMOTE)"
  if have rclone; then say "rclone, which makes the off-site copy: installed"; else say "rclone, which makes the off-site copy: NOT installed"; fi
  if can_read_logs; then
    last="$(logs -o short-unix --since=-40d -u beara-offsite-backup | awk '/Copied the dumps/ {t=$1} END {print t}')"
    say "Last off-site copy that worked, in the logs that are left: $(if [ -n "$last" ]; then clock "$last"; else echo "none found"; fi)"
    last="$(logs -o short-unix --since=-40d -u beara-restore-test | awk '/Restored .*tables/ {t=$1} END {print t}')"
    say "Last restore test that passed, in the logs that are left: $(if [ -n "$last" ]; then clock "$last"; else echo "none found"; fi)"
  else
    say "Last off-site copy and restore test: skipped (this user can't read the logs)"
  fi
}

# A nightly job outside this project is said to stop the database. When, and for how long?
database_stops() {
  if ! can_read_logs; then
    say "skipped: this user can't read the system's logs"
    return 0
  fi
  logs -o short-unix --since=-7d -u 'postgresql@*' | awk '
    / Stopping / {stop = $1}
    / Started / && stop {printf "%d %d\n", stop, $1 - stop; stop = 0}' | tail -n 7 |
    while read -r when took; do say "Stopped at $(clock "$when") for $took s"; done | grep . ||
    say "No stop in the logs that are left"
}

# --- Settings ---

set_or_not() {
  if [ ! -r "$ENV_FILE" ]; then echo "skipped (can't read the settings file)"; elif [ -n "$(env_value "$1")" ]; then echo set; else echo "not set"; fi
}

settings() {
  local name yes="" no=""
  if [ ! -r "$ENV_FILE" ]; then
    say "skipped: this user can't read the settings file"
    return 0
  fi
  for name in DJANGO_SETTINGS_MODULE DJANGO_SECRET_KEY ALLOWED_HOSTS DB_NAME DB_USER DB_PASSWORD DB_HOST DB_PORT \
    RAPIDAPI_KEY FOOTBALL_RAW_RETENTION_DAYS S3_ENDPOINT S3_ACCESS_KEY S3_SECRET_KEY S3_REGION S3_SECURE \
    S3_FOOTBALL_BUCKET S3_LEARNING_BUCKET TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID LEARNING_MAX_UPLOAD_MB \
    LEARNING_INVITE_EXPIRY_DAYS TASK_WORKER CSP_REPORT_ONLY LOG_LEVEL UPTIME_KUMA_URL UPTIME_KUMA_STATUS_SLUG \
    UPTIME_KUMA_SITE_MONITOR UPTIME_KUMA_PUSH_URL DAGSTER_HOME BACKUP_REMOTE BACKUP_PUSH_URL RESTORE_TEST_PUSH_URL \
    RESTORE_TEST_DB_NAME RELEASE_ID DEPLOY_HEALTH_URL DEPLOY_PUSH_URL NETDATA_URL; do
    if [ -n "$(env_value "$name")" ]; then yes="$yes $name"; else no="$no $name"; fi
  done
  say "Set:$yes"
  say "Not set:$no"
  if [ "$(stat -Lc %a "$ENV_FILE" | tail -c 2)" = 0 ]; then
    say "Other users of this machine can read the settings file: no"
  else
    say "Other users of this machine can read the settings file: YES"
  fi
}

web_server_limit() {
  local file found files
  if [ ! -d /etc/nginx ]; then
    say "NGINX is not installed here"
    return 0
  fi
  files="$(find -L /etc/nginx/nginx.conf /etc/nginx/conf.d /etc/nginx/sites-enabled /etc/nginx/sites-dietpi -type f 2>/dev/null)"
  while read -r file; do
    if [ ! -r "$file" ]; then
      say "One file skipped: this user can't read it"
      continue
    fi
    found="$(grep -oE '^[[:space:]]*client_max_body_size[[:space:]]+[0-9]+[kKmMgG]?' "$file" | awk '{print $2}' | sort -u | paste -sd' ')"
    if grep -q 'beara_bones' "$file"; then
      say "In this site's own file: ${found:-not there}"
    elif [ -n "$found" ]; then
      say "In another file ($(if [ "$file" = /etc/nginx/nginx.conf ]; then echo "NGINX's main one"; else echo "a different site or shared settings"; fi)): $found"
    fi
  done < <(printf '%s\n' "$files")
  say "If it is nowhere, NGINX refuses uploads over 1 MB. The site promises 25 MB"
  found="$(find /var/log/nginx -maxdepth 1 -name '*access.log*' ! -name '*.gz' -readable 2>/dev/null)"
  if [ -n "$found" ]; then
    printf '%s\n' "$found" | while read -r file; do limit 5 cat "$file"; done |
      awk 'match($0, /" [1-5][0-9][0-9] /) {c = substr($0, RSTART+2, 3); if (c == 413) big++; if (c == 502 || c == 504) gone++; n++}
        END {printf "  In the visits NGINX still has on record (%d): %d refused as too big, %d while the site did not answer\n", n, big, gone}'
  else
    say "Its record of visits: skipped (this user can't read it)"
  fi
}

# --- The database: counts only, read-only, and each question gets 8 seconds ---

query() {
  local host port name user password
  host="$(env_value DB_HOST)" port="$(env_value DB_PORT)" name="$(env_value DB_NAME)"
  user="$(env_value DB_USER)" password="$(env_value DB_PASSWORD)"
  case "${host:-127.0.0.1}" in 127.0.0.1 | localhost | ::1 | /*) ;; *) return 1 ;; esac # this machine only
  [ -n "$password" ] && export PGPASSWORD="$password"                                    # not on the command line
  PGCONNECT_TIMEOUT=3 PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=8s -c lock_timeout=1s' \
    limit 10 psql -X -w -A -t -q -v ON_ERROR_STOP=1 -F ' | ' \
    -h "${host:-127.0.0.1}" -p "${port:-5432}" -U "${user:-beara_bones}" -d "${name:-beara_bones}" \
    -c 'BEGIN TRANSACTION READ ONLY' -c "$1" -c 'COMMIT' 2>/dev/null
}

database() {
  local answer
  if ! have psql || ! answer="$(query "SELECT current_setting('server_version_num')::int / 10000 || '.' || current_setting('server_version_num')::int % 10000, pg_size_pretty(pg_database_size(current_database())), (SELECT count(*) FROM pg_database WHERE datname LIKE '%restore_test')")"; then
    say "skipped: can't sign in to the database as this user"
    return 0
  fi
  say "Version: ${answer%% | *}. Size: $(printf '%s' "$answer" | cut -d'|' -f2 | sed 's/^ *//; s/ *$//'). Scratch databases for the restore test: ${answer##* | }"
  say "Rows in each table:"
  query "SELECT schemaname || '.' || relname, (xpath('/row/c/text()', query_to_xml(format('SELECT count(*) AS c FROM %I.%I', schemaname, relname), false, true, '')))[1]::text::bigint AS n FROM pg_stat_user_tables WHERE schemaname IN ('public', 'serving') AND has_table_privilege(relid, 'SELECT') ORDER BY 1" |
    awk -F ' [|] ' '$2 == 0 {empty++; next} {printf "    %-46s %d\n", $1, $2} END {if (NR) printf "    and %d empty tables\n", empty; else print "    could not be counted"}'
}

refreshes() {
  local answer
  if [ -n "$ROOT" ] && [ -e "$ROOT/data/football/football.duckdb" ]; then
    say "The football warehouse file: $(size_mb "$ROOT/data/football/football.duckdb") MB"
  fi
  if ! answer="$(query "SELECT to_char(min(started_at) AT TIME ZONE 'Europe/Madrid', 'YYYY-MM-DD HH24:MI'), CASE WHEN min(source) IN ('timer', 'dagster', 'admin_button', 'admin_backfill', 'api_refresh', 'task', 'web', 'cli') THEN min(source) ELSE 'other' END, coalesce(round(extract(epoch FROM max(finished_at) - min(started_at)))::text, '?'), count(*) FILTER (WHERE status = 'SUCCESS'), count(*) FILTER (WHERE status = 'FAILED') FROM data_pipelinerun WHERE started_at > now() - interval '30 days' GROUP BY coalesce(batch_id::text, 'run ' || id) ORDER BY min(started_at) DESC LIMIT 7")"; then
    say "skipped: can't sign in to the database as this user"
    return 0
  fi
  say "The last refreshes (Spain time; the publishing time is separate, below):"
  printf '%s\n' "$answer" | awk -F ' [|] ' 'NF >= 5 {printf "    %s  started by %s, %s s, %d league-seasons worked, %d failed\n", $1, $2, $3, $4, $5; n++} END {if (!n) print "    none in 30 days"}'
  say "Days in the last 30 with failed runs (each run is one league and season):"
  query "SELECT to_char(started_at AT TIME ZONE 'Europe/Madrid', 'YYYY-MM-DD'), count(*), count(*) FILTER (WHERE status = 'FAILED'), count(*) FILTER (WHERE status = 'FAILED' AND jsonb_array_length(CASE WHEN jsonb_typeof(failures::jsonb) = 'array' THEN failures::jsonb ELSE '[]'::jsonb END) > 0) FROM data_pipelinerun WHERE started_at > now() - interval '30 days' GROUP BY 1 HAVING count(*) FILTER (WHERE status = 'FAILED') > 0 ORDER BY 1 DESC LIMIT 15" |
    awk -F ' [|] ' 'NF >= 4 {printf "    %s  %d runs, %d failed (%d with a failed check on record)\n", $1, $2, $3, $4; n++} END {if (!n) print "    none, or could not be read"}'
  say "The last times the tables were published:"
  query "SELECT to_char(finished_at AT TIME ZONE 'Europe/Madrid', 'YYYY-MM-DD HH24:MI'), round(seconds::numeric), round(dbt_seconds::numeric), round(copy_seconds::numeric, 1) FROM serving.publish_log ORDER BY id DESC LIMIT 5" |
    awk -F ' [|] ' 'NF >= 4 {printf "    %s  %s s (%s s calculating, %s s copying)\n", $1, $2, $3, $4}'
  say "Current seasons: $(query "SELECT 'August-May ' || coalesce(max(api_year) FILTER (WHERE is_current)::text, 'none') || ', calendar-year ' || coalesce(max(api_year) FILTER (WHERE is_current_calendar)::text, 'none') || ', newest listed ' || coalesce(max(api_year)::text, 'none') FROM data_season")"
}

# --- Errors and pages ---

errors() {
  local first
  if ! can_read_logs; then
    say "skipped: this user can't read the system's logs. sudo would help"
    return 0
  fi
  first="$(logs -o short-unix -n +1 2>/dev/null | head -n 1 | cut -d. -f1)"
  [[ "$first" =~ ^[0-9]+$ ]] || first="$(logs -o short-unix | head -n 1 | cut -d. -f1)"
  [[ "$first" =~ ^[0-9]+$ ]] && say "The logs that are left go back $(($(hours_since "$first") / 24)) days"
  say "Lines that report an error, in up to 7 days:"
  logs -o with-unit --since=-7d -u 'beara-*' | awk '
    match($0, /beara-[a-z-]+\.(service|timer|target)/) {
      unit = substr($0, RSTART, RLENGTH)
      if (unit !~ /^beara-(web|worker|refresh|dagster|dagster-code|dagster-daemon|dagster-web|offsite-backup|restore-test|self-deploy)\.(service|timer|target)$/) unit = "another beara-* service"
      seen[unit]
      if ($0 ~ /\]: *(ERROR|CRITICAL)|\]: *Traceback| - (ERROR|CRITICAL) - |Failed with result|Main process exited/) bad[unit]++
    }
    END {for (unit in seen) printf "    %-32s %d\n", unit, bad[unit]; if (!NR) print "    none of the services has a line in the logs"}' | sort
  # Reading the logs is cut off after 10 seconds, which would make the counts too low.
  [ "${PIPESTATUS[0]}" -eq 124 ] && say "The logs are too long to read in 10 seconds, so these counts are too low"
  return 0
}

pages() {
  local host base path answer via=()
  have curl || { say "skipped: curl is not installed" && return 0; }
  host="$(env_value ALLOWED_HOSTS)" && host="${host%%,*}" && host="${host#\*}" && host="${host#.}"
  base="$(env_value DEPLOY_HEALTH_URL)"
  # Only ever this machine, whatever the setting says.
  if [[ "$base" =~ ^http://(127\.0\.0\.1|localhost)(:[0-9]+)?/ ]]; then base="${base%/healthz*}"; else base=http://127.0.0.1:8001; fi
  if [ -S /run/beara-web/web.sock ]; then via=(--unix-socket /run/beara-web/web.sock); fi
  # -q ignores a .curlrc; nothing is followed, saved or sent through a proxy.
  ask() {
    limit 10 curl -q --silent --noproxy '*' --max-redirs 0 --max-time 8 ${via[@]+"${via[@]}"} \
      -H "Host: ${host:-localhost}" -H 'X-Forwarded-Proto: https' "$@"
  }
  answer="$(ask "$base/healthz" | grep -oE '"version": *"[0-9a-f]{7}' | tail -c 8)"
  say "Version that is answering: ${answer:-no answer}"
  say "Each page twice, straight from the site (before NGINX makes it smaller):"
  for path in /healthz / /about /data /data/how-it-works /data/api/season /learning/login/; do
    answer="$(ask -o /dev/null -w '%{http_code} %{time_total} ' "$base$path" && ask -o /dev/null -w '%{time_total} %{size_download}' "$base$path")"
    printf '%s\n' "$answer" | awk -v path="$path" 'NF == 4 {printf "    %-20s answer %s, %d ms then %d ms, %d KB\n", path, $1, $2*1000, $3*1000, ($4+1023)/1024; ok = 1} END {if (!ok) printf "    %-20s no answer\n", path}'
  done
}

# --- What other machines could reach ---

# Port numbers only: no addresses and no program names.
doors() {
  local open ssh="not found" files
  if have ss; then
    open="$(limit 5 ss -Hltn | awk '{print $4}' | grep -vE '^(127\.|\[::1\]|\[::ffff:127\.)' | sed 's/.*://' | sort -nu)"
    say "Ports that other machines on your network could reach (a firewall may still block them): $(printf '%s' "$open" | paste -sd' ')"
    if printf '%s\n' "$open" | grep -qx 3306; then
      say "The MariaDB port (3306): OPEN to the network"
    elif limit 5 ss -Hltn | grep -q ':3306 '; then
      say "The MariaDB port (3306): in use, but only from this machine"
    else
      say "The MariaDB port (3306): closed"
    fi
    if printf '%s\n' "$open" | grep -qx 5432; then say "The database port (5432): OPEN to the network"; else say "The database port (5432): not open to the network"; fi
  else
    say "Ports: skipped (the ss command is not installed)"
  fi
  if unit_active dropbear || pgrep -x dropbear >/dev/null; then
    if [ -r /etc/default/dropbear ] && grep -vE '^[[:space:]]*#' /etc/default/dropbear | grep -qE '(^|[^[:alnum:]])-[a-z]*[sg]([^[:alnum:]]|$)'; then
      ssh="Dropbear, passwords seem limited or off"
    else
      ssh="Dropbear, passwords are probably allowed"
    fi
  elif unit_active ssh || unit_active sshd || pgrep -x sshd >/dev/null; then
    files="$(limit 5 sshd -T 2>/dev/null | awk '$1 == "passwordauthentication" {print $2}')"
    [ -n "$files" ] || files="$(cat /etc/ssh/sshd_config.d/*.conf /etc/ssh/sshd_config 2>/dev/null | awk 'tolower($1) == "passwordauthentication" {print tolower($2); exit}')"
    ssh="OpenSSH, passwords allowed: ${files:-yes, unless a setting says otherwise}"
  fi
  say "Signing in over SSH: $ssh"
}

# --- Run them all ---

main() {
  echo "beara_bones health check, read-only, $(date '+%Y-%m-%d %H:%M %Z')"
  if [ "$(id -u)" = 0 ]; then say "Run by: the system's administrator"; else say "Run by: an ordinary user"; fi
  if [ -n "$ROOT" ]; then say "Project's folder: found"; else say "Project's folder: NOT found"; fi
  check "The machine" machine
  check "Memory" memory
  check "Disks" disks
  check "Heat and power" heat
  check "Services" services
  check "Scheduled jobs" jobs_and_timers
  check "Who runs the nightly refresh" who_refreshes
  check "Releases" releases
  check "The log of releases" deploy_log
  check "How long a release takes" deploy_times
  check "Backups" backups
  check "Times the database was stopped, 7 days" database_stops
  check "Settings, by name only" settings
  check "The largest upload NGINX accepts" web_server_limit
  check "What other machines could reach" doors
  check "Database" database
  check "Football refreshes" refreshes
  check "Errors" errors
  check "Pages" pages
  printf '\nFinished in %s seconds. Nothing was changed.\n' "$SECONDS"
}

main 2>/dev/null | scrub
