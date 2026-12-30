"""La nuit : sauvegarde de chaque ordinateur, l'un après l'autre. Le matin : un résumé sur Discord, sans allumer le PC de l'IA."""
import http.client, json, re, threading, time

PORT = 8098
KEYS = {"documents": "Documents", "desktop": "Bureau", "pictures": "Images", "videos": "Vidéos", "downloads": "Téléchargements"}
WAVES, WAVE_GAP, BOOT = 3, 20, 240
DISKS = 300
LATE = 3 * 3600


def hour(v):
    m = re.fullmatch(r"([01]?\d|2[0-3])[:h]([0-5]\d)", str(v).strip())
    if not m:
        raise ValueError("heure attendue, par exemple 03:00")
    return f"{int(m[1]):02}:{m[2]}"


def slot(h, now=None):
    """Dernier passage de cette heure : (texte unique, instant)."""
    now = now or time.time()
    d = time.localtime(now)
    t = time.mktime((d.tm_year, d.tm_mon, d.tm_mday, int(h[:2]), int(h[3:]), 0, 0, 0, -1))
    if t > now:
        d = time.localtime(now - 86400)
        t = time.mktime((d.tm_year, d.tm_mon, d.tm_mday, int(h[:2]), int(h[3:]), 0, 0, 0, -1))
    return time.strftime("%Y-%m-%d %H:%M", time.localtime(t)), t


