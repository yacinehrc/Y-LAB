#!/bin/bash
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "Lance avec sudo"; exit 1; }
mountpoint -q /srv/stockage || { echo "Le DAS n'est pas monte"; exit 1; }

cat > /usr/local/sbin/sauvegarde-coffre <<'SCRIPT'
#!/bin/bash
set -euo pipefail
umask 077
DEST=${DEST:-/srv/stockage/sauvegardes/coffre}
SRC=/var/lib/vaultwarden
JOURS=30
mountpoint -q /srv/stockage || { echo "DAS non monte, sauvegarde annulee"; exit 1; }
mkdir -p "$DEST"; chmod 700 "$DEST"
TMP=$(mktemp -d); trap 'rm -rf "$TMP"' EXIT
incus exec coffre -- sh -c "rm -f $SRC/db_*.sqlite3"
incus exec coffre -- docker exec vaultwarden /vaultwarden backup >/dev/null
incus exec coffre -- tar -C "$SRC" --exclude=./db.sqlite3 --exclude=./db.sqlite3-wal --exclude=./db.sqlite3-shm --exclude=./icon_cache -czf - . > "$TMP/coffre.tar.gz"
incus exec coffre -- sh -c "rm -f $SRC/db_*.sqlite3"
mkdir "$TMP/test"; tar -xzf "$TMP/coffre.tar.gz" -C "$TMP/test"
NB=$(python3 - "$TMP/test" <<'PY'
import glob, sqlite3, sys
f = glob.glob(sys.argv[1] + "/db_*.sqlite3")
if len(f) != 1: sys.exit("base absente de la sauvegarde")
c = sqlite3.connect(f[0])
if c.execute("PRAGMA integrity_check").fetchone()[0] != "ok": sys.exit("base abimee")
if not c.execute("SELECT COUNT(*) FROM users").fetchone()[0]: sys.exit("aucun compte dans la sauvegarde")
print(c.execute("SELECT COUNT(*) FROM ciphers").fetchone()[0])
PY
)
FICHIER="$DEST/coffre-$(date +%Y-%m-%d_%H%M%S).tar.gz"
cp "$TMP/coffre.tar.gz" "$FICHIER.tmp"; mv "$FICHIER.tmp" "$FICHIER"
find "$DEST" -name 'coffre-*.tar.gz' -mtime +$JOURS -delete
echo "Sauvegarde verifiee : $NB elements, $FICHIER"
SCRIPT
chmod 700 /usr/local/sbin/sauvegarde-coffre

echo "== Premiere sauvegarde"
/usr/local/sbin/sauvegarde-coffre
