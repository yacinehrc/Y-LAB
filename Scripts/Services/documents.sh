#!/bin/bash
set -euo pipefail
NOM=documents; DOSSIER=/srv/stockage/documents; WEB=8445; BUREAU=8446
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
[ $# = 1 ] && id "$1" >/dev/null 2>&1 || { echo "Usage : sudo bash documents.sh USER"; exit 1; }
GROUPE=$(id -gn "$1")
mountpoint -q /srv/stockage || { echo "Le DAS n'est pas monte"; exit 1; }
HOTE=$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
[ -n "$HOTE" ] || { echo "Tailscale ne donne pas de nom"; exit 1; }
if ! incus info "$NOM" >/dev/null 2>&1; then
  OCCUPE=$(ss -Hltn "( sport = :8201 or sport = :8202 )")
  [ -z "$OCCUPE" ] || { echo "Le port 8201 ou 8202 est deja utilise"; exit 1; }
  echo "== Creation du conteneur"
  incus launch images:debian/13 "$NOM" -c security.nesting=true -c security.syscalls.intercept.mknod=true -c security.syscalls.intercept.setxattr=true -c limits.memory=4GiB -c boot.autostart=true
fi
for _ in $(seq 30); do incus exec "$NOM" -- getent hosts github.com >/dev/null 2>&1 && break; sleep 2; done

BASE=$(incus config get "$NOM" volatile.idmap.current | python3 -c 'import json,sys; print(next(m["Hostid"] for m in json.load(sys.stdin) if m["Isuid"] and m["Nsid"] == 0))')
mkdir -p "$DOSSIER"; chown "$((BASE + 900)):$GROUPE" "$DOSSIER"; chmod 2770 "$DOSSIER"
incus config device get "$NOM" docs path >/dev/null 2>&1 || incus config device add "$NOM" docs disk source="$DOSSIER" path=/documents

NOUVEAU=1; ! incus exec "$NOM" -- test -f /etc/fbq.env || NOUVEAU=0
MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(15))')
echo "== Installation de FileBrowser et Docker"
incus exec "$NOM" --env DEBIAN_FRONTEND=noninteractive --env HOTE="$HOTE" --env WEB=$WEB --env BUREAU=$BUREAU --env NOUVEAU=$NOUVEAU --env MDP="$MDP" -- bash -s <<'DEDANS'
set -euo pipefail
if ! command -v docker >/dev/null; then
  apt-get update -qq
  apt-get install -y -qq docker.io apparmor curl openssl ca-certificates >/dev/null
fi
id fbq >/dev/null 2>&1 || useradd --system --uid 900 --user-group --home-dir /var/lib/fbq --create-home --shell /usr/sbin/nologin fbq
if ! echo "f284e06101bfe2bc8f3a84baf4b51e7d7cb6cbe5ae606dcfb824871a6645b881  /usr/local/bin/filebrowser" | sha256sum -c --status 2>/dev/null; then
  curl -fsSL -o /tmp/filebrowser https://github.com/gtsteffaniak/filebrowser/releases/download/v2.1.1-stable/linux-amd64-filebrowser
  echo "f284e06101bfe2bc8f3a84baf4b51e7d7cb6cbe5ae606dcfb824871a6645b881  /tmp/filebrowser" | sha256sum -c --quiet
  install -m 755 /tmp/filebrowser /usr/local/bin/filebrowser; rm /tmp/filebrowser
fi
umask 077
if [ "$NOUVEAU" = 1 ]; then
  echo "FILEBROWSER_ONLYOFFICE_SECRET=$(openssl rand -hex 32)" > /etc/fbq.env
  echo "FILEBROWSER_ADMIN_PASSWORD=$MDP" > /etc/fbq-premier.env
fi
umask 022
cat > /etc/fbq.yaml <<REGLAGES
http:
  listen: "127.0.0.1"
  port: 8201
  externalUrl: "https://$HOTE:$WEB"
  internalUrl: "http://127.0.0.1:8201"
  trustProxyHeaders: true
  trustedProxies: ["127.0.0.1/32"]