class Night:
    def __init__(self, mon):
        self.mon, self.running, self.current = mon, False, None
        mon.db.execute("CREATE TABLE IF NOT EXISTS backups(ts REAL, id TEXT, name TEXT, state TEXT, msg TEXT, files INT, bytes REAL, secs REAL)")
        self.cfg = {"on": True, "hour": "03:00", "days": 7, "weeks": 4, "machines": {}, "brief": True, "briefHour": "08:00", "wakeHost": True, **json.loads(mon.kv("night") or "{}")}
        self.disk, self.disk_at = None, 0
        for k in ("hour", "briefHour"):
            if mon.kv("slot_" + k) is None:
                mon.kv("slot_" + k, slot(self.cfg[k])[0])

    def ready(self):
        return bool(self.mon.cfg.get("sauvegarde", {}).get("cle"))

    def remote(self):
        """Adresse du serveur qui porte le DAS, si ce n'est pas la machine du dashboard."""
        h = self.mon.cfg.get("sauvegarde", {}).get("hote")
        return h if h and h != "127.0.0.1" and h not in self.mon.services.own else None

    def host(self):
        """La machine qui porte le DAS."""
        ip = self.remote()
        return next((i for i, m in self.mon.machines.items() if (m["report"].get("ip") == ip if ip else self.mon.pw.is_self(i))), None)

    def host_off(self):
        """La machine du DAS, si elle est éteinte."""
        h = self.host() if self.remote() else None
        return h if h and not self.online(h) else None

    def machine(self, mid):
        """Réglages d'un ordinateur, avec des valeurs de départ."""
        r, saved = self.mon.machines[mid]["report"], self.cfg["machines"].get(mid, {})
        me, label = mid == self.host(), self.mon.label(mid)
        brand = re.match(r"(HP|Lenovo|Dell|Asus|Acer|MSI)\b", label, re.I)
        name = brand[1] if brand else re.split(r"\s*[&/\\:*?\"<>|]", label)[0].strip() or label[:40]
        desk = r.get("agent") == "windows"
        return {"self": me, "on": saved.get("on", me or desk), "name": saved.get("name") or name,
                "folders": saved.get("folders") or ([] if me else [{"key": k, "as": v} for k, v in KEYS.items()] if desk else []),
                "ready": me or (r.get("caps") or 0) >= (3 if self.remote() else 2)}

    def update(self, d):
        c = json.loads(json.dumps(self.cfg))
        for k in ("on", "brief", "wakeHost"):
            if k in d:
                c[k] = bool(d[k])
        for k in ("hour", "briefHour"):
            if k in d:
                c[k] = hour(d[k])
        if isinstance(d.get("machines"), dict):
            for mid, v in d["machines"].items():
                if mid not in self.mon.machines:
                    continue
                name = str(v.get("name") or "").strip().rstrip(".")
                if not re.fullmatch(r"[^/\\:*?\"<>|\x00-\x1f.][^/\\:*?\"<>|\x00-\x1f]{0,39}", name):
                    raise ValueError(f"nom de dossier invalide : {name or 'vide'}")
                folders, seen = [], set()
                for f in v.get("folders") or []:
                    if f.get("key") in KEYS:
                        folders.append({"key": f["key"], "as": KEYS[f["key"]]})
                        continue
                    p = str(f.get("path") or "").strip().rstrip("\\/")
                    if not p:
                        continue
                    if not re.match(r"([A-Za-z]:\\.+|/.+)", p) or re.search(r"[\x00-\x1f\"<>|*?]|(^|[\\/])\.\.([\\/]|$)", p):
                        raise ValueError(f"chemin invalide : {p}. Exemple : D:\\Projets ou /home/USER/Projets")
                    base = as_ = re.split(r"[\\/]", p)[-1][:60]
                    n = 2
                    while as_ in seen or as_ in KEYS.values():
                        as_, n = f"{base} ({n})", n + 1
                    folders.append({"path": p, "as": as_})
                    seen.add(as_)
                c["machines"][mid] = {"on": bool(v.get("on")), "name": name, "folders": folders}
            every = [c["machines"].get(m) or self.machine(m) for m in self.mon.machines]
            names = [m["name"].lower() for m in every if m["on"]]
            if len(names) != len(set(names)):
                raise ValueError("deux ordinateurs ont le même nom de dossier")
        old, self.cfg = self.cfg, c
        self.mon.kv("night", json.dumps(c))
        for k in ("hour", "briefHour"):
            if c[k] != old[k] or (k == "hour" and c["on"] and not old["on"]):
                self.mon.kv("slot_" + k, slot(c[k])[0])

    def store(self, path, body=None):
        c = http.client.HTTPConnection(self.remote() or "127.0.0.1", self.mon.cfg.get("sauvegarde", {}).get("port", PORT), timeout=60)
        try:
            c.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, {"X-Cle": self.mon.cfg["sauvegarde"]["cle"]})
            r = c.getresponse()
            d = json.loads(r.read())
        except (OSError, http.client.HTTPException, ValueError, KeyError):
            raise ValueError("le service de sauvegarde ne répond pas sur le serveur") from None
        finally:
            c.close()
        if r.status != 200:
            raise ValueError(d.get("error") or f"erreur {r.status}")
        return d

    def refresh(self):
        try:
            self.disk = self.store("/etat") if self.ready() else None
        except ValueError as e:
            h = self.host() if self.remote() else None
            off = h if h and (not self.online(h) or (self.mon.machines[h]["report"].get("uptime") or 0) < DISKS) else None
            self.disk = {"folders": (self.disk or {}).get("folders", {}), "off": self.mon.label(off)} if off else {"error": str(e)}
        self.disk_at = time.time()

    def public(self):
        last = {}
        for r in self.mon.db.execute("SELECT * FROM backups WHERE ts>? ORDER BY ts DESC LIMIT 200", (time.time() - 40 * 86400,)):
            last.setdefault(r["id"], []).append(dict(r))
        d = self.disk or {}
        return {**{k: self.cfg[k] for k in ("on", "hour", "brief", "briefHour", "days", "weeks", "wakeHost")}, "remote": bool(self.remote()), "ready": self.ready(), "running": self.running, "current": self.current,
                "keys": KEYS, "disk": {k: d.get(k) for k in ("disk", "mounted", "free", "total", "error", "off")}, "folders": d.get("folders", {}),
                "machines": {i: {**self.machine(i), "history": last.get(i, [])[:14]} for i in self.mon.machines}}

    def start(self, only=None, manual=False):
        if self.running:
            raise ValueError("une sauvegarde est déjà en cours")
        if not self.ready():
            raise ValueError("le service de sauvegarde n'est pas installé : relance install-serveur.sh")
        todo = [i for i in self.mon.machines if (i == only if only else self.machine(i)["on"])]
        todo.sort(key=lambda i: i != self.host())
        if not todo:
            raise ValueError("aucun ordinateur à sauvegarder")
        self.running = True
        threading.Thread(target=self.run, args=(todo, manual), daemon=True).start()

    def show(self, mid, step, **k):
        self.current = {"machine": mid, "step": step, **k}
        self.mon.dirty.set()

    def run(self, todo, manual):
        stop = None
        try:
            for mid in todo:
                t0 = time.time()
                try:
                    if mid == todo[0]:
                        stop = self.prepare()
                        r = stop or self.one(mid)
                    else:
                        r = {"state": "ignore", "msg": stop["msg"]} if stop else self.one(mid)
                except ValueError as e:
                    r = {"state": "echec", "msg": str(e)}
                except Exception as e:
                    r = {"state": "echec", "msg": f"{type(e).__name__} {e}"}
                r = {"files": None, "bytes": None, **r, "secs": time.time() - t0}
                self.save(mid, r, manual)
        finally:
            self.running, self.current = False, None
            self.refresh()
            self.mon.dirty.set()

    def save(self, mid, r, manual):
        mon = self.mon
        with mon.lock:
            name = self.machine(mid)["name"] if mid in mon.machines else mid
            mon.db.execute("INSERT INTO backups VALUES(?,?,?,?,?,?,?,?)", (time.time(), mid, name, r["state"], r["msg"], r["files"], r["bytes"], r["secs"]))
            mon.db.execute("DELETE FROM backups WHERE ts<?", (time.time() - 400 * 86400,))
            word = {"ok": "réussie", "partiel": "incomplète", "echec": "échouée", "ignore": "passée"}[r["state"]]
            mon.event("backup", f"Sauvegarde de {name} {word}" + (f" : {r['msg']}" if r["msg"] else ""), mid)
            mon.db.commit()
            a, size = mon.alerts, mon.alerts.size
            if r["state"] == "echec":
                a.note("backup", f"🔴 La sauvegarde de {a.safe(name)} a échoué", a.safe(r["msg"])[:1].upper() + a.safe(r["msg"])[1:] + ".", "bad")
            elif r["state"] == "partiel":
                a.note("backup", f"🟠 La sauvegarde de {a.safe(name)} est incomplète", a.safe(r["msg"]) + "\nLe reste a été copié.", "warn")
            elif manual:
                a.note("backup", f"🟢 Sauvegarde de {a.safe(name)} réussie" if r["state"] == "ok" else f"⚪ {a.safe(name)} n'a pas été sauvegardé",
                       f"{r['files']} fichiers, {size(r['bytes'])} copiés en {a.dur(r['secs'])}." if r["state"] == "ok" else a.safe(r["msg"]) + ".", "ok" if r["state"] == "ok" else "info")

    def prepare(self):
        """Le DAS est sur une autre machine : on la réveille s'il le faut, puis on attend ses disques. Rend un résultat si c'est impossible."""
        h = self.host()
        if not self.remote() or not h:
            return None
        name, woken = self.machine(h)["name"], False
        if not self.online(h):
            if not self.cfg["wakeHost"]:
                return {"state": "ignore", "msg": f"{name} est éteint, le DAS n'est pas joignable"}
            if not self.wake(h):
                return {"state": "echec", "msg": f"{name} ne s'est pas réveillé, le DAS n'est pas joignable"}
            woken = True
        end = time.time() + DISKS
        while woken or (self.mon.machines[h]["report"].get("uptime") or 0) < DISKS:
            try:
                if self.store("/etat").get("mounted") or time.time() > end:
                    break
            except ValueError:
                if time.time() > end:
                    break
            self.show(h, "Attente des disques du DAS")
            time.sleep(5)
        return None

    def online(self, mid):
        m = self.mon.machines.get(mid)
        return bool(m and m["online"] and time.time() - m["last"] < 40)

    def one(self, mid):
        mon = self.mon
        with mon.lock:
            c = self.machine(mid)
        keep = {"dossier": c["name"], "jours": self.cfg["days"], "semaines": self.cfg["weeks"]}
        if c["self"]:
            self.show(mid, "Préparation")
            return self.follow(mid, self.store("/local", keep)["id"])
        if not c["ready"]:
            raise ValueError("son agent est trop ancien : relance sa commande d'installation")
        if not c["folders"]:
            raise ValueError("aucun dossier choisi pour cet ordinateur")
        woken = False
        if not self.online(mid):
            if not self.wake(mid):
                return {"state": "ignore", "msg": "ordinateur éteint, pas de réponse au réveil"}
            woken = True
        try:
            sid = self.store("/ouvrir", keep)["id"]
            with mon.lock:
                task = mon.tasks.add(mid, {"do": "backup", "session": sid, "port": mon.cfg["sauvegarde"].get("port", PORT), "host": self.remote(), "folders": c["folders"]}, quiet=True)
            return self.follow(mid, sid, task)
        finally:
            if woken:
                self.sleep(mid)

    def wake(self, mid):
        """3 signaux. Sans réponse, l'ordinateur est considéré comme éteint ou sans courant : ce n'est pas un échec."""
        mon, t0 = self.mon, time.time()
        macs = list(mon.machines[mid]["report"].get("macs") or [])
        for n in range(WAVES):
            self.show(mid, f"Réveil de l'ordinateur, signal {n + 1} sur {WAVES}")
            try:
                mon.pw.send(macs)
            except OSError:
                pass
            time.sleep(WAVE_GAP)
            if self.online(mid):
                break
        while not self.online(mid) and time.time() - t0 < BOOT:
            self.show(mid, "Attente du démarrage")
            time.sleep(3)
        if not self.online(mid):
            return False
        time.sleep(5)
        return True

    def sleep(self, mid):
        """Éteint l'ordinateur réveillé pour l'occasion, sauf si quelqu'un a ouvert une session entre-temps."""
        with self.mon.lock:
            m = self.mon.machines.get(mid)
            if m and m["online"] and not m["report"].get("session"):
                try:
                    self.mon.pw.ask(mid, "off")
                except ValueError:
                    pass

    def follow(self, mid, sid, task=None):
        """Attend la fin en suivant l'avancement auprès du service."""
        mon, lost = self.mon, 0
        while True:
            time.sleep(2)
            try:
                d = self.store("/etat")
                lost = 0
            except ValueError:
                lost += 1
                if lost > 15:
                    raise
                continue
            self.disk, self.disk_at = d, time.time()
            j = next((x for x in d["jobs"] if x["id"] == sid), None)
            if not j:
                raise ValueError("le service de sauvegarde a redémarré pendant la copie")
            if j["state"] != "encours":
                return {k: j[k] for k in ("state", "msg", "files", "bytes")}
            self.show(mid, j["step"], done=j["done"], total=j["total"], bytes=j["bytes"])
            t = mon.tasks.items.get(task) if task else None
            if t and t["state"] == "echec":
                try:
                    c = http.client.HTTPConnection(self.remote() or "127.0.0.1", mon.cfg["sauvegarde"].get("port", PORT), timeout=10)
                    c.request("POST", f"/s/{sid}/fin", json.dumps({"error": t["msg"]}))
                    c.getresponse().read()
                except (OSError, http.client.HTTPException):
                    pass
                raise ValueError(t["msg"])

    def due(self, k):
        """Une heure prévue vient-elle de passer ?"""
        s, t = slot(self.cfg[k])
        if self.mon.kv("slot_" + k) == s:
            return False
        self.mon.kv("slot_" + k, s)
        return time.time() - t < LATE

    def loop(self):
        while True:
            with self.mon.lock:
                go = self.due("hour") and self.cfg["on"] and self.ready() and not self.running
                morning = self.due("briefHour")
                if go:
                    try:
                        self.start()
                    except ValueError as e:
                        print(f"sauvegarde non lancée : {e}", flush=True)
                if morning:
                    if self.cfg["brief"]:
                        self.briefing()
                    self.mon.net.testing or self.mon.net.test()
            if (time.time() - self.disk_at > (60 if self.mon.clients else 600) or bool(self.host_off()) != bool((self.disk or {}).get("off"))) and not self.running:
                self.refresh()
            time.sleep(5)

    def briefing(self):
        self.mon.alerts.brief(*self.text())

    def text(self):
        mon, now = self.mon, time.time()
        a, since, L, level = mon.alerts, now - 86400, [], [0]
        q = lambda s, *p: mon.db.execute(s, p).fetchall()

        def up(n):
            level[0] = max(level[0], n)
        rows = {}
        for r in q("SELECT * FROM backups WHERE ts>? ORDER BY ts", since):
            rows[r["id"]] = r
        part = []
        for i in mon.machines:
            c = self.machine(i)
            if not c["on"] or not self.cfg["on"]:
                continue
            r = rows.get(i)
            if not r:
                part.append(f"⚠️ {a.safe(c['name'])} : pas de sauvegarde depuis 24 h")
                up(1)
            else:
                icon = {"ok": "✅", "partiel": "⚠️", "echec": "❌", "ignore": "💤"}[r["state"]]
                up({"ok": 0, "ignore": 0, "partiel": 1, "echec": 2}[r["state"]])
                part.append(f"{icon} {a.safe(r['name'])} : " + (f"{r['files']} fichiers, {a.size(r['bytes'])} copiés" if r["state"] == "ok" else a.safe(r["msg"])[:150]))
        L.append(("Sauvegardes", part or ["Désactivées"]))
        opened = [v.get("title") or "Panne" for k, v in a.open.items() if v.get("sent") and not k.startswith("health:")]
        bad = [r["text"] for r in q("SELECT text FROM events WHERE ts>? AND kind IN('service','down','net') AND (text LIKE '%ne répond plus%' OR text='Le serveur a perdu le réseau') ORDER BY ts", since)]
        down = [s["name"] for s in mon.services.items if not (st := mon.services.status.get(s["id"], {})).get("up", True) and not st.get("off")]
        part = [f"❌ {t}, toujours en cours" for t in opened]
        if not opened:
            part.append("✅ Aucune en ce moment" if not down else "⚠️ À surveiller en ce moment : " + a.safe(", ".join(down))[:120])
        up(2 if opened else 1 if down else 0)
        cut = [t for t in bad if "Network is unreachable" in t]
        bad = [t for t in bad if t not in cut] + ["Le serveur a perdu le réseau"] * bool(len(cut) and "Le serveur a perdu le réseau" not in bad)
        if bad:
            part.append("Terminées ou passées, ces dernières 24 h :" if not opened else "Ces dernières 24 h :")
        for t in dict.fromkeys(bad):
            n = bad.count(t)
            part.append("• " + a.safe(t)[:140] + (f" ({n} fois)" if n > 1 else ""))
        L.append(("Pannes", part[:10]))
        n = mon.net.summary(since)
        if n["up"] is not None:
            up(1 if n["lost"] > 300 else 0)
            L.append(("Internet", [("✅ Aucune coupure" if not n["cuts"] else f"⚠️ {len(n['cuts'])} coupure(s), {a.dur(n['lost'])} au total") + (f", {n['ms']:.0f} ms" if n["ms"] else "")]))
        part = []
        for i, m in mon.machines.items():
            r, name = m["report"], a.safe(mon.label(i))
            h = q("SELECT MAX(temp) t FROM samples WHERE id=? AND ts>?", i, since)[0]["t"]
            if h is not None:
                part.append(f"🌡️ {name} : {h:.0f} °C au plus chaud")
            for d in r.get("disks", []):
                w = a.disk_trouble(d)
                if w:
                    up(2)
                    part.append(f"❌ {name}, {a.safe(d['model'])} : {w}")
            u = r.get("updates") or {}
            if u.get("count"):
                part.append(f"📦 {name} : {u['count']} mise(s) à jour" + (f", dont {u['security']} de sécurité" if u.get("security") else ""))
            if u.get("reboot"):
                part.append(f"🔁 {name} : redémarrage conseillé")
            s = r.get("ssh") or {}
            if s.get("failed"):
                part.append(f"🔒 {name} : {s['failed']} connexion(s) SSH refusée(s)")
        L.append(("Machines", part or ["Rien à signaler"]))
        new = q("SELECT mac FROM devices WHERE known=0")
        if new:
            L.append(("Réseau", [f"❓ {len(new)} appareil(s) inconnu(s) : " + ", ".join(a.safe(mon.label(r["mac"])) for r in new[:5])]))
            up(1)
        y = time.strftime("%Y-%m-%d", time.localtime(now - 86400))
        wh = q("SELECT SUM(wh) w FROM energy WHERE day=?", y)[0]["w"]
        if wh:
            L.append(("Électricité", [f"⚡ {wh / 1000:.2f} kWh hier, soit {wh / 1000 * mon.price:.2f} €".replace(".", ",")]))
        title = ["Tout va bien ce matin", "Quelques points à regarder", "Il y a un problème à régler"][level[0]]
        return title, "\n\n".join(f"**{t}**\n" + "\n".join(p) for t, p in L), level[0]
