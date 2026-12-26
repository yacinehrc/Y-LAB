"""Alertes Discord : un message quand quelque chose ne fonctionne plus, un autre quand c'est réparé."""
import http.client, json, re, threading, time, urllib.error, urllib.request
from collections import deque
from urllib.parse import urlsplit

DISCORD = "https://discord.com"
KINDS = {"service": "Un service ne répond plus", "machine": "Une machine toujours allumée ne répond plus",
         "temp": "Une température est critique", "disk": "Un disque est plein à 90 %", "switch": "Le switch n'est plus lisible",
         "ia": "Le relais de l'IA ne répond plus", "backup": "Une sauvegarde a échoué", "health": "Un disque montre des signes de panne",
         "internet": "Internet a été coupé plus d'une minute", "device": "Un appareil inconnu arrive sur le réseau", "budget": "Le budget électricité est bientôt atteint ou dépassé"}
FIRST = ["service", "machine", "temp", "disk", "switch", "ia"]        # types de la première version : les suivants sont actifs par défaut
DISK_MAX = 50
DELAY = {"service": 60, "machine": 60, "temp": 60, "disk": 60, "switch": 120, "ia": 120, "health": 60}    # secondes avant d'alerter
CALM, START, TICK, GAP = 30, 180, 10, 300
RED, GREEN, BLUE, ORANGE = 0xE5484D, 0x30A46C, 0x7C5CDB, 0xF5A524


def dur(s):
    s = int(max(0, s))
    d, h, m = s // 86400, s % 86400 // 3600, s % 3600 // 60
    return f"{d} j {h} h" if d else f"{h} h {m} min" if h else f"{m} min" if m else f"{s} s"


def safe(t):
    """Un nom d'appareil ne doit ni mettre en forme le message, ni créer de lien."""
    return re.sub(r"([\\*_~`|>\[\]()#])", r"\\\1", str(t))[:200]


def parse_hook(v):
    m = re.fullmatch(r"https://(?:canary\.|ptb\.)?discord(?:app)?\.com/api/(?:v\d+/)?webhooks/(\d+)/([\w-]+)/?", str(v).strip())
    if not m:
        raise ValueError("ce n'est pas un lien de webhook Discord. Il commence par https://discord.com/api/webhooks/")
    return f"{m[1]}/{m[2]}"


def size(b):
    b = b or 0
    for u in ("o", "Ko", "Mo", "Go", "To"):
        if b < 1024 or u == "To":
            return f"{b:.1f} {u}".replace(".0 ", " ").replace(".", ",")
        b /= 1024


