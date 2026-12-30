#!/bin/bash
set -euo pipefail
NOM=coffre; PORT=8222; HTTPS=8444
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
case "${1:-installer}" in installer) INSCRIPTION=true;; fermer) INSCRIPTION=false;; *) echo "installer ou fermer"; exit 1;; esac
HOTE=$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
[ -n "$HOTE" ] || { echo "Active MagicDNS dans Tailscale, puis relance"; exit 1; }

if ! incus info "$NOM" >/dev/null 2>&1; then
  echo "== Creation du conteneur"
  incus launch images:debian/13 "$NOM" -c security.nesting=true -c security.syscalls.intercept.mknod=true -c security.syscalls.intercept.setxattr=true -c limits.memory=1GiB -c boot.autostart=true
fi
for _ in $(seq 30); do incus exec "$NOM" -- getent hosts deb.debian.org >/dev/null 2>&1 && break; sleep 2; done

if ! incus exec "$NOM" -- sh -c 'command -v docker' >/dev/null 2>&1; then
  echo "== Installation de Docker"
  incus exec "$NOM" --env DEBIAN_FRONTEND=noninteractive -- sh -c 'apt-get update -qq && apt-get install -y -qq docker.io apparmor ca-certificates >/dev/null'
fi

echo "== Vaultwarden"
incus exec "$NOM" -- docker pull -q vaultwarden/server:1.38.0
incus exec "$NOM" -- docker rm -f vaultwarden >/dev/null 2>&1 || true
incus exec "$NOM" -- docker run -d --name vaultwarden --restart unless-stopped --network host -v /var/lib/vaultwarden:/data -e DOMAIN="https://$HOTE:$HTTPS" -e SIGNUPS_ALLOWED="$INSCRIPTION" -e INVITATIONS_ALLOWED=false -e ROCKET_ADDRESS=127.0.0.1 -e ROCKET_PORT="$PORT" vaultwarden/server:1.38.0 >/dev/null
incus config device get "$NOM" web listen >/dev/null 2>&1 || incus config device add "$NOM" web proxy listen=tcp:127.0.0.1:$PORT connect=tcp:127.0.0.1:$PORT

for _ in $(seq 30); do curl -sf -m 3 "http://127.0.0.1:$PORT/alive" >/dev/null && break; sleep 2; done
curl -sf -m 3 "http://127.0.0.1:$PORT/alive" >/dev/null || { incus exec "$NOM" -- docker logs --tail 20 vaultwarden; exit 1; }

echo "== Acces HTTPS par Tailscale"
tailscale serve --bg --https=$HTTPS "http://127.0.0.1:$PORT"
echo; echo "Pret : https://$HOTE:$HTTPS   (inscriptions ouvertes : $INSCRIPTION)"
