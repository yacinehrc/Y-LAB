#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lance en root"; exit 1; }
cat > /etc/modprobe.d/wyse3040.conf <<'E'
blacklist dw_dmac_core
install dw_dmac /bin/true
install dw_dmac_core /bin/true
E
update-initramfs -u
apt-get update && apt-get full-upgrade -y
apt-get install -y sudo curl ca-certificates unattended-upgrades
mkdir -p /etc/systemd/journald.conf.d
printf '[Journal]\nSystemMaxUse=50M\n' > /etc/systemd/journald.conf.d/taille.conf
systemctl restart systemd-journald
echo 'APT::Periodic::Update-Package-Lists "1"; APT::Periodic::Unattended-Upgrade "1";' > /etc/apt/apt.conf.d/20auto-upgrades
