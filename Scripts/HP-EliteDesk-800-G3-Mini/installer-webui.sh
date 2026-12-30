#!/bin/bash
set -euo pipefail
PORT=${1:-3080}
NOM=openwebui
VERSION=0.14.3

[[ $PORT =~ ^[0-9]+$ ]] || { echo "Port invalide : $PORT"; exit 1; }
incus list >/dev/null || { echo "Incus ne repond pas. Essaie avec sudo."; exit 1; }
if incus info "$NOM" >/dev/null 2>&1; then
    echo "Le conteneur $NOM existe deja. Pour repartir de zero (efface les discussions) :"
    echo "   incus delete -f $NOM"
    exit 1
fi
if ss -Hltn "sport = :$PORT" | grep . >/dev/null; then
    echo "Le port $PORT est deja utilise. Relance avec un autre : bash $0 3081"
    exit 1
fi
systemctl is-active --quiet ia-reveil || { echo "Le relais ia-reveil ne tourne pas."; exit 1; }
PONT=$(incus network get incusbr0 ipv4.address | cut -d/ -f1)

echo "== 1/4 Creation du conteneur"
incus launch images:debian/13 "$NOM" -c limits.memory=4GiB -c boot.autostart=true
for i in $(seq 30); do
    incus exec "$NOM" -- getent hosts pypi.org >/dev/null 2>&1 && break
    [ "$i" -lt 30 ] || { echo "Le conteneur n'a pas acces a internet."; exit 1; }
    sleep 2
done

echo "== 2/4 Installation d'Open WebUI (plusieurs minutes)"
incus exec "$NOM" --env VERSION="$VERSION" --env PONT="$PONT" -- bash -s <<'DEDANS'
set -euo pipefail
export DEBIAN_FRONTEND=noninteractive HOME=/root
apt-get update -qq
apt-get install -y -qq curl ca-certificates openssl >/dev/null
curl -LsSf https://astral.sh/uv/install.sh | env UV_INSTALL_DIR=/usr/local/bin UV_NO_MODIFY_PATH=1 sh
export UV_PYTHON_INSTALL_DIR=/opt/python
uv venv --python 3.11 /opt/open-webui
uv pip install --python /opt/open-webui/bin/python --torch-backend cpu "open-webui==$VERSION"
uv cache clean >/dev/null 2>&1 || true
useradd --system --home-dir /var/lib/open-webui --create-home --shell /usr/sbin/nologin webui
umask 077
cat > /etc/open-webui.env <<CONF
DATA_DIR=/var/lib/open-webui/data
HOME=/var/lib/open-webui
OLLAMA_BASE_URL=http://$PONT:11435
ENABLE_OPENAI_API=False
DEFAULT_MODELS=qwen3.5:9b
DEFAULT_LOCALE=fr-FR
AIOHTTP_CLIENT_TIMEOUT=900
ENABLE_TITLE_GENERATION=False
ENABLE_TAGS_GENERATION=False
ENABLE_FOLLOW_UP_GENERATION=False
ENABLE_AUTOCOMPLETE_GENERATION=False
WEBUI_SECRET_KEY=$(openssl rand -hex 32)
CONF
umask 022
cat > /etc/systemd/system/open-webui.service <<'UNIT'
[Unit]
Description=Open WebUI
Wants=network-online.target
After=network-online.target

[Service]
User=webui
WorkingDirectory=/var/lib/open-webui
EnvironmentFile=/etc/open-webui.env
ExecStart=/opt/open-webui/bin/open-webui serve --host 127.0.0.1 --port 8080
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload
systemctl enable --now open-webui
DEDANS

echo "== 3/4 Acces depuis le reseau"
incus config device add "$NOM" web proxy listen=tcp:0.0.0.0:"$PORT" connect=tcp:127.0.0.1:8080
if incus exec "$NOM" -- curl -sf -m 10 "http://$PONT:11435/api/tags" >/dev/null; then
    echo "Le conteneur joint le relais."
else
    echo "ATTENTION : le conteneur ne joint pas le relais (pare-feu du serveur ?)."
fi

echo "== 4/4 Premier demarrage"
for i in $(seq 100); do
    if curl -sf -m 3 "http://127.0.0.1:$PORT/health" >/dev/null; then
        echo "Open WebUI est pret : http://$(hostname -I | awk '{print $1}'):$PORT"
        exit 0
    fi
    sleep 3
done
echo "Open WebUI ne repond pas encore. Journal :"
incus exec "$NOM" -- journalctl -u open-webui -n 20 --no-pager
exit 1
