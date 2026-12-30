#!/bin/bash
set -euo pipefail
export LC_ALL=C.UTF-8
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo."; exit 1; }
FICHIER=$(realpath -m "${2:-.}")
cd "$(dirname "$0")"
DATA=/var/lib/ylab-monitor; SAUV=/var/lib/ylab-sauvegarde/config.json; RELAIS=/etc/default/ia-reveil; AGENT=/etc/ylab-agent.env
IPV4='^[0-9]+(\.[0-9]+){3}$'
moi() { ip -4 route get "$1" | grep -oP 'src \K\S+'; }
pare_feu() { if command -v ufw >/dev/null && ufw status | grep "^Status: active" >/dev/null; then ufw allow from "$1" to any port "$2" proto tcp >/dev/null; echo "Pare-feu : port $2 ouvert pour $1."; fi; }
agent_vers() {
  [ -f $AGENT ] || return 0
  sed -i "s#^YLAB_SERVER=.*#YLAB_SERVER=$1#" $AGENT
  systemctl restart ylab-agent
}

case "${1:-}" in
depart)
  NEUF="${2:-}"; [[ "$NEUF" =~ $IPV4 ]] || { echo "Usage : sudo bash demenager.sh depart ADRESSE_DE_LA_NOUVELLE_MACHINE"; exit 1; }
  [ -f $DATA/config.json ] || { echo "Aucun dashboard sur cette machine."; exit 1; }
  ICI=$(moi "$NEUF"); [ "$ICI" != "$NEUF" ] || { echo "$NEUF est l'adresse de cette machine : donne celle de la nouvelle."; exit 1; }
  if [ -f $SAUV ]; then
    python3 - <<'PY' || { echo "Une sauvegarde est en cours : attends sa fin puis relance."; exit 1; }
import json, sys, urllib.request
c = json.load(open("/var/lib/ylab-sauvegarde/config.json"))
try:
    d = json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request("http://127.0.0.1:8098/etat", headers={"X-Cle": c["cle"]}), timeout=60))
except OSError:
    d = {"jobs": []}
sys.exit(any(j["state"] == "encours" for j in d["jobs"]))
PY
  fi
  SORTIE="$(getent passwd "${SUDO_USER:-root}" | cut -d: -f6)/ylab-demenagement.tar"
  echo "1/4 Arrêt du dashboard ici (ses fichiers restent en place)"
  systemctl disable --now ylab-monitor >/dev/null 2>&1
  echo "$NEUF" > /etc/ylab-deplace

  echo "2/4 Copie des réglages et de l'historique"
  T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
  cp -a $DATA "$T/ylab-monitor"
  rm -f "$T"/ylab-monitor/ylab.db*
  ICI="$ICI" NEUF="$NEUF" T="$T" python3 - <<'PY'
import json, os, re, sqlite3
ici, neuf, d = os.environ["ICI"], os.environ["NEUF"], os.environ["T"] + "/ylab-monitor"
a, b = sqlite3.connect("/var/lib/ylab-monitor/ylab.db"), sqlite3.connect(d + "/ylab.db")
a.backup(b)
if b.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
    raise SystemExit("La copie de l'historique est abîmée.")
r = b.execute("SELECT v FROM kv WHERE k='services'").fetchone()
if r:
    L = json.loads(r[0])
    for s in L:
        s["url"] = re.sub(r"//(127\.0\.0\.1|localhost)(?=[:/]|$)", "//" + ici, s["url"])
        s["url"] = s["url"].replace(f"//{ici}:8099", f"//{neuf}:8099")
    b.execute("UPDATE kv SET v=? WHERE k='services'", (json.dumps(L),))
    b.commit()
b.close()
p = d + "/config.json"
c = json.load(open(p))
if c.get("sauvegarde", {}).get("cle"):
    c["sauvegarde"]["hote"] = ici
ia = c.setdefault("ia", {})
if re.search(r"//(127\.0\.0\.1|localhost)", ia.get("url", "http://127.0.0.1")):
    ia["url"] = f"http://{ici}:11435"
