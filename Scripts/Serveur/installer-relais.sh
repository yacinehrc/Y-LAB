#!/bin/bash
set -euo pipefail
[ "$(id -u)" -eq 0 ] || { echo "Lance ce script avec sudo."; exit 1; }
[ $# -eq 2 ] || { echo "Usage : sudo bash installer-relais.sh IP_DU_PC MAC_DU_PC"; exit 1; }
[[ $1 =~ ^[0-9]+(\.[0-9]+){3}$ ]] || { echo "Adresse IP invalide : $1"; exit 1; }
[[ $2 =~ ^([0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$ ]] || { echo "Adresse MAC invalide : $2"; exit 1; }
command -v python3 >/dev/null || { apt-get update && apt-get install -y python3; }
cd "$(dirname "$0")"
install -D -m 755 ia_reveil.py /opt/ia-reveil/ia_reveil.py
cat > /etc/default/ia-reveil <<CONF
PC_IP=$1
PC_MAC=$2
BROADCAST=${1%.*}.255
PORT=11435
WAIT=240
CONF
cat > /etc/systemd/system/ia-reveil.service <<'UNIT'
[Unit]
Description=Relais IA : reveille le PC a la demande
Wants=network-online.target
After=network-online.target

[Service]
EnvironmentFile=/etc/default/ia-reveil
ExecStart=/usr/bin/python3 /opt/ia-reveil/ia_reveil.py
DynamicUser=yes
StateDirectory=ia-reveil
ProtectHome=yes
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable ia-reveil
systemctl restart ia-reveil
sleep 1
systemctl --no-pager --lines=3 status ia-reveil
