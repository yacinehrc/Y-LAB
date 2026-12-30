#!/bin/bash
set -euo pipefail
HP=${1:-}; NOM_HP=${2:-}; D=${D:-/opt/gatus}; PORT=8080
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
[ -n "$HP" ] && [ -n "$NOM_HP" ] || { echo "Usage : sudo bash gatus.sh XX.XX.XX.XX NOM_DU_HP_DANS_TAILSCALE"; exit 1; }
if ! command -v docker >/dev/null; then
  echo "== Installation de Docker"
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends docker.io docker-cli apparmor curl python3 ca-certificates >/dev/null
fi
NOM=$(tailscale status --json 2>/dev/null | python3 -c 'import json,sys
nom = sys.argv[1].lower() + "."
d = json.load(sys.stdin)
print(next((p["DNSName"].rstrip(".") for p in (d.get("Peer") or {}).values() if p["DNSName"].lower().startswith(nom)), ""))' "$NOM_HP" || true)
[ -n "$NOM" ] || echo "Le HP n'est pas visible par Tailscale : Vaultwarden et Y-Drive ne seront pas testes"

mkdir -p "$D/config" "$D/donnees"
if [ ! -s "$D/env" ]; then
  echo "Colle le lien du webhook Discord (il reste invisible), puis Entree :"
  read -rs LIEN; echo
  [[ "$LIEN" =~ ^https://((ptb|canary)\.)?discord(app)?\.com/api/webhooks/[0-9]+/[A-Za-z0-9_-]+$ ]] || { echo "Ce n'est pas un lien de webhook Discord"; exit 1; }
  CODE=$(curl -s -o /dev/null -w '%{http_code}' -H 'Content-Type: application/json' -d '{"content":"Gatus est installe sur le Dell Wyse."}' "$LIEN" || true)
  [ "$CODE" = 204 ] || { echo "Discord refuse ce lien (code $CODE)"; exit 1; }
  (umask 077; echo "DISCORD=$LIEN" > "$D/env")
  echo "Message de test envoye sur Discord"
fi

{
cat <<YAML
web:
  port: $PORT
storage:
  type: sqlite
  path: /data/gatus.db
ui:
  title: "Y-LAB | Etat des services"
  header: "Y-LAB"
connectivity:
  checker:
    target: 1.1.1.1:53
    interval: 60s
alerting:
  discord:
    webhook-url: "\${DISCORD}"
    title: "Gatus (Dell Wyse)"
    default-alert:
      failure-threshold: 3
      success-threshold: 2
      send-on-resolved: true
endpoints:
  - name: HP EliteDesk
    group: Machines
    url: "tcp://$HP:22"
    interval: 60s
    conditions: ["[CONNECTED] == true"]
    alerts:
      - type: discord
        description: "Le HP ne repond plus : tous les services sont coupes"
  - name: Y-LAB Monitor
    group: Services
    url: "http://127.0.0.1:8099/"
    interval: 60s
    conditions: ["[CONNECTED] == true", "[STATUS] < 500"]
    alerts:
      - type: discord
        description: "Le dashboard ne repond plus, il ne peut donc plus envoyer ses propres alertes"
YAML
service() { printf '  - name: %s\n    group: Services\n    url: "%s"\n    interval: 120s\n    conditions: ["[CONNECTED] == true", "[STATUS] < 500"]\n' "$1" "$2"; }
service Jellyfin "http://$HP:8096/health"
service qBittorrent "http://$HP:8200/"
service "Open WebUI" "http://$HP:3080/"
if [ -n "$NOM" ]; then
  service Vaultwarden "https://$NOM:8444/alive"
  service Y-Drive "https://$NOM:8445/health"
fi
} > "$D/config/config.yaml"

echo "== Demarrage de Gatus"
docker pull -q ghcr.io/twin/gatus:v5.38.0
docker rm -f gatus >/dev/null 2>&1 || true
docker run -d --name gatus --restart always --network host --env-file "$D/env" --log-opt max-size=5m --log-opt max-file=2 -v "$D/config:/config:ro" -v "$D/donnees:/data" ghcr.io/twin/gatus:v5.38.0 >/dev/null
for _ in $(seq 30); do curl -sf -m 3 "http://127.0.0.1:$PORT/health" >/dev/null && break; sleep 2; done
curl -sf -m 3 "http://127.0.0.1:$PORT/health" >/dev/null || { docker logs --tail 20 gatus; exit 1; }
sleep 15
curl -s "http://127.0.0.1:$PORT/api/v1/endpoints/statuses" | python3 -c 'import json,sys
for e in json.load(sys.stdin):
    r = e.get("results") or []
    print("  ", "OK    " if r and r[-1]["success"] else "ECHEC " if r else "attente", e["name"])'
echo; echo "Pret : http://$(hostname -I | awk '{print $1}'):$PORT"
