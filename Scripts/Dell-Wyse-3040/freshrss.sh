#!/bin/bash
set -euo pipefail
D=${D:-/opt/freshrss}; PORT=8081; HTTPS=8448; COMPTE=${1:-}
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
[[ "$COMPTE" =~ ^[A-Za-z0-9]+$ ]] || { echo "Usage : sudo bash freshrss.sh USER"; exit 1; }
if ! command -v docker >/dev/null; then
  echo "== Installation de Docker"
  apt-get update -qq
  DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends docker.io docker-cli apparmor curl python3 ca-certificates >/dev/null
fi
HOTE=$(tailscale status --json | python3 -c 'import json,sys; print(json.load(sys.stdin)["Self"]["DNSName"].rstrip("."))')
[ -n "$HOTE" ] || { echo "Tailscale ne donne pas de nom"; exit 1; }
mkdir -p "$D/data" "$D/extensions"
cat > "$D/veille.opml" <<'OPML'
<?xml version="1.0" encoding="UTF-8"?>
<opml version="2.0">
<head><title>Veille</title></head>
<body>
<outline text="Actualité informatique">
<outline type="rss" text="Le Monde Informatique" xmlUrl="https://www.lemondeinformatique.fr/flux-rss/thematique/toutes-les-actualites/rss.xml"/>
<outline type="rss" text="Next" xmlUrl="https://next.ink/feed/"/>
</outline>
<outline text="Développement">
<outline type="rss" text="PHP" xmlUrl="https://www.php.net/feed.atom"/>
<outline type="rss" text="React" xmlUrl="https://react.dev/rss.xml"/>
<outline type="rss" text="MDN" xmlUrl="https://developer.mozilla.org/en-US/blog/rss.xml"/>
<outline type="rss" text="GitHub" xmlUrl="https://github.blog/feed/"/>
</outline>
<outline text="Sécurité et système">
<outline type="rss" text="IT-Connect" xmlUrl="https://www.it-connect.fr/feed/"/>
</outline>
</body>
</opml>
OPML
echo "== FreshRSS"
docker pull -q freshrss/freshrss:1.31.1
docker rm -f freshrss >/dev/null 2>&1 || true
docker run -d --name freshrss --restart always --log-opt max-size=5m --log-opt max-file=2 --memory 512m -p 127.0.0.1:$PORT:80 -e TZ=Europe/Paris -e CRON_MIN=7,37 -v "$D/data:/var/www/FreshRSS/data" -v "$D/extensions:/var/www/FreshRSS/extensions" -v "$D/veille.opml:/tmp/veille.opml:ro" freshrss/freshrss:1.31.1 >/dev/null
for _ in $(seq 40); do curl -sf -m 3 -o /dev/null "http://127.0.0.1:$PORT/i/" && break; sleep 2; done
cli() { docker exec --user www-data -w /var/www/FreshRSS freshrss php "$@"; }
MDP=""
if [ ! -f "$D/data/config.php" ]; then
  cli cli/do-install.php --default-user "$COMPTE" --auth-type form --environment production --base-url "https://$HOTE:$HTTPS" --language fr --title "Veille Y-LAB" --db-type sqlite
fi
if [ ! -d "$D/data/users/$COMPTE" ]; then
  MDP=$(python3 -c 'import secrets; print(secrets.token_urlsafe(15))')
  cli cli/create-user.php --user "$COMPTE" --password "$MDP" --language fr --no-default-feeds
  cli cli/import-for-user.php --user "$COMPTE" --filename /tmp/veille.opml
  echo "Premiere lecture des flux..."
  cli cli/actualize-user.php --user "$COMPTE" || echo "Certains flux seront relus plus tard"
fi
curl -sf -m 5 -o /dev/null "http://127.0.0.1:$PORT/i/" || { docker logs --tail 20 freshrss; exit 1; }
tailscale serve --bg --https=$HTTPS "http://127.0.0.1:$PORT" >/dev/null
echo; free -h | head -2
echo; echo "Pret : https://$HOTE:$HTTPS   (utilisateur : $COMPTE)"
if [ -n "$MDP" ]; then echo "Mot de passe : $MDP"; else echo "Mot de passe : inchange"; fi
