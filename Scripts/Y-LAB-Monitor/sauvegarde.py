#!/usr/bin/env python3
"""Y-LAB Sauvegarde : garde plusieurs versions de chaque ordinateur sur un disque du DAS. Aucune dépendance Python.

  <disque>/Sauvegarde/<ordinateur>/<2026-12-26 03h00>/…

Un fichier inchangé d'une nuit à l'autre n'occupe la place qu'une fois (lien physique). Les fichiers appartiennent
à root : on les lit par le partage, mais un virus sur un PC ne peut ni les modifier ni les effacer.
Le dashboard commande par 127.0.0.1 avec une clé. Les autres PC déposent leurs fichiers avec un accès à usage unique."""
import datetime, grp, gzip, hmac, http.server, json, os, re, secrets, shutil, sqlite3, subprocess, threading, time
from pathlib import Path

CONF = Path(os.environ.get("YLAB_SAUVEGARDE", "/var/lib/ylab-sauvegarde/config.json"))
NAME = re.compile(r"[^/\\:*?\"<>|\x00-\x1f]{1,60}")
STAMP = re.compile(r"\d{4}-\d{2}-\d{2} \d{2}h\d{2}(?:-\d+)?")
VAULT = Path("/usr/local/sbin/sauvegarde-coffre")      # copie vérifiée de Vaultwarden, installée par sauvegarde-coffre.sh
TMP = ".en-cours"
SPARE = 0.05                    # part du disque toujours laissée libre
IDLE = 900                      # un PC muet aussi longtemps : sauvegarde interrompue
# Lisibles par le partage / réservés à root (mots de passe, clés)
DOCS = Path("/srv/stockage/documents")
COPIE = Path("/var/backups/ylab-documents")
SHOWN = ["/var/www", "/home", str(DOCS), "/srv", "/var/lib/gitea"]
SECRET = ["/etc", "/root", "/opt", "/usr/local", "/var/lib/ylab-monitor", "/var/lib/ylab-sauvegarde", "/var/lib/ia-reveil",
          "/var/lib/beszel*", "/var/lib/samba", "/var/spool/cron", "/var/lib/tailscale"]
SKIP = [".cache/", "__pycache__/", "node_modules/.cache/", ".npm/_cacache/", "lost+found/", "*.db-wal", "*.db-shm",
        "*.sqlite-wal", "*.sqlite-shm", "*.sqlite3-wal", "*.sqlite3-shm"]


class Stop(Exception):
    """Échec à montrer tel quel."""


def size(b):
    for u in ("o", "Ko", "Mo", "Go", "To"):
        if b < 1024 or u == "To":
            return f"{b:.1f} {u}".replace(".0 ", " ").replace(".", ",")
        b /= 1024


def expired(names, days, weeks):
    """Versions à effacer : on garde la dernière de chaque jour sur `days` jours, puis de chaque semaine sur `weeks` semaines."""
    keep, d, w = set(sorted(n for n in names if STAMP.fullmatch(n))[-3:]), [], []       # et toujours les 3 dernières
    for n in sorted((n for n in names if STAMP.fullmatch(n)), reverse=True):
        day = datetime.date.fromisoformat(n[:10])
        if day not in d and len(d) < days:
            d.append(day)
            keep.add(n)
        week = day.isocalendar()[:2]
        if week not in w and len(w) < weeks:
            w.append(week)
            keep.add(n)
    return [n for n in names if STAMP.fullmatch(n) and n not in keep]


