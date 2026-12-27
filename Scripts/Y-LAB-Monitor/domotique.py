"""Lumières LSC Smart Connect / Tuya, pilotées directement sur le réseau local.

La clé de chaque appareil est lue une seule fois chez Tuya, avec un compte développeur gratuit. Ensuite, plus rien
ne passe par Internet. Le chiffrement vient de TinyTuya (lib/, MIT) ; le format des zones et des animations a été
établi par tuya-lamp-local (MIT, https://github.com/kahel-soft/tuya-lamp-local)."""
import base64, hashlib, hmac, json, re, secrets, socket, sys, threading, time, urllib.error, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent / "lib"))
REGIONS = {"eu": ("Europe centrale", "openapi.tuyaeu.com"), "eu-w": ("Europe de l'Ouest", "openapi-weaz.tuyaeu.com"),
           "us": ("Amérique Ouest", "openapi.tuyaus.com"), "us-e": ("Amérique Est", "openapi-ueaz.tuyaus.com")}
VERSIONS = (3.5, 3.4, 3.3)
PORT = 6668
ANIMS = {1: "Fixe", 2: "Sauts", 3: "Respiration", 4: "Scintillement", 5: "Arc-en-ciel", 6: "Météore", 7: "Empilement", 8: "Chute",
         9: "Poursuite", 10: "Vague", 11: "Défilement", 12: "Feu d'artifice", 13: "Flash", 14: "Fondu", 15: "Ouverture", 16: "Étoile filante"}
SIMPLE = {1: 0, 2: 1, 3: 2, 13: 1, 14: 2}                 # lampes sans zones : fixe, saut ou fondu
ZONED = {"46", "47", "51", "52", "53", "56", "61"}        # un seul de ces réglages suffit à reconnaître une barre à zones

MAXZ = 20                                                 # Tuya découpe une barre en 20 zones au plus, quel que soit son nombre de LEDs


class Erreur(ValueError):
    pass


def clamp(v, lo, hi):
    try:
        return max(lo, min(hi, int(round(float(v)))))
    except (TypeError, ValueError, OverflowError):
        raise Erreur("valeur invalide") from None


def color(c, dim=100):
    """[teinte 0-360, saturation 0-100, luminosité 0-100]"""
    if not isinstance(c, list) or len(c) < 2:
        raise Erreur("couleur invalide")
    return [clamp(c[0], 0, 360) % 360, clamp(c[1], 0, 100), clamp(c[2] if len(c) > 2 else dim, 0, 100)]


# ------------------------------------------------------------------ formats Tuya
def hsv_hex(c):
    return f"{c[0]:04x}{c[1] * 10:04x}{max(c[2] * 10, 10):04x}"