server:
  database: {path: "/var/lib/fbq/fbq.sqlite"}
  cacheDir: "/var/lib/fbq/cache"
  sources:
    - path: "/documents"
      name: "Documents"
      config:
        defaultEnabled: true
auth:
  methods:
    password:
      enabled: true
      adminUsername: admin
      minLength: 10
      signup: false
frontend:
  name: "Y-LAB Documents"
  styling:
    customCSS: "/etc/fbq.css"
integrations:
  office:
    url: "https://$HOTE:$BUREAU"
    internalUrl: "http://127.0.0.1:80"
userDefaults:
  ui:
    locale: fr
REGLAGES
cat > /etc/fbq.css <<'STYLE'
body:has(iframe[name="frameEditor"]) .fab-button--top-center {
  top: auto !important;
  bottom: 2px !important;
  transform: translateX(-50%) !important;
  width: 21px !important;
  height: 21px !important;
  min-width: 0 !important;
  min-height: 0 !important;
  padding: 0 !important;
}
body:has(iframe[name="frameEditor"]) .fab-button--top-center i {
  font-size: 15px !important;
}
STYLE
cat > /etc/systemd/system/fbq.service <<'UNIT'
[Unit]
Description=FileBrowser Quantum
After=network-online.target
Wants=network-online.target
[Service]
User=fbq
UMask=0007
WorkingDirectory=/var/lib/fbq
EnvironmentFile=/etc/fbq.env
EnvironmentFile=-/etc/fbq-premier.env
ExecStart=/usr/local/bin/filebrowser -c /etc/fbq.yaml
Restart=on-failure
RestartSec=5
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable fbq >/dev/null 2>&1
systemctl restart fbq
PRET=0
for _ in $(seq 20); do curl -sf -m 3 http://127.0.0.1:8201/health >/dev/null && { PRET=1; break; }; sleep 2; done
[ "$PRET" = 1 ] || { journalctl -u fbq -n 20 --no-pager; exit 1; }
if [ -f /etc/fbq-premier.env ]; then sleep 3; rm /etc/fbq-premier.env; systemctl restart fbq; fi
runuser -u fbq -- sh -c 'touch /documents/.test && rm /documents/.test' && echo "Ecriture sur le DAS : OK"

echo "== ONLYOFFICE (gros telechargement, plusieurs minutes)"
docker pull -q onlyoffice/documentserver:10.0.0.1
docker rm -f -v onlyoffice >/dev/null 2>&1 || true
. /etc/fbq.env
JWT_SECRET=$FILEBROWSER_ONLYOFFICE_SECRET docker run -d --name onlyoffice --restart unless-stopped --network host -e JWT_ENABLED=true -e JWT_SECRET -e ALLOW_PRIVATE_IP_ADDRESS=true onlyoffice/documentserver:10.0.0.1 >/dev/null
echo "Demarrage d'ONLYOFFICE, patiente..."
for _ in $(seq 100); do [ "$(curl -s -m 5 http://127.0.0.1/healthcheck)" = true ] && { echo "ONLYOFFICE : OK"; exit 0; }; sleep 5; done
echo "ONLYOFFICE ne repond pas"; docker logs --tail 30 onlyoffice; exit 1
DEDANS

incus config device get "$NOM" web listen >/dev/null 2>&1 || incus config device add "$NOM" web proxy listen=tcp:127.0.0.1:8201 connect=tcp:127.0.0.1:8201
incus config device get "$NOM" bureau listen >/dev/null 2>&1 || incus config device add "$NOM" bureau proxy listen=tcp:127.0.0.1:8202 connect=tcp:127.0.0.1:80
tailscale serve --bg --https=$WEB http://127.0.0.1:8201 >/dev/null
tailscale serve --bg --https=$BUREAU http://127.0.0.1:8202 >/dev/null
echo; free -h | head -2
echo; echo "Pret : https://$HOTE:$WEB   (utilisateur : admin)"
if [ "$NOUVEAU" = 1 ]; then echo "Mot de passe : $MDP"; else echo "Mot de passe : inchange"; fi