class Job:
    def __init__(self, store, folder, days, weeks):
        self.store, self.folder, self.days, self.weeks = store, folder, days, weeks
        self.id, self.t0, self.last = secrets.token_hex(16), time.time(), time.time()
        self.state, self.msg, self.step = "encours", "", "Préparation"
        self.done = self.total = self.files = self.new = self.bytes = 0
        self.warn, self.lock, self.items, self.busy, self.local = [], threading.RLock(), None, 0, False
        self.parts = []                 # ce que contient la sauvegarde : [[nom, octets, précision]]
        self.base = store.root / folder
        self.tmp = self.base / TMP

    def begin(self):
        self.store.check()
        self.base.mkdir(parents=True, exist_ok=True)
        self.store.own(self.store.root, True)
        self.store.own(self.base, True)
        if self.tmp.exists():
            shutil.rmtree(self.tmp)
        self.tmp.mkdir()
        self.prev = max((p for p in self.base.iterdir() if STAMP.fullmatch(p.name)), default=None)

    def finish(self):
        with self.lock:
            if self.state != "encours":
                return
            self.store.check()
            name = n = time.strftime("%Y-%m-%d %Hh%M", time.localtime(self.t0))
            i = 2
            while (self.base / n).exists():
                n, i = f"{name}-{i}", i + 1
            infos = {"files": self.files, "new": self.new, "bytes": self.bytes, "secs": round(time.time() - self.t0), "warn": self.warn[:50], "parts": self.parts[:40]}
            (self.tmp / ".infos.json").write_text(json.dumps(infos), "utf-8")
            self.store.own(self.tmp, True)
            os.sync()
            self.tmp.rename(self.base / n)
            self.version = n
            # On n'efface d'anciennes versions qu'après une sauvegarde réussie.
            for old in expired([p.name for p in self.base.iterdir()], self.days, self.weeks):
                shutil.rmtree(self.base / old, ignore_errors=True)
            self.state = "partiel" if self.warn else "ok"
            self.msg = (f"{len(self.warn)} élément(s) non copié(s) : " + ", ".join(self.warn[:3]))[:400] if self.warn else ""
            self.step = "Terminé"
            print(f"{self.folder} : {self.state}, {self.files} fichiers, {size(self.bytes)} copiés {self.msg}", flush=True)

    def fail(self, why):
        with self.lock:
            if self.state != "encours":
                return
            self.state, self.msg, self.step = "echec", str(why)[:400], "Échec"
            print(f"{self.folder} : échec, {why}", flush=True)
            shutil.rmtree(self.tmp, ignore_errors=True)

    def public(self):
        return {"id": self.id, "folder": self.folder, "state": self.state, "msg": self.msg, "step": self.step, "since": self.t0,
                "done": self.done, "total": self.total, "files": self.files, "bytes": self.bytes, "secs": round(time.time() - self.t0)}


class Store:
    def __init__(self):
        c = json.loads(CONF.read_text("utf-8"))
        self.disk, self.key = Path(c["disque"]), c["cle"]
        self.root = self.disk / "Sauvegarde"
        try:
            self.gid = grp.getgrnam(c.get("lecteur") or "root").gr_gid
        except KeyError:
            self.gid = 0
        self.jobs, self.lock = {}, threading.Lock()

    def check(self):
        """Disque débranché : on refuse, sinon la sauvegarde remplirait le disque système."""
        if not os.path.ismount(self.disk):
            raise Stop(f"le disque {self.disk} n'est pas monté, vérifie que le DAS est allumé et branché")
        s = os.statvfs(self.disk)
        if s.f_flag & os.ST_RDONLY:
            raise Stop(f"le disque {self.disk} est passé en lecture seule, il a sûrement un problème")
        if s.f_bavail < s.f_blocks * SPARE:
            raise Stop(f"le disque {self.disk} est presque plein")

    def free(self):
        s = os.statvfs(self.disk)
        return (s.f_bavail - s.f_blocks * SPARE) * s.f_frsize

    def own(self, p, folder=False):
        os.chown(p, 0, self.gid, follow_symlinks=False)
        os.chmod(p, 0o750 if folder else 0o640)

    def open(self, d):
        folder = str(d.get("dossier") or "").strip().rstrip(".")
        if not NAME.fullmatch(folder) or folder.startswith("."):
            raise Stop("nom de dossier invalide")
        with self.lock:
            for i in [i for i, j in self.jobs.items() if j.state != "encours" and time.time() - j.t0 > 86400]:
                del self.jobs[i]
            if any(j.state == "encours" and j.folder == folder for j in self.jobs.values()):
                raise Stop("une sauvegarde de cet ordinateur est déjà en cours")
            j = Job(self, folder, min(max(int(d.get("jours", 7)), 1), 60), min(max(int(d.get("semaines", 4)), 0), 52))
            j.begin()
            self.jobs[j.id] = j
        return j

    def state(self):
        out = {"disk": str(self.disk), "mounted": os.path.ismount(self.disk), "folders": {}, "jobs": [j.public() for j in self.jobs.values()]}
        if out["mounted"]:
            s = os.statvfs(self.disk)
            out.update(free=s.f_bavail * s.f_frsize, total=s.f_blocks * s.f_frsize)
            if self.root.is_dir():
                for p in sorted(self.root.iterdir()):
                    if p.is_dir() and not p.name.startswith("."):
                        v = []
                        for x in sorted((x for x in p.iterdir() if STAMP.fullmatch(x.name)), reverse=True):
                            try:
                                i = json.loads((x / ".infos.json").read_text("utf-8"))
                            except (OSError, ValueError):
                                i = {}
                            v.append({"name": x.name, "files": i.get("files"), "bytes": i.get("bytes"), "warn": len(i.get("warn", [])), **({"parts": i.get("parts", [])} if not v else {})})
                        out["folders"][p.name] = v
        return out

    def watch(self):
        while True:
            time.sleep(30)
            for j in list(self.jobs.values()):
                if not j.local and not j.busy and time.time() - j.last > IDLE:
                    j.fail("interrompue : l'ordinateur ne répond plus")


