"""Services de la barre latérale : liste, logos et vérification qu'ils répondent. Aucune dépendance."""
import base64, http.client, json, re, secrets, socket, ssl, subprocess, threading, time, unicodedata
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit

LOGOS = Path(__file__).resolve().parent / "web" / "logos"
DEFAULTS = [("Cockpit", "https://{ip}:9090", "cockpit"), ("Dev Base", "http://{ip}/dashboard/", "dev-base"),
            ("Gitea", "http://{ip}:3000", "gitea"), ("Beszel", "http://{ip}:8090", "beszel"),
            ("Incus", "https://{ip}:8443/ui/", "incus"), ("Open WebUI", "http://{ip}:3080", "open-webui")]
TYPES = {"svg": "image/svg+xml", "png": "image/png", "jpg": "image/jpeg", "gif": "image/gif", "webp": "image/webp",
         "ico": "image/x-icon"}
MAX_LOGO, MAX_SERVICES = 400_000, 60
BOOTING = 300


def plain(s):
    s = unicodedata.normalize("NFKD", str(s or "").lower())
    return re.sub(r"[^a-z0-9]+", "", "".join(c for c in s if not unicodedata.combining(c)))


def clean_url(v):
    v = str(v or "").strip()
    if v and "://" not in v:
        v = "http://" + v
    try:
        u = urlsplit(v)
        ok = u.scheme in ("http", "https") and u.hostname and (u.port is None or 0 < u.port < 65536)
    except ValueError:
        ok = False
    if not ok or len(v) > 500 or re.search(r"[\s\x00-\x1f\"'<>\\]", v):
        raise ValueError("adresse invalide, par exemple http://192.168.1.16:3000")
    if u.username or u.password:
        raise ValueError("ne mets pas de mot de passe dans l'adresse")
    return v


def kind_of(raw):
    """Type d'image d'après son contenu, jamais d'après son nom."""
    if raw[:8] == b"\x89PNG\r\n\x1a\n":
        return "png"
    if raw[:3] == b"\xff\xd8\xff":
        return "jpg"
    if raw[:4] == b"GIF8":
        return "gif"
    if raw[:4] == b"RIFF" and raw[8:12] == b"WEBP":
        return "webp"
    if raw[:4] == b"\0\0\1\0":
        return "ico"
    if re.match(rb"\s*(<\?xml[^>]*>\s*)?(<!--.*?-->\s*)*(<!DOCTYPE svg[^>]*>\s*)?<svg[\s>]", raw[:3000], re.S | re.I):
        return "svg"
    return None


def fetch(url, timeout=5, limit=0, hops=0):
    """(code, contenu, adresse finale). Certificat non vérifié : ceux du homelab sont auto-signés, et rien de secret n'est envoyé."""
    u = urlsplit(url)
    if u.scheme == "https":
        ctx = ssl.create_default_context()
        ctx.check_hostname, ctx.verify_mode = False, ssl.CERT_NONE
        c = http.client.HTTPSConnection(u.hostname, u.port, timeout=timeout, context=ctx)
    else:
        c = http.client.HTTPConnection(u.hostname, u.port, timeout=timeout)
    try:
        c.request("GET", (u.path or "/") + ("?" + u.query if u.query else ""),
                  headers={"User-Agent": "Y-LAB-Monitor", "Accept": "*/*", "Connection": "close"})
        r = c.getresponse()
        to = r.getheader("Location")
        if hops and to and r.status in (301, 302, 303, 307, 308):
            to = urljoin(url, to)
            if urlsplit(to).scheme in ("http", "https"):
                return fetch(to, timeout, limit, hops - 1)
        return r.status, r.read(limit) if limit else b"", url
    finally:
        c.close()


