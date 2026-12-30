#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
export DEBIAN_FRONTEND=noninteractive
QUI=${SUDO_USER:-root}
echo "== Installation de Caddy et de cloudflared"
apt-get update -qq
apt-get install -y -qq caddy curl rsync ca-certificates >/dev/null
mkdir -p /usr/share/keyrings
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg > /usr/share/keyrings/cloudflare-main.gpg
echo "deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main" > /etc/apt/sources.list.d/cloudflared.list
apt-get update -qq
apt-get install -y -qq cloudflared >/dev/null
echo 'Unattended-Upgrade::Origins-Pattern { "site=pkg.cloudflare.com"; };' > /etc/apt/apt.conf.d/52cloudflared

echo "== Serveur web, visible seulement par le tunnel"
mkdir -p /etc/caddy/sites /srv/sites
chown "$QUI:$QUI" /srv/sites; chmod 755 /srv/sites
cat > /etc/caddy/Caddyfile <<'E'
{
	admin localhost:2019
	auto_https off
}
(commun) {
	encode gzip
	header {
		X-Content-Type-Options nosniff
		Referrer-Policy strict-origin-when-cross-origin
		X-Frame-Options SAMEORIGIN
		-Server
	}
	@cache path .* */.*
	respond @cache 404
}
http://:8088 {
	bind 127.0.0.1
	respond "Site inconnu" 404
}
import /etc/caddy/sites/*.caddy
E
cat > /usr/local/sbin/site <<'E'
#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
CONF=${CONF:-/etc/caddy}; SITES=${SITES:-/srv/sites}
aide() { echo "sudo site ajouter nom.domaine.fr | sudo site retirer nom.domaine.fr | sudo site liste"; exit 1; }
A=${1:-}; S=${2:-}
if [ "$A" = liste ]; then
  for f in "$CONF"/sites/*.caddy; do [ -e "$f" ] || { echo "Aucun site"; break; }; n=$(basename "$f" .caddy); echo "$n  ($(find "$SITES/$n" -type f | wc -l) fichiers)"; done; exit 0
fi
[[ "$S" =~ ^([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z]{2,}$ ]] || aide
F="$CONF/sites/$S.caddy"
case "$A" in
  ajouter)
    mkdir -p "$SITES/$S"
    [ -n "$(ls -A "$SITES/$S")" ] || printf '<!doctype html><html lang="fr"><meta charset="utf-8"><title>%s</title><h1>%s</h1><p>En ligne depuis le Dell Wyse.</p></html>\n' "$S" "$S" > "$SITES/$S/index.html"
    chown -R "${SUDO_USER:-root}": "$SITES/$S"
    cat > "$F" <<SITE
http://$S:8088 {
	bind 127.0.0.1
	import commun
	root * $SITES/$S
	try_files {path} {path}/index.html /index.html
	file_server
}
SITE
    ;;
  retirer) rm -f "$F"; echo "Les fichiers restent dans $SITES/$S" ;;
  *) aide ;;
esac
if ! caddy validate --config "$CONF/Caddyfile" --adapter caddyfile >/tmp/caddy-test 2>&1; then rm -f "$F"; tail -3 /tmp/caddy-test; exit 1; fi
systemctl reload caddy
echo "OK : $A $S"
E
chmod 755 /usr/local/sbin/site
caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1 || { caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile; exit 1; }
systemctl enable caddy >/dev/null 2>&1; systemctl restart caddy

if [ ! -s /etc/cloudflared/env ]; then
  echo; echo "Colle le jeton du tunnel Cloudflare, ou toute la commande donnee par Cloudflare (invisible) :"
  read -rs LIGNE; echo
  JETON=$(grep -oE 'eyJ[A-Za-z0-9_=+/-]{80,}' <<< "$LIGNE" | head -1 || true)
  [ -n "$JETON" ] || { echo "Je ne trouve pas de jeton dans ce texte"; exit 1; }
  mkdir -p /etc/cloudflared; (umask 077; echo "TUNNEL_TOKEN=$JETON" > /etc/cloudflared/env)
fi
cat > /etc/systemd/system/tunnel-sites.service <<'E'
[Unit]
Description=Tunnel Cloudflare des sites publics
After=network-online.target caddy.service
Wants=network-online.target
[Service]
Type=notify
TimeoutStartSec=60
EnvironmentFile=/etc/cloudflared/env
ExecStart=/usr/bin/cloudflared --no-autoupdate tunnel run
DynamicUser=yes
Restart=always
RestartSec=5
NoNewPrivileges=yes
ProtectSystem=strict
ProtectHome=yes
[Install]
WantedBy=multi-user.target
E
systemctl daemon-reload; systemctl enable tunnel-sites >/dev/null 2>&1
if systemctl restart tunnel-sites; then echo "Tunnel Cloudflare : OK"; else journalctl -u tunnel-sites -n 15 --no-pager -o cat; exit 1; fi
echo; echo "Pret. Ajoute un site avec : sudo site ajouter nom.domaine.fr"
