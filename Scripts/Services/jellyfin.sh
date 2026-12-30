#!/bin/bash
set -euo pipefail
NOM=jellyfin; PORT=8096; MEDIA=/srv/stockage/media
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
[ $# = 1 ] && id "$1" >/dev/null 2>&1 || { echo "Usage : sudo bash jellyfin.sh USER"; exit 1; }
GROUPE=$(id -gn "$1")
mountpoint -q /srv/stockage || { echo "Le DAS n'est pas monte"; exit 1; }
if ! incus info "$NOM" >/dev/null 2>&1; then
  if ss -Hltn "sport = :$PORT" | grep . >/dev/null; then echo "Le port $PORT est deja utilise"; exit 1; fi
  echo "== Creation du conteneur"
  incus launch images:debian/13 "$NOM" -c limits.memory=2GiB -c boot.autostart=true
fi
for d in "$MEDIA" "$MEDIA/films" "$MEDIA/series"; do
  [ -d "$d" ] || install -d -o "$1" -g "$GROUPE" -m 755 "$d"
done
incus config device get "$NOM" media path >/dev/null 2>&1 || incus config device add "$NOM" media disk source="$MEDIA" path=/media readonly=true
for _ in $(seq 30); do incus exec "$NOM" -- getent hosts repo.jellyfin.org >/dev/null 2>&1 && break; sleep 2; done

if ! incus exec "$NOM" -- test -x /usr/bin/jellyfin; then
  echo "== Installation de Jellyfin (quelques minutes)"
  incus exec "$NOM" --env DEBIAN_FRONTEND=noninteractive -- bash -s <<'DEDANS'
set -euo pipefail
apt-get update -qq
apt-get install -y -qq curl gnupg ca-certificates >/dev/null
install -d /etc/apt/keyrings
curl -fsSL https://repo.jellyfin.org/jellyfin_team.gpg.key | gpg --dearmor --yes -o /etc/apt/keyrings/jellyfin.gpg
cat > /etc/apt/sources.list.d/jellyfin.sources <<'DEPOT'
Types: deb
URIs: https://repo.jellyfin.org/debian
Suites: trixie
Components: main
Architectures: amd64
Signed-By: /etc/apt/keyrings/jellyfin.gpg
DEPOT
apt-get update -qq
apt-get install -y -qq jellyfin >/dev/null
DEDANS
fi

if [ -e /dev/dri/renderD128 ] && ! incus config device get "$NOM" gpu type >/dev/null 2>&1; then
  echo "== Acceleration video Intel"
  incus exec "$NOM" -- sh -c 'getent group render >/dev/null || groupadd -r render; usermod -aG render jellyfin'
  GID=$(incus exec "$NOM" -- getent group render | cut -d: -f3)
  incus config device add "$NOM" gpu gpu gid="$GID"
fi
incus exec "$NOM" -- systemctl enable jellyfin >/dev/null 2>&1
incus exec "$NOM" -- systemctl restart jellyfin
incus config device get "$NOM" web listen >/dev/null 2>&1 || incus config device add "$NOM" web proxy listen=tcp:0.0.0.0:$PORT connect=tcp:127.0.0.1:$PORT

for _ in $(seq 40); do
  if curl -sf -m 3 "http://127.0.0.1:$PORT/health" >/dev/null; then
    incus exec "$NOM" -- sh -c 'ls /media >/dev/null' && echo "Dossier des films accessible"
    incus exec "$NOM" -- test -e /dev/dri/renderD128 && echo "Puce video accessible" || echo "Pas de puce video : lecture sans acceleration"
    echo; echo "Pret : http://$(hostname -I | awk '{print $1}'):$PORT"; exit 0
  fi
  sleep 3
done
incus exec "$NOM" -- journalctl -u jellyfin -n 20 --no-pager; exit 1