class IconFinder(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        rel = (a.get("rel") or "").lower()
        if tag == "link" and "icon" in rel and "mask" not in rel and a.get("href"):
            size = max([int(x) for x in re.findall(r"\d+", a.get("sizes") or "")] or [0])
            svg = ".svg" in a["href"] or "svg" in (a.get("type") or "")
            self.found.append((1000 if svg else min(size, 512) or (180 if "apple" in rel else 16), a["href"]))


def site_logo(url):
    code, page, final = fetch(url, limit=300_000, hops=4)
    p = IconFinder()
    p.feed(page.decode("utf-8", "replace"))
    for _, href in sorted(p.found, key=lambda x: -x[0])[:4] + [(0, "/favicon.ico")]:
        try:
            if href.startswith("data:"):
                head, _, body = href.partition(",")
                raw = base64.b64decode(body) if "base64" in head else b""
            else:
                code, raw, _ = fetch(urljoin(final, href), limit=MAX_LOGO + 1, hops=3)
                if code != 200:
                    continue
            if len(raw) <= MAX_LOGO and kind_of(raw):
                return raw
        except (OSError, ValueError, http.client.HTTPException):
            pass
    return None


class Services:
    def __init__(self, mon, data):
        self.mon, self.dir = mon, data / "logos"
        self.status, self.own, self.wake = {}, set(), threading.Event()
        self.bundled = sorted(p.stem for p in LOGOS.glob("*.svg"))
        self.own_ips()
        mon.db.execute("CREATE TABLE IF NOT EXISTS avail(day TEXT, id TEXT, ok REAL, total REAL, PRIMARY KEY(day, id))")
        self.last_check, self.avail = 0, {}
        saved = mon.kv("services")
        if saved is None:
            self.items = [{"id": secrets.token_hex(4), "name": n, "url": u.format(ip=mon.my_ip), "logo": l} for n, u, l in DEFAULTS]
            self.save()
        else:
            self.items = json.loads(saved)

    def save(self):
        self.mon.kv("services", json.dumps(self.items))

    def own_ips(self):
        ips = {self.mon.my_ip}
        try:
            out = subprocess.run(["ip", "-4", "-o", "addr"], capture_output=True, text=True, timeout=5).stdout
            ips |= set(re.findall(r"inet (\d+\.\d+\.\d+\.\d+)/", out))
        except (OSError, subprocess.SubprocessError):
            pass
        self.addr = {}
        self.own = {i for i in ips if i != "localhost" and not i.startswith("127.")}

    def public(self):
        return [{**s, "avail": self.avail.get(s["id"]), **{k: v for k, v in self.status.get(s["id"], {}).items() if k != "fails"}} for s in self.items]

    def get(self, sid):
        return next((s for s in self.items if s["id"] == sid), None)

    def match(self, name):
        """Logo fourni qui correspond au nom : « Mon Gitea » donne gitea."""
        n = plain(name)
        hits = [b for b in self.bundled if not re.search(r"-(light|dark)$", b)
                and (plain(b) == n or (len(plain(b)) > 3 and plain(b) in n) or plain(b) == n + "linux")]
        return max(hits, key=len, default=None)

    def update(self, d):
        """Ajoute ou modifie un service. Les champs absents ne changent pas."""
        s = self.get(d.get("id")) if d.get("id") else None
        if d.get("id") and not s:
            raise ValueError("service inconnu")
        name = str(d["name"] if "name" in d else s["name"] if s else "").strip()[:40]
        url = clean_url(d["url"] if "url" in d else s["url"] if s else "")
        if not name:
            raise ValueError("donne un nom au service")
        logo = s["logo"] if s else ""
        if d.get("image"):
            raw = base64.b64decode(str(d["image"]).partition(",")[2], validate=True)
            logo = self.store(raw)
        elif "logo" in d:
            v = str(d["logo"] or "")
            if v and v not in self.bundled and v != logo:
                raise ValueError("logo inconnu")
            logo = v
        if not s:
            if len(self.items) >= MAX_SERVICES:
                raise ValueError("trop de services")
            s = {"id": secrets.token_hex(4)}
            self.items.append(s)
        if s.get("url") != url:
            self.status.pop(s["id"], None)
        s.update(name=name, url=url, logo=logo or self.match(name) or "")
        self.save()
        self.tidy()
        if not s["logo"]:
            threading.Thread(target=self.find_logo, args=(s["id"], url), daemon=True).start()
        self.wake.set()
        return s

    def remove(self, sid):
        s = self.get(sid)
        if not s:
            raise ValueError("service inconnu")
        self.items.remove(s)
        self.mon.db.execute("DELETE FROM avail WHERE id=?", (sid,))
        self.status.pop(sid, None)
        self.save()
        self.tidy()

    def reorder(self, ids):
        if sorted(ids) != sorted(s["id"] for s in self.items):
            raise ValueError("la liste a changé entre-temps, réessaie")
        self.items.sort(key=lambda s: ids.index(s["id"]))
        self.save()

    def store(self, raw):
        ext = kind_of(raw)
        if not ext or len(raw) > MAX_LOGO:
            raise ValueError("image non reconnue ou trop lourde")
        self.dir.mkdir(parents=True, exist_ok=True)
        name = f"{secrets.token_hex(8)}.{ext}"
        (self.dir / name).write_bytes(raw)
        return "/" + name

    def tidy(self):
        used = {s["logo"][1:] for s in self.items}
        for p in self.dir.glob("*") if self.dir.exists() else []:
            if p.name not in used:
                p.unlink(missing_ok=True)

    def find_logo(self, sid, url):
        try:
            raw = site_logo(url)
        except (OSError, ValueError, http.client.HTTPException):
            raw = None
        with self.mon.lock:
            s = self.get(sid)
            if raw and s and s["url"] == url and not s["logo"]:
                s["logo"] = self.store(raw)
                self.save()
        self.mon.dirty.set()

    def logo(self, name):
        """(contenu, type) d'un logo fourni « gitea » ou importé « x/0123.png »."""
        if name in self.bundled:
            return (LOGOS / (name + ".svg")).read_bytes(), TYPES["svg"]
        m = re.fullmatch(r"x/([0-9a-f]{16}\.(\w+))", name)
        p = self.dir / m[1] if m else None
        return (p.read_bytes(), TYPES[m[2]]) if p and m[2] in TYPES and p.exists() else None

    @staticmethod
    def probe(s):
        t = time.monotonic()
        try:
            code = fetch(s["url"])[0]
            ok, why = code < 500, "" if code < 500 else f"erreur {code}"
        except ssl.SSLError:
            ok, why = False, "erreur de chiffrement, essaie http au lieu de https"
        except ConnectionRefusedError:
            ok, why = False, "arrêté ou mauvais port"
        except socket.gaierror:
            ok, why = False, "adresse introuvable"
        except (TimeoutError, socket.timeout):
            ok, why = False, "ne répond pas"
        except http.client.HTTPException:
            ok, why = False, "réponse illisible, essaie https au lieu de http"
        except (OSError, ValueError) as e:
            ok, why = False, f"injoignable ({getattr(e, 'strerror', None) or type(e).__name__})"
        return ok, why, round((time.monotonic() - t) * 1000)

    lost = False

    def asleep(self, url):
        """Nom de la machine volontairement éteinte (ou qui vient de démarrer) derrière cette adresse, sinon None."""
        host = urlsplit(url).hostname or ""
        ip = host if re.fullmatch(r"\d+(\.\d+){3}", host) else self.addr.get(host)
        for i, m in self.mon.machines.items():
            r = m["report"]
            if ip and ip not in self.own and (ip == r.get("ip") or ip in r.get("ips", [])):
                fresh = m["online"] and (r.get("uptime") or 0) < BOOTING
                if fresh or self.mon.pw.wanted(i) or not m["online"] and not self.mon.alerts.watched(i):
                    return self.mon.label(i)
        return None

    def find(self, url):
        host = urlsplit(url).hostname
        try:
            self.addr[host] = socket.gethostbyname(host)
        except (OSError, TypeError, UnicodeError):
            pass

    def check(self):
        with self.mon.lock:
            todo = [dict(s) for s in self.items]
        if not todo:
            return
        with ThreadPoolExecutor(8) as ex:
            res = list(ex.map(self.probe, todo))
            list(ex.map(self.find, [s["url"] for s in todo]))
        lost = sum("Network is unreachable" in str(why) for ok, why, _ in res if not ok) > 1
        with self.mon.lock:
            if lost != self.lost:
                self.lost = lost
                self.mon.event("net", "Le serveur a perdu le réseau" if lost else "Le serveur a retrouvé le réseau")
            if lost:
                self.last_check = 0
                return
            t, day = time.time(), time.strftime("%Y-%m-%d")
            span, self.last_check = min(t - self.last_check, 90) if self.last_check else 0, t
            for s, (ok, why, ms) in zip(todo, res):
                now = self.get(s["id"])
                if not now or now["url"] != s["url"]:
                    continue
                old = self.status.get(s["id"])
                fails = 0 if ok else (old or {}).get("fails", 0) + 1
                off = None if ok else self.asleep(s["url"])
                if off:
                    self.status[s["id"]] = {"up": False, "off": True, "why": f"éteint avec {off}", "ms": None, "fails": 0,
                                            "since": old["since"] if old and old.get("off") else time.time()}
                    continue
                if old and old.get("off"):
                    old = None
                up = ok or bool(old and old["up"] and fails < 2)
                if old and old["up"] != up:
                    self.mon.event("service", f"{now['name']} " + ("répond de nouveau" if up else f"ne répond plus : {why}"))
                self.status[s["id"]] = {"up": up, "why": "" if up else why, "ms": ms if ok else None, "fails": fails,
                                        "since": old["since"] if old and old["up"] == up else time.time()}
                if span:
                    self.mon.db.execute("INSERT INTO avail VALUES(?,?,?,?) ON CONFLICT(day,id) DO UPDATE SET ok=ok+excluded.ok, total=total+excluded.total",
                                        (day, s["id"], span if up else 0, span))
            self.count()
            self.mon.db.commit()

    def count(self):
        """Disponibilité sur 30 jours : {service: {pct, days: [[jour, %]]}}"""
        since, out = time.strftime("%Y-%m-%d", time.localtime(time.time() - 29 * 86400)), {}
        self.mon.db.execute("DELETE FROM avail WHERE day<?", (time.strftime("%Y-%m-%d", time.localtime(time.time() - 90 * 86400)),))
        for r in self.mon.db.execute("SELECT * FROM avail WHERE day>=? ORDER BY day", (since,)):
            o = out.setdefault(r["id"], {"ok": 0, "total": 0, "days": []})
            o["ok"], o["total"] = o["ok"] + r["ok"], o["total"] + r["total"]
            o["days"].append([r["day"], round(100 * r["ok"] / max(r["total"], 1), 2)])
        self.avail = {i: {"pct": round(100 * o["ok"] / max(o["total"], 1), 2), "days": o["days"]} for i, o in out.items()}

    def loop(self):
        while True:
            self.wake.clear()
            self.own_ips()
            self.check()
            self.mon.dirty.set()
            doubt = any(0 < v["fails"] < 4 for v in list(self.status.values()))
            self.wake.wait(6 if doubt else 20 if self.mon.clients else 60)
