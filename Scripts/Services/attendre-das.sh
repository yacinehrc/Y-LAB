#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
cat > /usr/local/sbin/attendre-das <<'E'
#!/bin/bash
pret() { for d in /mnt/das1 /mnt/das2 /mnt/das3 /srv/stockage; do mountpoint -q "$d" || return 1; done; [ -d /srv/stockage/media ] && [ -d /srv/stockage/documents ]; }
until pret; do echo "J'attends le DAS"; sleep 10; done
incus admin waitready --timeout=600
for c in documents jellyfin qbittorrent; do
  for _ in 1 2 3; do
    [ "$(incus list "^$c\$" -c s -f csv)" = RUNNING ] && { echo "$c : en marche"; break; }
    incus start "$c" || sleep 10
  done
done
E
chmod 755 /usr/local/sbin/attendre-das
cat > /etc/systemd/system/attendre-das.service <<'E'
[Unit]
Description=Demarre les conteneurs quand le DAS est pret
After=incus.service
[Service]
ExecStart=/usr/local/sbin/attendre-das
[Install]
WantedBy=multi-user.target
E
for c in documents jellyfin qbittorrent; do incus config set "$c" boot.autostart=false; done
systemctl daemon-reload
systemctl enable --now attendre-das
