#!/bin/bash
set -euo pipefail
NOM=qbittorrent; PORT=8200; MEDIA=/srv/stockage/media
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
[ $# = 1 ] && id "$1" >/dev/null 2>&1 || { echo "Usage : sudo bash qbittorrent.sh USER"; exit 1; }
GROUPE=$(id -gn "$1")
mountpoint -q /srv/stockage || { echo "Le DAS n'est pas monte"; exit 1; }
[ -d "$MEDIA/films" ] || { echo "Installe d'abord Jellyfin"; exit 1; }
if ! incus info "$NOM" >/dev/null 2>&1; then
  OCCUPE=$(ss -Hltn "sport = :$PORT")
  [ -z "$OCCUPE" ] || { echo "Le port $PORT est deja utilise"; exit 1; }
  echo "== Creation du conteneur"
  incus launch images:debian/13 "$NOM" -c limits.memory=1GiB -c boot.autostart=true
fi
for _ in $(seq 30); do incus exec "$NOM" -- getent hosts deb.debian.org >/dev/null 2>&1 && break; sleep 2; done

echo "== Droits sur les dossiers"
BASE=$(incus config get "$NOM" volatile.idmap.current | python3 -c 'import json,sys; print(next(m["Hostid"] for m in json.load(sys.stdin) if m["Isuid"] and m["Nsid"] == 0))')
for d in films series telechargements; do
  mkdir -p "$MEDIA/$d"; chown "$((BASE + 900)):$GROUPE" "$MEDIA/$d"; chmod 2775 "$MEDIA/$d"
done
incus config device get "$NOM" media path >/dev/null 2>&1 || incus config device add "$NOM" media disk source="$MEDIA" path=/media

echo "== Installation de qBittorrent"
read -r MDP EMPREINTE < <(python3 -c 'import base64,hashlib,os,secrets
p, s = secrets.token_urlsafe(15), os.urandom(16)
print(p, base64.b64encode(s).decode() + ":" + base64.b64encode(hashlib.pbkdf2_hmac("sha512", p.encode(), s, 100000, 64)).decode())')
NOUVEAU=1; ! incus exec "$NOM" -- test -f /var/lib/qbt/qBittorrent/config/qBittorrent.conf || NOUVEAU=0
incus exec "$NOM" --env DEBIAN_FRONTEND=noninteractive --env PORT=$PORT --env EMPREINTE="$EMPREINTE" -- bash -s <<'DEDANS'
set -euo pipefail
if ! command -v qbittorrent-nox >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq --no-install-recommends qbittorrent-nox ca-certificates >/dev/null
fi
id qbt >/dev/null 2>&1 || useradd --system --uid 900 --user-group --home-dir /var/lib/qbt --create-home --shell /usr/sbin/nologin qbt
CONF=/var/lib/qbt/qBittorrent/config
if [ ! -f "$CONF/qBittorrent.conf" ]; then
  mkdir -p "$CONF"
  cat > "$CONF/qBittorrent.conf" <<REGLAGES
[BitTorrent]
Session\DefaultSavePath=/media/telechargements
Session\DisableAutoTMMByDefault=false
Session\DiskIOType=Posix

[LegalNotice]
Accepted=true

[Network]
PortForwardingEnabled=false

[Preferences]
General\Locale=fr
WebUI\Address=127.0.0.1
WebUI\LocalHostAuth=true
WebUI\Password_PBKDF2="@ByteArray($EMPREINTE)"
WebUI\Port=$PORT
WebUI\UseUPnP=false
REGLAGES
  echo '{"films":{"save_path":"/media/films"},"series":{"save_path":"/media/series"}}' > "$CONF/categories.json"
  chown -R qbt:qbt /var/lib/qbt
fi
cat > /etc/systemd/system/qbittorrent.service <<'UNIT'
[Unit]
Description=qBittorrent
Wants=network-online.target
After=network-online.target
[Service]
User=qbt
UMask=0002
ExecStart=/usr/bin/qbittorrent-nox --profile=/var/lib/qbt
Restart=on-failure
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable qbittorrent >/dev/null 2>&1
systemctl restart qbittorrent
DEDANS
incus config device get "$NOM" web listen >/dev/null 2>&1 || incus config device add "$NOM" web proxy listen=tcp:0.0.0.0:$PORT connect=tcp:127.0.0.1:$PORT
incus exec "$NOM" -- runuser -u qbt -- sh -c 'touch /media/films/.test && rm /media/films/.test' && echo "Ecriture sur le DAS : OK"

for _ in $(seq 20); do
  if curl -s -m 3 -o /dev/null "http://127.0.0.1:$PORT/"; then
    echo; echo "Pret : http://$(hostname -I | awk '{print $1}'):$PORT   (utilisateur : admin)"
    if [ "$NOUVEAU" = 1 ]; then echo "Mot de passe : $MDP"; else echo "Mot de passe : inchange"; fi
    exit 0
  fi
  sleep 2
done
incus exec "$NOM" -- journalctl -u qbittorrent -n 20 --no-pager; exit 1