json.dump(c, open(p, "w"), indent=2)
def secret(path, data):
    fd = os.open(path + ".tmp", os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w") as f:
        json.dump(data, f, indent=2)
    os.replace(path + ".tmp", path)
s = "/var/lib/ylab-sauvegarde/config.json"
if os.path.exists(s):
    x = json.load(open(s))
    x["autorises"] = [neuf]
    secret(s, x)
hook = c.get("discord", {}).get("hook")
if hook:
    secret("/etc/ylab-garde.json", {"url": f"http://{neuf}:8099/", "hook": hook})
PY
  (umask 077; rm -f "$SORTIE"; tar -cf "$SORTIE" -C "$T" ylab-monitor)
  chown "${SUDO_USER:-root}:" "$SORTIE"

  echo "3/4 Cette machine obéit maintenant à $NEUF pour la sauvegarde et l'IA"
  if [ -f $SAUV ]; then cp sauvegarde.py /opt/ylab-sauvegarde/; systemctl restart ylab-sauvegarde; pare_feu "$NEUF" 8098; fi
  if [ -f $RELAIS ]; then
    grep -q '^ALLOW=' $RELAIS || echo "ALLOW=127.0.0.0/8,10.0.0.0/8,172.16.0.0/12" >> $RELAIS
    grep "^ALLOW=" $RELAIS | grep -F "$NEUF/32" >/dev/null || sed -i "s#^ALLOW=.*#&,$NEUF/32#" $RELAIS
    systemctl restart ia-reveil; pare_feu "$NEUF" 11435
  fi
  if [ -d /opt/ylab-agent ]; then cp agent.py /opt/ylab-agent/; agent_vers "http://$NEUF:8099"; fi

  echo "4/4 Surveillance de $NEUF depuis cette machine"
  if [ -f /etc/ylab-garde.json ]; then
    install -D -m 755 garde.py /opt/ylab-garde/garde.py
    cat > /etc/systemd/system/ylab-garde.service <<'UNIT'
[Unit]
Description=Vérifie que le dashboard répond
After=network-online.target
[Service]
Type=oneshot
StateDirectory=ylab-garde
ExecStart=/usr/bin/python3 /opt/ylab-garde/garde.py
UNIT
    cat > /etc/systemd/system/ylab-garde.timer <<'UNIT'
[Unit]
Description=Vérifie que le dashboard répond
[Timer]
OnBootSec=5min
OnUnitActiveSec=2min
[Install]
WantedBy=timers.target
UNIT
    systemctl daemon-reload; systemctl enable --now ylab-garde.timer >/dev/null 2>&1; systemctl start ylab-garde.service || true
  else echo "Pas de Discord réglé : pas de surveillance."; fi
  echo; echo "Prêt : $SORTIE"
  echo "Ce fichier contient tes clés et tes réglages : ne le partage pas."
  echo "Pour annuler : sudo bash demenager.sh retour"
  ;;
arrivee)
  TAR="$FICHIER"; [ -f "$TAR" ] || { echo "Usage : sudo bash demenager.sh arrivee ylab-demenagement.tar"; exit 1; }
  if ! systemctl is-active --quiet ylab-monitor && ss -Hltn "sport = :8099" | grep . >/dev/null; then echo "Le port 8099 est déjà utilisé sur cette machine :"; ss -ltnp "sport = :8099"; exit 1; fi
  [ ! -f /etc/ylab-deplace ] || { echo "C'est l'ancienne machine, pas la nouvelle."; exit 1; }
  T=$(mktemp -d); trap 'rm -rf "$T"' EXIT
  tar -xf "$TAR" -C "$T" --no-same-owner
  python3 -c "import json,sys;json.load(open(sys.argv[1]))['token']" "$T/ylab-monitor/config.json" 2>/dev/null || { echo "Fichier de déménagement illisible."; exit 1; }
  systemctl stop ylab-monitor 2>/dev/null || true
  if [ -e $DATA ]; then mv $DATA "$DATA.avant-$(date +%Y%m%d-%H%M%S)"; echo "Un dashboard existait ici : ses réglages sont gardés à côté."; fi
  cp -a "$T/ylab-monitor" $DATA
  bash install-serveur.sh
  pare_feu 192.168.0.0/16 8099
  echo; echo "Vérifications :"
  python3 - <<'PY'
import json, socket, sqlite3, urllib.error, urllib.request
from urllib.parse import urlsplit
c = json.load(open("/var/lib/ylab-monitor/config.json"))
net = urllib.request.build_opener(urllib.request.ProxyHandler({}))
def test(name, url, head={}):
    try:
        r = net.open(urllib.request.Request(url, headers=head), timeout=60)
        print("  OK     " + name)
        return r.read()
    except (OSError, ValueError) as e:
        print(f"  ECHEC  {name} ({getattr(e, 'code', None) or getattr(e, 'reason', None) or type(e).__name__})")
test("Dashboard", f"http://127.0.0.1:{c['port']}/")
s = c.get("sauvegarde", {})
if s.get("hote"):
    raw = test("Sauvegarde sur " + s["hote"], f"http://{s['hote']}:{s['port']}/etat", {"X-Cle": s["cle"]})
    if raw and not json.loads(raw).get("mounted"):
        print("  ECHEC  Le disque de sauvegarde du DAS n'est pas monté")
test("Relais de l'IA", c.get("ia", {}).get("url", "http://127.0.0.1:11435") + "/")
r = sqlite3.connect("file:/var/lib/ylab-monitor/ylab.db?mode=ro", uri=True).execute("SELECT v FROM kv WHERE k='services'").fetchone()
bad = set()
for x in json.loads(r[0]) if r else []:
    h = urlsplit(x["url"]).hostname
    try:
        socket.gethostbyname(h)
    except (OSError, TypeError):
        bad.add(x["name"])
print("  OK     Adresses des services" if not bad else "  ECHEC  Adresse introuvable depuis cette machine : " + ", ".join(sorted(bad)))
PY
  rm -f "$TAR"
  echo; echo "Le dashboard est ici : http://$(hostname -I | awk '{print $1}'):8099"
  ;;
retour)
  [ -f /etc/ylab-deplace ] || { echo "Le dashboard n'a pas été déplacé depuis cette machine."; exit 1; }
  echo "Pense à arrêter l'autre : sudo systemctl disable --now ylab-monitor (sur $(cat /etc/ylab-deplace))"
  systemctl disable --now ylab-garde.timer >/dev/null 2>&1 || true
  rm -f /etc/ylab-deplace /etc/ylab-garde.json /etc/systemd/system/ylab-garde.*
  systemctl daemon-reload
  systemctl enable --now ylab-monitor >/dev/null 2>&1
  agent_vers http://127.0.0.1:8099
  echo "Le dashboard tourne de nouveau ici, avec ses réglages d'avant le déménagement."
  ;;
*) echo "Usage : sudo bash demenager.sh depart ADRESSE | arrivee FICHIER | retour"; exit 1;;
esac