def fit(zones, n=MAXZ):
    """Ramène un dessin trop long à n zones."""
    return zones if len(zones) <= n else [zones[i * len(zones) // n] for i in range(n)]


def paint(zones, smooth):
    """DP 61 : une couleur de fond, puis chaque autre couleur sur ses zones. Une zone à None reste éteinte."""
    n, groups, off = len(zones), {}, []
    for i, z in enumerate(zones, 1):
        if z is None or z[2] <= 0:
            off.append(i)
        else:
            groups.setdefault(tuple(z), []).append(i)

    def pack(tool, c, where=None):
        h, s, v = c[0], c[1] * 10, c[2] * 10
        raw = [0, tool, int(smooth), n, 0 if tool == 1 else 1, h >> 8, h & 255, s >> 8, s & 255, v >> 8, v & 255]
        return base64.b64encode(bytes(raw + ([0x80 | len(where), *where] if where else []))).decode()
    order = sorted(groups.items(), key=lambda g: -len(g[1]))
    out = [pack(1, order[0][0])] if order else []
    out += [pack(2, c, w) for c, w in order[1:]]
    return out + ([pack(3, (0, 0, 0), off)] if off else [])


def animation(a, dps):
    """{réglage: valeur} pour une animation, selon ce que comprend l'appareil."""
    cols, anim, speed, dim = a["colors"], a["anim"], a["speed"], a["dim"]
    if "56" in dps and "51" not in dps:                   # variante de certaines barres récentes
        raw = [1, 200, anim, speed, speed, 0x60, 0, 0]
        for c in cols:
            raw += [dim, c[0] >> 8, c[0] & 255, c[1], 0, 0, 0, 0]
        return {"56": base64.b64encode(bytes(raw)).decode()}
    if ZONED & set(dps):
        raw = [1, 200, anim, speed, speed, 0xE0, 0, 0, dim]
        for c in cols:
            raw += [c[0] >> 8, c[0] & 255, c[1]]
        return {"51": base64.b64encode(bytes(raw)).decode()}
    # Lampe classique : une étape par couleur
    mode, t = SIMPLE.get(anim, 2), max(1, min(100, speed))
    if mode and len(cols) == 1:
        cols = [cols[0], [cols[0][0], cols[0][1], 5]]
    steps = "".join(f"{t:02x}{t:02x}{mode:02x}{c[0]:04x}{c[1] * 10:04x}{max(10, (c[2] if len(c) > 2 and c[2] < 100 else dim) * 10):04x}00000000" for c in cols)
    return {"25": "07" + steps}


def check_look(k, d):
    """Vérifie une composition venue de la page."""
    if k == "color":
        return {"color": color(d.get("color"))}
    if k == "white":
        return {"dim": clamp(d.get("dim", 100), 1, 100), "warm": clamp(d.get("warm", 50), 0, 100)}
    if k == "zones":
        z = d.get("zones")
        if not isinstance(z, list) or not 1 <= len(z) <= 120:
            raise Erreur("zones invalides")
        return {"zones": fit([None if x is None else color(x) for x in z]), "smooth": bool(d.get("smooth"))}
    if k == "anim":
        c = d.get("colors")
        if not isinstance(c, list) or not 1 <= len(c) <= 8:
            raise Erreur("choisis entre 1 et 8 couleurs")
        a = clamp(d.get("anim", 10), 1, 16)
        return {"colors": [color(x) for x in c], "anim": a, "speed": clamp(d.get("speed", 60), 1, 100), "dim": clamp(d.get("dim", 100), 1, 100)}
    raise Erreur("type de composition inconnu")


# ------------------------------------------------------------------ Tuya, une seule fois
def cloud_devices(key, secret, region):
    """Appareils du compte Smart Life lié au projet : [{id, name, key, category}]"""
    host, token = REGIONS[region][1], ""

    def get(path):
        t = str(int(time.time() * 1000))
        text = f"{key}{token}{t}GET\n{hashlib.sha256(b'').hexdigest()}\n\n{path}"
        h = {"client_id": key, "t": t, "sign_method": "HMAC-SHA256", "sign": hmac.new(secret.encode(), text.encode(), hashlib.sha256).hexdigest().upper()}
        if token:
            h["access_token"] = token
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{host}{path}", headers=h), timeout=15) as r:
                d = json.loads(r.read())
        except (OSError, ValueError) as e:
            raise Erreur(f"Tuya est injoignable ({getattr(e, 'reason', e)})") from None
        if d.get("success"):
            return d.get("result")
        code, msg = d.get("code"), str(d.get("msg") or "")
        raise Erreur({1004: "l'Access Secret est incorrect", 1005: "l'Access ID est incorrect", 2009: "l'Access ID est incorrect",
                      28841105: "le projet Tuya n'a pas accès au service « IoT Core » : dans Service API, clique sur Go to Authorize",
                      28841002: "l'abonnement « IoT Core » du projet Tuya a expiré : prolonge-le gratuitement dans Cloud, puis IoT Core",
                      28841107: "ce centre de données n'est pas activé dans ton projet Tuya : choisis une autre région",
                      1106: "le projet Tuya n'a pas la permission. Vérifie la région et le lien avec Smart Life"}.get(code, f"Tuya répond : {msg[:150]} ({code})"))
    token = (get("/v1.0/token?grant_type=1") or {}).get("access_token", "")
    out, row = [], ""
    for _ in range(20):
        r = get("/v1.0/iot-01/associated-users/devices?" + (f"last_row_key={row}&" if row else "") + "size=50") or {}
        out += r.get("devices") or r.get("list") or []
        row = r.get("last_row_key") or ""
        if not r.get("has_more") or not row:
            break
    return [{"id": x["id"], "name": x.get("name") or x.get("product_name") or "Lumière", "key": x["local_key"], "category": x.get("category", "")}
            for x in out if x.get("id") and x.get("local_key") and not x.get("sub")]


# ------------------------------------------------------------------ un appareil
class Light:
    def __init__(self, home, i):
        self.home, self.id = home, i
        self.want, self.cond, self.alive = {}, threading.Condition(), True
        self.dps, self.online, self.error, self.dev, self.seen, self.tries = {}, False, "", None, 0, 0
        threading.Thread(target=self.loop, daemon=True).start()

    @property
    def cfg(self):
        return self.home.devices.get(self.id) or {}

    def push(self, *packets, fresh=True):
        """Demandes en attente. Pendant qu'on fait glisser un curseur, seule la dernière valeur compte."""
        with self.cond:
            if fresh:
                self.want.clear()               # une nouvelle ambiance remplace celle qui attend encore
            for p in packets:
                for k, v in p.items():
                    self.want.pop(k, None)
                    self.want[k] = v
            self.cond.notify()

    def link(self):
        import tinytuya
        c = self.cfg
        if not c.get("ip") or not c.get("version"):
            self.find()
            c = self.cfg
        d = tinytuya.Device(self.id, c["ip"], c["key"], version=float(c["version"]), connection_timeout=4, connection_retry_limit=1,
                            connection_retry_delay=0, persist=True, port=c.get("port", PORT))
        d.set_socketNODELAY(True)
        return d

    def ask(self, call):
        """Une demande, avec une nouvelle connexion si l'ancienne est morte."""
        for n in (0, 1):
            if not self.dev:
                self.dev = self.link()
            r = call(self.dev)
            if not (isinstance(r, dict) and r.get("Err")):
                return r
            self.close()
            code = str(r["Err"])
        if code in ("914", "904", "900"):
            raise Erreur("elle ne répond plus. Si tu l'as rajoutée dans Smart Life entre-temps, récupère à nouveau les clés" if self.seen
                         else "la clé est refusée, récupère à nouveau les clés")
        raise Erreur("elle ne répond pas")

    def drain(self):
        """Vide les réponses aux commandes envoyées sans attendre, sinon elles passeraient pour l'état actuel."""
        if self.dev:
            self.dev.set_socketTimeout(.25)
            try:
                for _ in range(80):
                    r = self.dev.receive()
                    if not r or r.get("Err"):
                        break
            finally:
                self.dev and self.dev.set_socketTimeout(4)

    def close(self):
        try:
            self.dev and self.dev.close()
        except OSError:
            pass
        self.dev = None

    def find(self):
        """Cherche l'adresse et la version du protocole de l'appareil sur le réseau."""
        import tinytuya
        with self.home.scan:                        # une recherche à la fois
            for ip, x in (self.home.announced() or {}).items():
                if x.get("gwId") == self.id and x.get("version"):
                    return self.home.remember(self.id, ip, float(x["version"]))
            fixed = self.cfg.get("ip")
            taken = {c.get("ip") for i, c in self.home.devices.items() if i != self.id}
            around = {fixed} if fixed else self.home.listening() - taken
            for ip in around:
                for v in VERSIONS:
                    d = tinytuya.Device(self.id, ip, self.cfg["key"], version=v, connection_timeout=3, connection_retry_limit=1, connection_retry_delay=0, port=self.cfg.get("port", PORT))
                    r = d.status()
                    d.close()
                    if isinstance(r, dict) and r.get("dps"):
                        return self.home.remember(self.id, ip, v)
        raise Erreur("un appareil répond, mais pas avec cette clé. Récupère à nouveau les clés" if around and not fixed else "introuvable sur le réseau")

    def loop(self):
        last, sent = 0, False
        while self.alive:
            with self.cond:
                if not self.want:
                    # Lecture fréquente quand le dashboard est ouvert, sinon rare. Après plusieurs échecs, on espace.
                    gap = 1 if sent else (8 if self.home.mon.clients else 60) if self.online else min(300, 10 * 2 ** min(self.tries, 5))
                    if self.tries == 1:
                        gap = 3                     # une seule réponse manquée : on vérifie avant de la dire injoignable
                    self.cond.wait(max(.05, gap - (time.time() - last)))
                want, self.want = self.want, {}
            if not self.alive:
                break
            try:
                if want:
                    many = want.pop("_series", None)
                    if want:
                        self.ask(lambda d: d.set_multiple_values(want, nowait=True))
                        sent = True
                        self.dps.update(want)
                    for k, vals in many or []:           # zones : plusieurs messages de suite sur le même réglage
                        for v in vals:
                            if self.want:                    # une demande plus récente est arrivée
                                break
                            self.ask(lambda d, v=v: d.set_value(k, v, nowait=True))
                            time.sleep(.15)
                            sent = True
                if not want:
                    if sent:
                        self.drain()
                        sent = False
                    r = self.ask(lambda d: d.status())
                    if isinstance(r, dict) and r.get("dps"):
                        self.dps.update({str(k): v for k, v in r["dps"].items()})
                    last = time.time()
                self.online, self.error, self.seen, self.tries = True, "", time.time(), 0
            except ImportError as e:
                self.online, self.error, last = False, f"il manque un module Python ({e.name}) : relance install-serveur.sh", time.time()
                self.tries = 5
            except Exception as e:
                self.close()
                last, self.tries = time.time(), self.tries + 1
                if self.online and self.tries > 1:
                    print(f"[domotique] {self.cfg.get('name')} ne répond plus, dernier envoi : {self.cfg.get('last', {}).get('kind')}", flush=True)
                self.online = self.online and self.tries < 2
                self.error = str(e) if isinstance(e, Erreur) else f"erreur {type(e).__name__}"
                if self.tries in (3, 9) and "refusée" not in self.error:       # son adresse a peut-être changé
                    self.home.forget_ip(self.id)
            self.home.mon.dirty.set()
        self.close()

    def stop(self):
        self.alive = False
        with self.cond:
            self.cond.notify()

    def wake(self):
        with self.cond:
            self.tries = 0
            self.cond.notify()

    # -- lecture
    def zoned(self):
        z = self.cfg.get("zoned")
        return bool(ZONED & set(self.dps)) if z is None else z

    def public(self):
        d, c = self.dps, self.cfg
        power = "20" if "20" in d else "1" if "1" in d else "20"
        col = d.get("24")
        hsv = None
        if isinstance(col, str) and re.fullmatch(r"[0-9a-fA-F]{12}", col):
            hsv = [int(col[:4], 16) % 360, round(int(col[4:8], 16) / 10), round(int(col[8:], 16) / 10)]
        return {"id": self.id, "name": c.get("name"), "online": self.online, "error": self.error, "ip": c.get("ip"), "found": bool(c.get("ip")),
                "on": bool(d.get(power)), "mode": d.get("21"), "color": hsv,
                "dim": round(d["22"] / 10) if isinstance(d.get("22"), int) else None, "warm": round(d["23"] / 10) if isinstance(d.get("23"), int) else None,
                "can": {"color": "24" in d, "white": "22" in d, "warm": "23" in d, "zones": self.zoned(), "anim": "25" in d or self.zoned()},
                "zones": clamp(c.get("count") or MAXZ, 1, MAXZ), "last": c.get("last"), "zonedSet": c.get("zoned")}


class Home:
    def __init__(self, mon, save):
        self.mon, self.save_cfg, self.scan = mon, save, threading.Lock()
        self.cfg = mon.cfg.setdefault("domotique", {})
        self.devices = self.cfg.setdefault("devices", {})
        self.looks = json.loads(mon.kv("looks") or "[]")
        for x in [x["data"] for x in self.looks] + [d["last"] for d in self.devices.values() if d.get("last")]:
            if x.get("zones"):
                x["zones"] = fit(x["zones"])
        self.lights = {i: Light(self, i) for i in self.devices}

    def save(self):
        with self.mon.lock:
            self.save_cfg(self.mon.cfg)

    # -- réseau
    def announced(self):
        """Les appareils Tuya s'annoncent d'eux-mêmes sur le réseau."""
        try:
            import tinytuya
            return tinytuya.deviceScan(verbose=False, maxretry=10, color=False, poll=False)
        except ImportError:
            raise
        except Exception as e:
            print(f"écoute des annonces Tuya impossible : {e}", flush=True)
            return {}

    def listening(self):
        """Adresses du réseau où le port Tuya est ouvert."""
        me = self.mon.my_ip.rsplit(".", 1)
        if len(me) != 2:
            return set()

        def test(ip):
            try:
                socket.create_connection((ip, PORT), timeout=1).close()
                return ip
            except OSError:
                return None
        with ThreadPoolExecutor(64) as ex:
            return {x for x in ex.map(test, [f"{me[0]}.{n}" for n in range(1, 255)]) if x}

    def remember(self, i, ip, version):
        self.devices[i].update(ip=ip, version=version)
        self.save()
        print(f"[domotique] {self.devices[i]['name']} trouvée : {ip}, protocole {version}", flush=True)

    def forget_ip(self, i):
        if i in self.devices and not self.devices[i].get("fixed"):
            self.devices[i].pop("ip", None)

    # -- page
    def public(self):
        """Les clés ne quittent jamais le serveur."""
        return {"lights": [l.public() for l in self.lights.values()], "looks": self.looks, "anims": ANIMS, "regions": {k: v[0] for k, v in REGIONS.items()}}

    def add(self, i, name, key, ip=None):
        with self.mon.lock:
            old = self.devices.get(i, {})
            self.devices[i] = {**old, "name": old.get("name") or str(name)[:40], "key": key, **({"ip": ip, "fixed": True} if ip else {})}
            self.save()
            if i in self.lights:
                self.lights[i].seen = 0
                self.lights[i].close()
                self.lights[i].wake()
            else:
                self.lights[i] = Light(self, i)

    def light(self, d):
        l = self.lights.get(str(d.get("id") or ""))
        if not l:
            raise Erreur("lumière inconnue")
        return l

    def do(self, d):
        """Demande de la page. Rend un résultat à afficher."""
        op = d.get("op")
        if op == "cloud":
            key, secret, region = (str(d.get(k) or "").strip() for k in ("key", "secret", "region"))
            if not re.fullmatch(r"\w{10,40}", key) or not re.fullmatch(r"\w{16,64}", secret) or region not in REGIONS:
                raise Erreur("Access ID ou Access Secret incomplet")
            found = cloud_devices(key, secret, region)       # le secret n'est pas gardé
            if not found:
                raise Erreur("aucun appareil dans ce projet Tuya. Vérifie que la barre est dans Smart Life et que le compte est lié au projet")
            for x in found:
                self.add(x["id"], x["name"], x["key"])
            return {"added": [x["name"] for x in found]}
        if op == "manual":
            i, key, ip = (str(d.get(k) or "").strip() for k in ("device", "key", "ip"))
            if not re.fullmatch(r"\w{10,40}", i) or not 16 <= len(key) <= 32 or not key.isprintable():
                raise Erreur("identifiant ou clé locale invalide. La clé fait 16 caractères")
            if ip and not re.fullmatch(r"\d{1,3}(\.\d{1,3}){3}", ip):
                raise Erreur("adresse IP invalide")
            self.add(i, d.get("name") or "Lumière", key, ip or None)
            return {"added": [self.devices[i]["name"]]}
        if op == "forget":
            l = self.light(d)
            l.stop()
            with self.mon.lock:
                del self.lights[l.id], self.devices[l.id]
                self.save()
        elif op == "settings":
            l = self.light(d)
            name, z = str(d.get("name") or "").strip()[:40], d.get("zoned")
            if not name:
                raise Erreur("donne un nom à la lumière")
            self.devices[l.id].update(name=name, count=clamp(d.get("count") or MAXZ, 1, MAXZ), zoned=z if isinstance(z, bool) else None)
            self.save()
        elif op == "retry":
            l = self.light(d)
            self.forget_ip(l.id)
            l.wake()
        elif op == "power":
            l = self.light(d)
            k = "20" if "20" in l.dps or "1" not in l.dps else "1"
            l.push({k: bool(d.get("on"))}, fresh=not d.get("on"))
            l.dps[k] = bool(d.get("on"))
        elif op == "look":
            l = self.light(d)
            self.apply(l, d.get("kind"), check_look(d.get("kind"), d.get("data") or {}))
        elif op == "save":
            name = str(d.get("name") or "").strip()[:30]
            if not name:
                raise Erreur("donne un nom à la composition")
            look = {"id": secrets.token_hex(4), "name": name, "kind": d.get("kind"), "data": check_look(d.get("kind"), d.get("data") or {})}
            with self.mon.lock:
                self.looks = ([x for x in self.looks if x["name"].lower() != name.lower()] + [look])[-60:]
                self.mon.kv("looks", json.dumps(self.looks))
        elif op == "unsave":
            with self.mon.lock:
                self.looks = [x for x in self.looks if x["id"] != d.get("look")]
                self.mon.kv("looks", json.dumps(self.looks))
        else:
            raise Erreur("demande inconnue")
        return {"ok": True}

    def apply(self, l, kind, x):
        if not l.online:
            raise Erreur(f"{l.cfg.get('name')} n'est pas joignable : {l.error or 'recherche en cours'}")
        can = l.public()["can"]
        if kind == "white":
            if not can["white"]:
                raise Erreur("cette lumière n'a pas de réglage du blanc")
            l.push({"20": True, "21": "white", "22": x["dim"] * 10, **({"23": x["warm"] * 10} if can["warm"] else {})})
        elif kind == "color":
            l.push({"20": True, "21": "colour", "24": hsv_hex(x["color"])})
        elif kind == "zones":
            if not can["zones"]:
                raise Erreur("cette lumière n'a qu'une seule zone")
            first, *more = paint(x["zones"], x["smooth"])
            l.push({"20": True, "21": "colour", "61": first, "_series": [["61", more]]})
        else:
            l.push({"20": True, "21": "scene", **animation(x, l.dps if can["zones"] == bool(ZONED & set(l.dps)) else {**l.dps, "53": 0} if can["zones"] else {})})
        if kind != "color" or not d_same(l.cfg.get("last"), kind):
            self.devices[l.id]["last"] = {"kind": kind, **x}
            self.save()
        else:
            self.devices[l.id]["last"] = {"kind": kind, **x}


def d_same(last, kind):
    """Évite d'écrire sur le disque à chaque mouvement du curseur de couleur."""
    return bool(last) and last.get("kind") == kind
