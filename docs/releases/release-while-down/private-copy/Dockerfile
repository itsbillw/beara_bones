# The image of a private copy of the server, to try docs/deployment.md, "When the site is down", on.
# start.sh builds it: it brings the code as the build context "code" and, behind a proxy, the proxy's
# address and certificate. Neither of those two stays in the image.
#
# systemd, sudo, SSH, Postgres, the site and the self-deploy script are the real ones. Only GitHub and
# Telegram are stand-ins (outside.py, github). start.sh gives each copy passwords and keys of its own.
#
# Both images are named with their fingerprint, so that nobody can put another one under the name. It is
# that of the list for all kinds of processors. To renew one, type this with its name, and put the first
# "Digest" behind the name: docker buildx imagetools inspect ubuntu:24.04
FROM ubuntu:24.04@sha256:541f4bc68ba6724c7bbf055e3f8e9fd1be134f690a5521a22e7904249ed82f09

RUN --mount=type=secret,id=ca,mode=0444,required=false <<'SH'
set -eu
sources=/etc/apt/sources.list.d/ubuntu.sources
behind_proxy=/etc/apt/apt.conf.d/99behind-proxy
if [ -s /run/secrets/ca ]; then
  sed -i 's#http://#https://#' "$sources"
  echo 'Acquire::https::CAInfo "/run/secrets/ca";' > "$behind_proxy"
fi
apt-get -q update
DEBIAN_FRONTEND=noninteractive apt-get -q install -y --no-install-recommends \
  systemd systemd-sysv dbus libpam-systemd sudo openssh-server postgresql locales tzdata \
  git make curl ca-certificates openssl python3 less nano
rm -rf "$behind_proxy" /var/lib/apt/lists/* /etc/ssh/ssh_host_* /etc/update-motd.d /etc/legal
sed -i 's#https://#http://#' "$sources"
locale-gen en_US.UTF-8
echo 'LANG=en_US.UTF-8' > /etc/default/locale
ln -sf /usr/share/zoneinfo/Europe/Madrid /etc/localtime
printf 'PasswordAuthentication no\nPermitRootLogin no\n' > /etc/ssh/sshd_config.d/copy.conf
useradd --create-home --shell /bin/bash --groups sudo deploy
echo 'export UV_NO_DEV=1' >> /home/deploy/.profile
install -d -o deploy -g deploy /srv/beara_bones /srv/github /home/deploy/.local /home/deploy/.local/bin
install -o deploy -g deploy /dev/null /var/log/telegram
SH

# The packages, in a layer of their own: they change less often than the code.
USER deploy
WORKDIR /srv/beara_bones
ENV PATH=/home/deploy/.local/bin:$PATH
COPY --from=astral/uv:0.11.32@sha256:df4cae8f3a96d175e2e5f992e597550000edbe78fdc2594d5cd8de1a217f504c /uv /home/deploy/.local/bin/uv
COPY --from=code --chown=deploy:deploy pyproject.toml uv.lock .python-version ./
COPY --from=code --chown=deploy:deploy football/pyproject.toml football/
RUN --mount=type=secret,id=ca,mode=0444,required=false <<'SH'
set -eu
if [ -s /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca; fi
uv sync --quiet --locked --no-dev --no-install-workspace
UV_PROJECT_ENVIRONMENT=.venv-web uv sync --quiet --locked --no-default-groups --no-install-workspace
SH

COPY github visit outside.py /usr/local/bin/
COPY --from=code --chown=deploy:deploy . .
RUN --mount=type=secret,id=ca,mode=0444,required=false <<'SH'
set -eu
if [ -s /run/secrets/ca ]; then export SSL_CERT_FILE=/run/secrets/ca; fi
uv sync --quiet --locked --no-dev
make --silent web-env
# The code goes to the stand-in for GitHub, gets some history there, and comes back.
AGE=30000 github create "Move the site to its own repository"
AGE=20000 github merge "Say in the README where the data comes from" readme-data <<'CHANGE'
printf '\nThe football data comes from API-Football.\n' >> README.md
CHANGE
AGE=9000 github merge "Name the browsers the site is tried in" readme-browsers <<'CHANGE'
printf '\nThe site is tried in Chromium, on a computer and at the size of a phone.\n' >> README.md
CHANGE
git pull --quiet --ff-only /srv/github/example/site.git main
git fetch --quiet /srv/github/example/site.git main:refs/remotes/origin/main
git branch --quiet --set-upstream-to origin/main
SH

USER root
# Without a network, or the database would share its port with one on the computer that builds this.
RUN --network=none <<'SH'
set -eu
# `make deploy` finds every package in uv's cache, so a copy needs no network.
mkdir /etc/uv
echo 'offline = true' > /etc/uv/uv.toml

# The services and the password-free line, straight from the guide.
unit() {
  awk -v name="$1" 'index($0, "/etc/systemd/system/" name "`") { here = 1 }
    here && /```ini/ { on = 1; next } on && /```/ { exit } on' docs/deployment.md |
    sed 's/^   //' > "/etc/systemd/system/$1"
  test -s "/etc/systemd/system/$1"
}
unit beara-web.service
unit beara-self-deploy.service
unit beara-self-deploy.timer
grep -oE 'deploy ALL=\(root\) NOPASSWD: .*' docs/deployment.md > /etc/sudoers.d/beara-deploy
chmod 440 /etc/sudoers.d/beara-deploy
visudo --check --quiet
cat > /etc/systemd/system/outside.service <<'UNIT'
[Unit]
Description=Stand-in for GitHub and Telegram

[Service]
User=deploy
AmbientCapabilities=CAP_NET_BIND_SERVICE
ExecStart=/usr/bin/python3 /usr/local/bin/outside.py

[Install]
WantedBy=multi-user.target
UNIT

# The database with the demo league. start.sh gives its user a password of its own.
pg_conftool 16 main set port 5432
pg_ctlcluster 16 main start
secret=$(openssl rand -hex 16)
runuser -u postgres -- psql --quiet <<SQL
CREATE ROLE beara_bones LOGIN PASSWORD '$secret';
CREATE DATABASE beara_bones OWNER beara_bones ENCODING 'UTF8' LC_COLLATE 'en_US.UTF-8' LC_CTYPE 'en_US.UTF-8' TEMPLATE template0;
SQL
manage() {
  runuser -u deploy -- env DJANGO_SETTINGS_MODULE=beara_bones.settings.prod DJANGO_SECRET_KEY="$secret" \
    ALLOWED_HOSTS=example.com DB_NAME=beara_bones DB_USER=beara_bones DB_PASSWORD="$secret" \
    .venv/bin/python beara_bones/manage.py "$@"
}
manage migrate --verbosity 0
manage seed_demo_football --force
manage collectstatic --noinput --verbosity 0
pg_ctlcluster 16 main stop
SH

# stop.sh finds the image by this, also when a newer one has taken its name.
LABEL beara-private-copy-image=yes
STOPSIGNAL SIGRTMIN+3
CMD ["/lib/systemd/systemd"]