# ------------------------------------------------------------------ ce serveur
def sh(cmd, **k):
    return subprocess.run(cmd, stdin=subprocess.DEVNULL, stderr=subprocess.PIPE, **k)


def local(j):
    """Sauvegarde du serveur : fichiers, réglages, bases de données et conteneurs."""
    st = j.store
    try:
        env = {**os.environ, "LC_ALL": "C.UTF-8", "HOME": "/root"}
        for i, (name, paths, who, mode) in enumerate((("Fichiers", SHOWN, st.gid, "D750,Fu=rwX,Fg=rX,Fo="), ("Systeme", SECRET, 0, "D700,Fu=rwX,Fgo="))):
            j.step = ["Fichiers et projets", "Réglages du système"][i]
            src = [str(p) for x in paths for p in (sorted(Path("/").glob(x[1:])) if "*" in x else [Path(x)]) if p.exists()]
            if not src:
                continue
            dst = j.tmp / name
            dst.mkdir(mode=0o700)
            cmd = ["rsync", "-aHxR", "--no-devices", "--no-specials", "--stats", f"--chown=0:{who}", f"--chmod={mode}"]
            cmd += [f"--exclude={x}" for x in SKIP] + [f"--exclude={st.root}"]
            if j.prev and (j.prev / name).is_dir():
                cmd.append(f"--link-dest={j.prev / name}")
            r = sh(cmd + src + [str(dst)], stdout=subprocess.PIPE, env=env)
            txt = r.stdout.decode("utf-8", "replace")
            if r.returncode == 23:
                j.warn += [x[:160] for x in r.stderr.decode("utf-8", "replace").splitlines() if x.strip()][:5]
            elif b"No space left" in r.stderr:
                raise Stop(f"le disque {st.disk} est plein")
            elif r.returncode not in (0, 24):                # 24 : un fichier a disparu pendant la copie, normal
                raise Stop(f"copie de {name} impossible : " + r.stderr.decode("utf-8", "replace").strip()[-250:])
            n = lambda k: int(re.sub(r"\D", "", (re.search(k + r": ([\d,.]+)", txt) or [0, "0"])[1]) or 0)
            j.files, j.new, j.bytes = j.files + n("Number of files"), j.new + n("Number of regular files transferred"), j.bytes + n("Total transferred file size")
            # Droits d'origine, pour pouvoir tout remettre en place
            with gzip.open(j.tmp / f"droits-{name}.txt.gz", "wb") as f:
                p = subprocess.Popen(["find", *src, "-xdev", "-printf", "%m %U:%G %u:%g %p\\n"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL)
                shutil.copyfileobj(p.stdout, f)
                p.wait()
            sqlite_copies(j, dst, who, src)
            os.chown(dst, 0, who)
            os.chmod(dst, 0o750 if who else 0o700)
        documents(j, env)
        databases(j, env)
        vault(j, env)
        containers(j, env)
        j.finish()
    except Stop as e:
        j.fail(e)
    except OSError as e:
        j.fail(f"erreur du disque : {e.strerror or e}")
    except Exception as e:
        j.fail(f"{type(e).__name__} {e}")


def count(d):
    return sum(len(f) for _, _, f in os.walk(d))


def documents(j, env):
    """Deuxième copie des documents, sur le disque du système : elle survit à une panne du DAS."""
    old = j.prev / "Fichiers" / DOCS.relative_to("/") if j.prev else None
    if not DOCS.is_dir():
        if COPIE.is_dir() or old and old.is_dir():
            j.warn.append(f"documents : le dossier {DOCS} est introuvable")
        return
    j.step = "Documents, copie hors du DAS"
    try:
        n = count(DOCS)
        COPIE.mkdir(parents=True, exist_ok=True)
        os.chown(COPIE, 0, 0)
        os.chmod(COPIE, 0o700)
        tmp = COPIE / TMP
        if tmp.exists():
            shutil.rmtree(tmp)
        prev = max((p for p in COPIE.iterdir() if STAMP.fullmatch(p.name)), default=None)
        before = count(prev) if prev else 0
        if before >= 10 and n < before / 2:
            j.warn.append(f"documents : {n} fichiers au lieu de {before}, vérifie les disques du DAS")
        cmd = ["rsync", "-aHx", "--stats"] + ([f"--link-dest={prev}"] if prev else [])
        dry = sh(cmd + ["-n", f"{DOCS}/", f"{tmp}/"], stdout=subprocess.PIPE, env=env)
        m = re.search(r"Total transferred file size: ([\d,.]+)", dry.stdout.decode("utf-8", "replace"))
        need, s = int(re.sub(r"\D", "", m[1])) if m else 0, os.statvfs(COPIE)
        if need > (s.f_bavail - s.f_blocks * 0.15) * s.f_frsize:
            j.warn.append(f"documents : pas assez de place sur le disque du système ({size(need)} à copier)")
            return
        r = sh(cmd + [f"{DOCS}/", f"{tmp}/"], stdout=subprocess.PIPE, env=env)
        if r.returncode not in (0, 24):
            shutil.rmtree(tmp, ignore_errors=True)
            j.warn.append("documents, copie hors du DAS : " + r.stderr.decode("utf-8", "replace").strip()[-150:])
            return
        name = v = time.strftime("%Y-%m-%d %Hh%M", time.localtime(j.t0))
        i = 2
        while (COPIE / v).exists():
            v, i = f"{name}-{i}", i + 1
        os.sync()
        tmp.rename(COPIE / v)
        for x in expired([p.name for p in COPIE.iterdir()], j.days, j.weeks):
            shutil.rmtree(COPIE / x, ignore_errors=True)
        b = sum(os.lstat(os.path.join(t, f)).st_size for t, _, fs in os.walk(COPIE / v) for f in fs)
        j.parts.append(["Documents, deuxième copie", b, f"{n} fichiers, hors du DAS"])
    except OSError as e:
        j.warn.append(f"documents, copie hors du DAS : {e.strerror or e}")


def sqlite_copies(j, dst, gid, sources):
    """Une base SQLite copiée pendant qu'elle travaille peut être illisible : on la recopie proprement.
    Au passage, compte la taille de chaque dossier."""
    sums = dict.fromkeys(sources, 0)
    for top, _, names in os.walk(dst):
        here = "/" + os.path.relpath(top, dst)
        s = next((s for s in sources if here == s or here.startswith(s + "/")), None)
        for n in names:
            if s:
                sums[s] += os.lstat(os.path.join(top, n)).st_size
            if not n.endswith((".db", ".sqlite", ".sqlite3")):
                continue
            copy = Path(top) / n
            src = Path("/") / copy.relative_to(dst)
            tmp = copy.with_name(n + ".tmp")
            try:
                with open(src, "rb") as f:
                    if f.read(16) != b"SQLite format 3\0":
                        continue
                a = sqlite3.connect(f"file:{src}?mode=ro", uri=True, timeout=20)
                b = sqlite3.connect(tmp)
                with b:
                    a.backup(b)
                a.close(), b.close()
                os.chown(tmp, 0, gid)
                os.chmod(tmp, 0o640 if gid else 0o600)
                os.replace(tmp, copy)
            except (OSError, sqlite3.Error) as e:
                tmp.unlink(missing_ok=True)
                j.warn.append(f"base {src} ({e})")
    j.parts += [[s, n, ""] for s, n in sorted(sums.items(), key=lambda x: -x[1]) if n]


def databases(j, env):
    tool = shutil.which("mariadb-dump") or shutil.which("mysqldump")
    if not tool or not (os.path.exists("/run/mysqld/mysqld.sock") or os.path.exists("/var/lib/mysql")):
        return
    j.step = "Bases MariaDB"
    d = j.tmp / "Bases"
    d.mkdir()
    j.store.own(d, True)
    out = d / "mariadb.sql.gz"
    p = subprocess.Popen([tool, "--all-databases", "--single-transaction", "--routines", "--events", "--triggers"],
                         stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env)
    errs = []
    t = threading.Thread(target=lambda: errs.append(p.stderr.read()))
    t.start()
    tail = b""
    with gzip.open(out, "wb", 6) as f:
        while b := p.stdout.read(1 << 20):
            f.write(b)
            tail = (tail + b)[-300:]
    p.wait()
    t.join()
    os.chmod(out, 0o600)                 # contient les mots de passe des comptes de la base
    if p.returncode or b"Dump completed" not in tail:
        out.unlink()
        j.warn.append("bases MariaDB : " + (errs[0].decode("utf-8", "replace").strip()[-150:] or "copie incomplète"))
    else:
        j.files, j.new, j.bytes = j.files + 1, j.new + 1, j.bytes + out.stat().st_size
        j.parts.append(["Bases MariaDB", out.stat().st_size, "compressé"])


def vault(j, env):
    """Vaultwarden : le script existant fait la copie, l'ouvre et compte ce qu'elle contient. On lui dit seulement où écrire."""
    if not VAULT.exists():
        return
    j.step = "Coffre Vaultwarden"
    d = j.tmp / "Vaultwarden"
    try:
        r = subprocess.run([str(VAULT)], env={**env, "DEST": str(d)}, stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=1800)
        err = "" if r.returncode == 0 else (r.stderr.strip() or r.stdout.strip() or "erreur").splitlines()[-1][-150:]
    except (OSError, subprocess.TimeoutExpired) as e:
        err = f"{type(e).__name__}"
    done = list(d.glob("coffre-*.tar.gz")) if d.is_dir() else []
    if err or not done:
        shutil.rmtree(d, ignore_errors=True)
        j.warn.append(f"coffre Vaultwarden : {err or 'aucun fichier'}")
        return
    os.chown(d, 0, 0)
    os.chmod(d, 0o700)
    n = re.search(r"(\d+) elements", r.stdout)
    b = sum(f.stat().st_size for f in done)
    j.files, j.new, j.bytes = j.files + 1, j.new + 1, j.bytes + b
    j.parts.append(["Vaultwarden", b, f"{n[1]} éléments vérifiés" if n else "vérifié"])


def containers(j, env):
    if not shutil.which("incus"):
        return
    r = sh(["incus", "list", "--all-projects", "-f", "json"], stdout=subprocess.PIPE, env=env)
    try:
        items = json.loads(r.stdout)
    except ValueError:
        j.warn.append("liste des conteneurs Incus illisible")
        return
    d = j.tmp / "Conteneurs"
    if items:
        d.mkdir(mode=0o700)            # un conteneur renferme ses mots de passe et ses clés : root seulement
        os.chmod(d, 0o700)
    for c in items:
        name = c["name"]
        j.step = f"Conteneur {name}"
        out = d / f"{name}.tar.gz"
        try:
            r = sh(["incus", "export", name, str(out), "--instance-only", "--project", c.get("project", "default")],
                   stdout=subprocess.DEVNULL, env=env, timeout=4 * 3600)
            err = r.stderr.decode("utf-8", "replace").strip()[-150:] if r.returncode else ""
        except subprocess.TimeoutExpired:
            err = "trop long"
        if err or not out.exists():
            out.unlink(missing_ok=True)
            j.warn.append(f"conteneur {name} : {err or 'aucun fichier'}")
        else:
            os.chmod(out, 0o600)
            j.files, j.new, j.bytes = j.files + 1, j.new + 1, j.bytes + out.stat().st_size
            j.parts.append([f"Conteneur {name}", out.stat().st_size, "compressé"])


# ------------------------------------------------------------------ autres ordinateurs
def safe_path(rel):
    parts = rel.split("/")
    if not rel or "\0" in rel or any(p in ("", ".", "..") or len(p.encode("utf-8", "surrogatepass")) > 255 for p in parts) or parts[0].startswith(".infos"):
        return None
    return rel


def take_list(j, raw):
    """Liste « taille TAB date TAB chemin ». Relie ce qui n'a pas changé, rend les numéros à envoyer."""
    if j.items is not None:
        raise Stop("liste déjà reçue")
    j.step, j.items, need, todo, made = "Comparaison avec la dernière version", [], [], 0, set()
    seen = set()
    for line in raw.decode("utf-8", "replace").split("\n"):
        if not line:
            continue
        a = line.split("\t", 2)
        rel = safe_path(a[2]) if len(a) == 3 and a[0].isdigit() and re.fullmatch(r"-?\d+", a[1]) else None
        j.items.append((int(a[0]), int(a[1]), rel) if rel and rel not in seen else None)
        i = len(j.items) - 1
        if j.items[i] is None:
            j.warn.append(f"nom refusé : {line[-100:]}")
            continue
        seen.add(rel)
        n, mt, _ = j.items[i]
        dst = j.tmp / rel
        if dst.parent not in made:
            dst.parent.mkdir(parents=True, exist_ok=True)
            made.add(dst.parent)
        if j.prev:
            old = j.prev / rel
            try:
                s = os.lstat(old)
                if s.st_size == n and int(s.st_mtime) == mt:
                    os.link(old, dst)
                    j.files += 1
                    continue
            except OSError:
                pass
        need.append(i)
        todo += n
    for d in {p for m in made for p in [m, *m.parents] if j.tmp in p.parents}:
        j.store.own(d, True)
    if todo > j.store.free():
        raise Stop(f"pas assez de place : {size(todo)} à copier, {size(max(0, j.store.free()))} disponibles")
    sums = {}
    for n, _, rel in filter(None, j.items):
        k = rel.split("/")[0]
        sums[k] = sums.get(k, 0) + n
    j.parts = [[k, n, ""] for k, n in sorted(sums.items(), key=lambda x: -x[1])]
    j.total, j.step = len(need), "Copie des fichiers"
    j.pending = set(need)
    return "\n".join(map(str, need)).encode()


def take_file(j, i, stream, length):
    if i not in j.pending:
        raise Stop("fichier inattendu")
    _, mt, rel = j.items[i]
    dst = j.tmp / rel
    part = j.tmp / f".recu-{i}"
    left = length
    with open(part, "wb") as f:
        while left:
            b = stream.read(min(left, 1 << 20))
            if not b:
                part.unlink(missing_ok=True)
                raise ConnectionError("envoi coupé")
            f.write(b)
            left -= len(b)
            j.last = time.time()
    j.store.own(part)
    os.utime(part, (max(mt, 0), max(mt, 0)))
    os.replace(part, dst)
    with j.lock:
        j.pending.discard(i)
        j.done, j.files, j.new, j.bytes = j.done + 1, j.files + 1, j.new + 1, j.bytes + length


class Handler(http.server.BaseHTTPRequestHandler):
    protocol_version, timeout, store = "HTTP/1.1", 300, None
    disable_nagle_algorithm = True            # sinon 40 ms d'attente par fichier

    def log_message(self, *a):
        pass

    def out(self, code, body=b"", ctype="application/json"):
        body = json.dumps(body).encode() if isinstance(body, dict) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def admin(self):
        return self.client_address[0] == "127.0.0.1" and hmac.compare_digest((self.headers.get("X-Cle") or "").encode(), self.store.key.encode())

    def do_GET(self):
        self.out(200, self.store.state()) if self.path == "/etat" and self.admin() else self.out(404, {"error": "inconnu"})

    def do_POST(self):
        st, j, n = self.store, None, int(self.headers.get("Content-Length") or 0)
        try:
            m = re.fullmatch(r"/s/([0-9a-f]{32})/(liste|fin|f/(\d{1,9}))", self.path)
            if not m:
                if not self.admin() or n > 10000:
                    self.close_connection = True
                    return self.out(404, {"error": "inconnu"})
                d = json.loads(self.rfile.read(n) or b"{}")
                if self.path not in ("/local", "/ouvrir"):
                    return self.out(404, {"error": "inconnu"})
                j = st.open(d)
                if self.path == "/local":
                    j.local = True
                    threading.Thread(target=local, args=(j,), daemon=True).start()
                return self.out(200, {"id": j.id})
            j = st.jobs.get(m[1])
            if not j or j.state != "encours":
                self.close_connection = True
                return self.out(410, {"error": "sauvegarde fermée"})
            j.last, j.busy = time.time(), j.busy + 1
            try:
                if m[3]:
                    if j.items is None:
                        raise Stop("liste absente")
                    take_file(j, int(m[3]), self.rfile, n)
                    return self.out(200, {"ok": 1})
                if n > 200_000_000:
                    raise Stop("trop de fichiers")
                raw = self.rfile.read(n)
                if m[2] == "liste":
                    return self.out(200, take_list(j, raw), "text/plain")
                end = json.loads(raw or b"{}")
                if end.get("error"):
                    j.fail(end["error"])
                    return self.out(200, {"ok": 1})
                if j.items is None or not j.items:
                    raise Stop("aucun fichier trouvé dans les dossiers choisis")
                lost = [j.items[i][2] for i in sorted(j.pending)]
                j.warn += lost + [str(x)[:160] for x in end.get("warn", [])][:200]
                if len(lost) > max(20, len(j.items) // 20):
                    raise Stop(f"{len(lost)} fichiers sur {len(j.items)} n'ont pas pu être copiés")
                j.finish()
                self.out(200, {"ok": 1})
            finally:
                j.busy, j.last = j.busy - 1, time.time()
        except Stop as e:
            if j:
                j.fail(e)
            self.close_connection = True
            self.out(409, {"error": str(e)})
        except (ConnectionError, TimeoutError):
            self.close_connection = True               # le PC réessaie, sinon la veille ferme la sauvegarde
        except OSError as e:
            if j:
                j.fail(f"erreur du disque : {e.strerror or e}")
            self.close_connection = True
            self.out(500, {"error": "erreur du disque"})
        except (ValueError, TypeError) as e:
            self.close_connection = True
            self.out(400, {"error": str(e)})


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True


def main():
    os.umask(0o027)
    Handler.store = st = Store()
    for d in st.root.glob("*/*/Conteneurs") if os.path.ismount(st.disk) else []:       # versions faites avant cette protection
        os.chmod(d, 0o700)
        for f in d.iterdir():
            os.chmod(f, 0o600)
    threading.Thread(target=st.watch, daemon=True).start()
    port = int(os.environ.get("PORT", "8098"))
    print(f"Sauvegardes dans {st.root}, port {port}", flush=True)
    Server(("0.0.0.0", port), Handler).serve_forever()


if __name__ == "__main__":
    main()