class Alerts:
    dur, safe, size = staticmethod(dur), staticmethod(safe), staticmethod(size)

    def __init__(self, mon, parts, save):
        self.mon, self.parts, self.save_cfg = mon, parts, save
        self.cfg = mon.cfg.setdefault("discord", {})
        # {clé: {title, text, fix, since, sent, ok}} : gardé en base pour ne pas répéter une alerte après un redémarrage
        self.open = json.loads(mon.kv("alerts") or "{}")
        self.queue, self.error, self.retry_at = deque(maxlen=50), "", 0
        self.started, self.relay_bad, self.relay_seen = time.time(), 0, mon.kv("relay_seen") == "1"
        self.sending = threading.Lock()

    # -- réglages
    def kinds(self):
        saved, offered = self.cfg.get("kinds", list(KINDS)), self.cfg.get("offered", FIRST)
        return [k for k in KINDS if k in saved or k not in offered]

    def always_on(self, mid):
        """Par défaut : les machines Linux. Un PC Windows s'éteint normalement."""
        v = self.cfg.get("machines", {}).get(mid)
        return self.mon.machines[mid]["report"].get("agent") == "linux" if v is None else v

    def watched(self, mid):
        return self.always_on(mid) and not self.mon.pw.wanted(mid)

    def public(self):
        """Le lien n'est jamais renvoyé à la page : il suffit à écrire dans le salon."""
        return {"on": bool(self.cfg.get("hook")), "error": self.error, "kinds": self.kinds(), "labels": KINDS, "diskMax": self.cfg.get("diskMax", DISK_MAX),
                "machines": [{"id": i, "name": self.mon.label(i), "on": self.always_on(i)} for i in self.mon.machines]}

    def update(self, d):
        """Appelée sous mon.lock."""
        new = dict(self.cfg)
        if d.get("remove"):
            new.pop("hook", None)
        elif str(d.get("hook") or "").strip():
            new["hook"] = parse_hook(d["hook"])
        if isinstance(d.get("kinds"), list):
            new["kinds"], new["offered"] = [k for k in KINDS if k in d["kinds"]], list(KINDS)
        if d.get("diskMax") not in (None, ""):
            try:
                v = float(str(d["diskMax"]).replace(",", "."))
            except ValueError:
                v = 0
            if not 30 <= v <= 70:
                raise ValueError("la limite des disques doit être entre 30 et 70 °C")
            new["diskMax"] = v
        if isinstance(d.get("machines"), dict):
            new["machines"] = {i: bool(v) for i, v in d["machines"].items() if i in self.mon.machines}
        if new.get("hook") != self.cfg.get("hook"):
            self.queue.clear()
            self.error, self.retry_at = "", 0
        self.cfg = self.mon.cfg["discord"] = new
        self.save_cfg(self.mon.cfg)

    # -- envoi
    def post(self, embeds):
        """(envoyé, attente avant de réessayer ou None si c'est inutile, erreur)"""
        hook = self.cfg.get("hook")
        if not hook:
            return False, None, "aucun lien Discord enregistré"
        body = {"username": "Y-LAB", "embeds": embeds, "allowed_mentions": {"parse": []}}
        req = urllib.request.Request(f"{DISCORD}/api/webhooks/{hook}", json.dumps(body).encode(), {
            "Content-Type": "application/json", "User-Agent": "DiscordBot (https://github.com/yacinehrc/Y-LAB, 1.0)"})
        try:
            with urllib.request.urlopen(req, timeout=10):
                return True, 0, ""
        except urllib.error.HTTPError as e:
            if e.code == 429:
                try:
                    wait = float(json.loads(e.read()).get("retry_after", 30))
                except (ValueError, TypeError, OSError):
                    wait = 30
                return False, min(max(wait, 1), 3600), "Discord demande de patienter"
            if e.code in (401, 403, 404):
                return False, None, "Discord refuse le lien : le webhook a été supprimé ou le lien est incomplet"
            return False, 60 if e.code >= 500 else None, f"Discord a répondu par une erreur {e.code}"
        except (OSError, http.client.HTTPException):
            return False, 30, "Discord est injoignable, le serveur n'a peut-être plus Internet"

    def test(self):
        with self.sending:
            ok, _, err = self.post([self.embed("Les alertes fonctionnent", "Tu recevras un message ici si quelque chose tombe en panne.", BLUE)])
        self.error = "" if ok else err
        if ok:
            self.retry_at = 0
        else:
            raise ValueError(err)

    @staticmethod
    def embed(title, text, color, at=None, room=1000):
        return {"title": title[:250], "description": text[:room], "color": color,
                "timestamp": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(at or time.time()))}

    def note(self, kind, title, text, level="info"):
        """Message unique, sans suivi de panne. Sous mon.lock."""
        if self.cfg.get("hook") and kind in self.kinds():
            self.queue.append(self.embed(title, text, {"bad": RED, "warn": ORANGE, "ok": GREEN}.get(level, BLUE)))

    def brief(self, title, text, level):
        if self.cfg.get("hook"):
            self.queue.append(self.embed("☀️ " + title, text, [GREEN, ORANGE, RED][level], room=4000))

    @staticmethod
    def disk_trouble(d):
        """Signe de panne d'un disque, en clair, ou ''."""
        h = d.get("health") or {}
        n = lambda k: h[k] if isinstance(h.get(k), (int, float)) else 0
        if h.get("ok") is False:
            return "le disque annonce lui-même une panne, remplace-le vite"
        lost = max(n("pending"), n("bad"))
        if lost:
            return f"{lost:.0f} secteur(s) illisible(s), sauvegarde ce qu'il contient et prévois son remplacement"
        if n("realloc") >= 10:
            return f"{n('realloc'):.0f} secteurs remplacés, il s'use"
        if n("wear") >= 90:
            return f"usé à {n('wear'):.0f} %"
        return ""

    def extras(self):
        """Appareils inconnus et budget électricité. Sous mon.lock."""
        mon, now = self.mon, time.time()
        for mac, t in list(mon.fresh.items()):
            d = mon.devices.get(mac)
            if not d or d["known"]:
                del mon.fresh[mac]
            elif now - t > 40:                  # le temps de trouver son adresse et son nom
                del mon.fresh[mac]
                what = mon.vendor(mac) or ("adresse MAC aléatoire, souvent un téléphone" if int(mac[:2], 16) & 2 else "fabricant inconnu")
                port = mon.present.get(mac)
                self.note("device", "❓ Appareil inconnu sur le réseau", f"{safe(mon.label(mac))}\nAdresse IP : {d['ip'] or 'inconnue'}\nMAC : {mac}\n{safe(what)}"
                          + (f"\nPort {port} du switch" if port and d["wired"] else "") + "\nSi tu le connais, dis-le dans la liste des appareils du dashboard.", "warn")
        if mon.budget and now - getattr(self, "budget_at", 0) > 600:
            self.budget_at, month = now, time.strftime("%Y-%m")
            spent = mon.month_wh(month) / 1000 * mon.price
            step = "100" if spent >= mon.budget else "80" if spent >= .8 * mon.budget else ""
            if step and mon.kv("budget_sent") not in (f"{month}:{step}", f"{month}:100"):
                mon.kv("budget_sent", f"{month}:{step}")
                self.note("budget", "⚡ Budget électricité " + ("dépassé" if step == "100" else "bientôt atteint"),
                          f"{spent:.2f} € dépensés ce mois-ci, pour un budget de {mon.budget:.2f} €.".replace(".", ",", 1).replace(".", ",", 1), "bad" if step == "100" else "warn")

    def flush(self):
        """Sans Internet, les messages attendent et partent au retour, avec leur heure d'origine."""
        with self.sending:
            while self.queue and time.time() >= self.retry_at:
                batch = list(self.queue)[:10]
                ok, wait, self.error = self.post(batch)
                if not ok and wait is not None:
                    self.retry_at = time.time() + wait
                    return
                for _ in range(min(len(batch), len(self.queue))):
                    self.queue.popleft()

    # -- détection
    def problems(self):
        """({clé: (titre, détail, titre une fois réparé)}, clés dont on ne sait rien pour l'instant)"""
        mon, now, bad, unknown = self.mon, time.time(), {}, set()
        asleep = {m["report"].get("ip") for i, m in mon.machines.items() if not m["online"] and not self.watched(i)}
        for s in mon.services.items:
            key, st = "service:" + s["id"], mon.services.status.get(s["id"])
            if st is None or (not st["up"] and urlsplit(s["url"]).hostname in asleep):
                unknown.add(key)
            elif not st["up"]:
                bad[key] = (f"{safe(s['name'])} ne répond plus", f"{st['why'][:1].upper() + st['why'][1:]}.\n{s['url']}", f"{safe(s['name'])} fonctionne de nouveau")
        for mid, m in mon.machines.items():
            name = safe(mon.label(mid))
            if not m["online"]:
                unknown |= {k for k in self.open if k.startswith((f"temp:{mid}:", f"disk:{mid}:", f"health:{mid}:"))}
                if self.watched(mid):
                    bad["machine:" + mid] = (f"{name} ne répond plus", "La machine est éteinte, débranchée, ou son agent est arrêté.", f"{name} est de retour")
                continue
            top = self.cfg.get("diskMax", DISK_MAX)
            for d in m["report"].get("disks", []):
                who, c, key = f"{safe(d.get('model'))}" + (" (DAS)" if d.get("usb") else ""), d.get("c"), f"temp:{mid}:disk-{d.get('dev')}"
                if d.get("kind") != "NVMe" and c is not None and (c > top - 3 if self.open.get(key, {}).get("sent") else c > top):
                    bad[key] = (f"{name} : un disque chauffe", f"{who} : {c:.0f} °C, limite {top:.0f} °C. Vérifie la ventilation.", f"{name} : {who} a refroidi")
                w = self.disk_trouble(d)
                if w:
                    bad[f"health:{mid}:{d.get('dev')}"] = (f"{name} : disque fragile", f"{who} : {w}.", f"{name} : {who} ne signale plus de problème")
            for part, c, _, hi, crit in self.parts({**m["report"], "disks": [d for d in m["report"].get("disks", []) if d.get("kind") == "NVMe"]}):
                key = f"temp:{mid}:{part}"
                # Une fois l'alerte lancée, elle tient jusqu'au retour sous le seuil « élevé ».
                if c is not None and c >= (hi if self.open.get(key, {}).get("sent") else crit):
                    bad[key] = (f"{name} chauffe trop", f"{safe(part)} : {c:.0f} °C, seuil critique {crit} °C.", f"{name} : {safe(part)} a refroidi")
            for f in m["report"].get("fs", []):
                key, p = f"disk:{mid}:{f['mount']}", 100 * f["used"] / max(f["total"], 1)
                if p >= (88 if self.open.get(key, {}).get("sent") else 90):
                    bad[key] = (f"{name} : disque presque plein", f"{safe(f['mount'])} est rempli à {p:.0f} %.", f"{name} : {safe(f['mount'])} a de nouveau de la place")
        if mon.has_switch and mon.switch_error and now - max(mon.switch_seen, self.started) > 20:
            bad["switch:"] = ("Le switch n'est plus lisible", safe(mon.switch_error)[:1].upper() + safe(mon.switch_error)[1:] + ".", "Le switch est de nouveau lisible")
        if self.relay_seen and self.relay_bad >= 2:
            bad["ia:"] = ("Le relais de l'IA ne répond plus", "Sur le serveur : `systemctl status ia-reveil`", "Le relais de l'IA fonctionne de nouveau")
        return bad, unknown

    def relay(self):
        """« / » est servi par le relais lui-même : le PC reste éteint."""
        try:
            c, r = self.mon.ia.call("/", timeout=6)
            r.read()
            c.close()
            ok = r.status == 200
        except (OSError, http.client.HTTPException):
            ok = False
        self.relay_bad = 0 if ok else self.relay_bad + 1
        if ok and not self.relay_seen:
            with self.mon.lock:
                self.mon.kv("relay_seen", "1")
            self.relay_seen = True

    def tick(self):
        now, kinds, on = time.time(), self.kinds(), bool(self.cfg.get("hook"))
        with self.mon.lock:
            before = json.dumps(self.open)
            bad, unknown = self.problems()
            bad = {k: v for k, v in bad.items() if on and k.split(":")[0] in kinds}
            for k, (title, text, fixed) in bad.items():
                a = self.open.setdefault(k, {"since": now, "sent": False})
                a.update(title=title, fixed=fixed, ok=None)
                # Juste après un démarrage du serveur, les services ont le temps de se lancer.
                if not a["sent"] and now - a["since"] >= DELAY[k.split(":")[0]] and now - self.started >= START:
                    a["sent"] = True
                    self.queue.append(self.embed("🔴 " + title, text, RED, a["since"]))
            alive = {"service:" + s["id"] for s in self.mon.services.items}
            for k in [k for k in self.open if k not in bad]:
                a, kind = self.open[k], k.split(":")[0]
                gone = not on or kind not in kinds or (kind == "service" and k not in alive) \
                    or (kind in ("machine", "temp", "disk", "health") and k[len(kind) + 1:][:17] not in self.mon.machines) \
                    or (kind == "machine" and not self.watched(k[8:25]))
                if gone or (not a["sent"] and k not in unknown):
                    del self.open[k]              # supprimé, décoché, ou panne trop brève pour déranger
                elif k not in unknown:
                    a["ok"] = a.get("ok") or now
                    if now - a["ok"] >= CALM:
                        self.queue.append(self.embed("🟢 " + a["fixed"], f"La panne a duré {dur(a['ok'] - a['since'])}.", GREEN, a["ok"]))
                        del self.open[k]
            if json.dumps(self.open) != before:
                self.mon.kv("alerts", json.dumps(self.open))
            self.extras()
            self.mon.kv("alive", str(now))

    def loop(self):
        last = float(self.mon.kv("alive") or 0)
        if last and time.time() - last > GAP and self.cfg.get("hook"):
            self.queue.append(self.embed("🟠 La surveillance était arrêtée", f"Elle reprend après {dur(time.time() - last)} d'arrêt : le serveur était éteint, sans courant, ou le dashboard arrêté.", 0xF5A524))
        n = 0
        while True:
            if n % 3 == 0:
                self.relay()
            n += 1
            self.tick()
            self.flush()
            time.sleep(TICK)
