#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lance : sudo bash install-serveur.sh"; exit 1; }
cd "$(dirname "$0")"
apt-get install -y --no-install-recommends python3 iproute2 ieee-data curl rsync python3-cryptography
id ylab >/dev/null 2>&1 || useradd --system --no-create-home --shell /usr/sbin/nologin ylab
# Garde une copie de la version sans services ni IA, pour pouvoir revenir en arrière.
if [ -f /opt/ylab-monitor/server.py ] && [ ! -f /opt/ylab-monitor/ia.py ] && [ ! -e /opt/ylab-monitor.avant ]; then
  cp -a /opt/ylab-monitor /opt/ylab-monitor.avant
fi
mkdir -p /opt/ylab-monitor/web /var/lib/ylab-monitor
cp server.py services.py ia.py alertes.py allumage.py taches.py nuit.py internet.py domotique.py sauvegarde.py agent.py agent.ps1 install-agent.sh install-agent.ps1 /opt/ylab-monitor/
cp -r web/* /opt/ylab-monitor/web/
rm -rf /opt/ylab-monitor/lib; cp -r lib /opt/ylab-monitor/
[ -f /var/lib/ylab-monitor/config.json ] || YLAB_DATA=/var/lib/ylab-monitor python3 /opt/ylab-monitor/server.py setup

# --- Sauvegardes : sur quel disque ? Demandé une seule fois.
SAUV=/var/lib/ylab-sauvegarde
if [ ! -f $SAUV/config.json ]; then
  mapfile -t DISQUES < <(findmnt -rno TARGET -t ext4,xfs,btrfs | grep -Ev '^/(boot.*|var.*|home|usr.*|opt)?$' | sort || true)
  if [ ${#DISQUES[@]} -gt 0 ]; then
    echo; echo "Disques possibles pour les sauvegardes :"
    for d in "${DISQUES[@]}"; do echo "  $d   $(findmnt -no SIZE,AVAIL "$d" | awk '{print $1" au total, "$2" libres"}')   $(lsblk -no MODEL "$(lsblk -no PKNAME,PATH "$(findmnt -no SOURCE "$d")" 2>/dev/null | awk 'NF>1{print "/dev/"$1; exit}')" 2>/dev/null | head -1)"; done
    read -rp "Lequel ? [${DISQUES[0]}] (« non » pour ne pas sauvegarder) : " CHOIX || CHOIX=""
    CHOIX="${CHOIX:-${DISQUES[0]}}"
    if [ "$CHOIX" != non ]; then
      mountpoint -q "$CHOIX" || { echo "$CHOIX n'est pas un disque monté. Relance le script."; exit 1; }
      mkdir -p $SAUV; chmod 700 $SAUV
      DISQUE="$CHOIX" LECTEUR="${SUDO_USER:-root}" python3 - <<'PY2'
import json, os, secrets
fd = os.open("/var/lib/ylab-sauvegarde/config.json", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    json.dump({"disque": os.environ["DISQUE"], "lecteur": os.environ["LECTEUR"], "cle": secrets.token_hex(24)}, f, indent=2)
PY2
    fi
  else
    echo "Aucun disque de sauvegarde monté : relance ce script quand le DAS sera branché."
  fi
fi
if [ -f $SAUV/config.json ]; then
  mkdir -p /opt/ylab-sauvegarde; cp sauvegarde.py /opt/ylab-sauvegarde/
  python3 - <<'PY2'
import json, os
p = "/var/lib/ylab-monitor/config.json"
c = json.load(open(p))
c["sauvegarde"] = {"port": 8098, "cle": json.load(open("/var/lib/ylab-sauvegarde/config.json"))["cle"]}
fd = os.open(p + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
with os.fdopen(fd, "w") as f:
    json.dump(c, f, indent=2)
os.replace(p + ".tmp", p)
PY2
  cat > /etc/systemd/system/ylab-sauvegarde.service <<'UNIT'
[Unit]
Description=Y-LAB Sauvegarde (vers le DAS)
After=network-online.target local-fs.target
Wants=network-online.target
[Service]
ExecStart=/usr/bin/python3 /opt/ylab-sauvegarde/sauvegarde.py
Restart=always
RestartSec=10
Nice=15
IOSchedulingClass=idle
ProtectSystem=full
NoNewPrivileges=yes
[Install]
WantedBy=multi-user.target
UNIT
  systemctl daemon-reload
  systemctl enable ylab-sauvegarde >/dev/null 2>&1
  systemctl restart ylab-sauvegarde
  # Vaultwarden est maintenant sauvegardé avec le reste : son ancien minuteur de 3 h 30 ferait double emploi.
  if [ -x /usr/local/sbin/sauvegarde-coffre ] && systemctl is-enabled --quiet sauvegarde-coffre.timer 2>/dev/null; then
    systemctl disable --now sauvegarde-coffre.timer >/dev/null 2>&1
    echo "Vaultwarden : sa sauvegarde passe par le dashboard. Les anciennes copies restent en place."
  fi
fi
chown -R ylab:ylab /var/lib/ylab-monitor
chmod 700 /var/lib/ylab-monitor
cat > /usr/local/bin/ylab-setup <<'S'
#!/bin/sh
YLAB_DATA=/var/lib/ylab-monitor python3 /opt/ylab-monitor/server.py setup
chown -R ylab:ylab /var/lib/ylab-monitor
systemctl restart ylab-monitor
S
chmod 755 /usr/local/bin/ylab-setup
cat > /etc/systemd/system/ylab-monitor.service <<'UNIT'
[Unit]
Description=Y-LAB Monitor (dashboard)
After=network-online.target
Wants=network-online.target
[Service]
User=ylab
Environment=YLAB_DATA=/var/lib/ylab-monitor
ExecStart=/usr/bin/python3 /opt/ylab-monitor/server.py
Restart=always
RestartSec=5
StateDirectory=ylab-monitor
ProtectSystem=strict
ProtectHome=yes
NoNewPrivileges=yes
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable ylab-monitor >/dev/null 2>&1
systemctl restart ylab-monitor
sleep 2
systemctl is-active --quiet ylab-monitor || { journalctl -u ylab-monitor -n 20 --no-pager; exit 1; }
TOKEN=$(python3 -c "import json;print(json.load(open('/var/lib/ylab-monitor/config.json'))['token'])")
echo "Installation de l'agent sur cette machine…"
bash /opt/ylab-monitor/install-agent.sh http://127.0.0.1:8099 "$TOKEN"
[ ! -f $SAUV/config.json ] || systemctl is-active --quiet ylab-sauvegarde || { echo "Le service de sauvegarde ne démarre pas :"; journalctl -u ylab-sauvegarde -n 10 --no-pager; }
journalctl -u ylab-monitor -n 20 --no-pager -o cat | grep http | tail -1 || true
