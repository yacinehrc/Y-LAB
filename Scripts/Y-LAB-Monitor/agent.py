#!/usr/bin/env python3
import glob, http.client, json, os, re, shutil, stat, subprocess, sys, threading, time, urllib.request
from urllib.parse import urlsplit


def rd(p, d=""):
    try:
        with open(p, errors="replace") as f:
            return f.read().strip()
    except OSError:
        return d


def run(*cmd, timeout=15):
    try:
        return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout).stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def cached(ttl):
    def deco(f):
        box = {"t": -1e9, "v": None}

        def w():
            if time.monotonic() - box["t"] > ttl:
                box["v"], box["t"] = f(), time.monotonic()
            return box["v"]
        w.box = box
        return w
    return deco


@cached(3600)
def identity():
    m = re.search(r"model name\s*:\s*(.+)", rd("/proc/cpuinfo"))
    o = re.search(r'PRETTY_NAME="?([^"\n]+)', rd("/etc/os-release"))
    prod, vend = rd("/sys/class/dmi/id/product_name"), rd("/sys/class/dmi/id/sys_vendor")
    if "lenovo" in vend.lower():
        prod = "Lenovo " + (rd("/sys/class/dmi/id/product_version") or prod)
    if re.search(r"to be filled|system product|default string|^$", prod, re.I):
        prod = ""
    return {"host": os.uname().nodename, "os": o[1] if o else "Linux", "kernel": os.uname().release,
            "product": prod, "cpu_model": re.sub(r"\((R|TM)\)|CPU|@.*", "", m[1]).strip() if m else ""}


def default_iface():
    for line in rd("/proc/net/route").splitlines()[1:]:
        f = line.split()
        if f[1] == "00000000" and f[2] != "00000000":
            return f[0]
    return ""


def physical():
    return [os.path.basename(p) for p in sorted(glob.glob("/sys/class/net/*"))
            if os.path.exists(p + "/device") and not os.path.exists(p + "/wireless")]


def net():
    dflt, phys = default_iface(), physical()
    order = sorted(set(phys + ([dflt] if dflt else [])), key=lambda i: (i != dflt, i not in phys, i))
    macs = []
    for i in order:
        m = rd(f"/sys/class/net/{i}/address")
        if re.fullmatch(r"([0-9a-f]{2}:){5}[0-9a-f]{2}", m) and m != "00:00:00:00:00:00" and m not in macs:
            macs.append(m)
    card = dflt if dflt in phys else next((i for i in phys if rd(f"/sys/class/net/{i}/carrier") == "1"), dflt)
    st = f"/sys/class/net/{card}/statistics/"
    sp = rd(f"/sys/class/net/{card}/speed")
    ip = re.search(r"inet (\S+?)/", run("ip", "-4", "-o", "addr", "show", "dev", dflt)) if dflt else None
    return macs, ip[1] if ip else "", {"iface": card, "mbps": int(sp) if sp.isdigit() else 0,
                                       "rx": int(rd(st + "rx_bytes") or 0), "tx": int(rd(st + "tx_bytes") or 0)}


def wol(card):
    """La carte réseau est-elle réglée pour rallumer la machine ? None si on ne sait pas."""
    return {"enabled": True, "disabled": False}.get(rd(f"/sys/class/net/{card}/device/power/wakeup"))


def cpu_ticks():
    out = []
    for line in rd("/proc/stat").splitlines():
        if line.startswith("cpu"):
            v = [int(x) for x in line.split()[1:9]]
            out.append((sum(v), v[3] + v[4]))
    return out


def memory():
    m = {k: int(v) * 1024 for k, v in re.findall(r"^(\w+):\s+(\d+) kB", rd("/proc/meminfo"), re.M)}
    return {"total": m["MemTotal"], "used": m["MemTotal"] - m.get("MemAvailable", m["MemFree"]),
            "swap_total": m.get("SwapTotal", 0), "swap_used": m.get("SwapTotal", 0) - m.get("SwapFree", 0)}


CHIPS = {"coretemp": "Processeur", "k10temp": "Processeur", "zenpower": "Processeur", "acpitz": "Carte mère",
         "nvme": "SSD NVMe", "drivetemp": "Disque", "amdgpu": "Carte graphique", "radeon": "Carte graphique",
         "iwlwifi_1": "Carte Wi-Fi", "nouveau": "Carte graphique", "pch_skylake": "Chipset",
         "jc42": "RAM", "spd5118": "RAM", "soc_dts0": "Processeur", "soc_dts1": "Processeur"}


def temps_fans():
    temps, fans = [], []
    for h in sorted(glob.glob("/sys/class/hwmon/hwmon*")):
        chip = rd(h + "/name")
        comp = CHIPS.get(chip, "Chipset" if chip.startswith("pch") else "Carte Wi-Fi" if "wifi" in chip else chip)
        disk = ""
        if chip in ("drivetemp", "nvme"):
            d = glob.glob(h + "/device/block/*") or glob.glob(h + "/device/nvme*n*")
            disk = os.path.basename(d[0]) if d else ""
        for p in sorted(glob.glob(h + "/temp*_input")):
            try:
                c = int(rd(p)) / 1000
            except ValueError:
                continue
            if 0 < c < 130:
                temps.append({"comp": comp, "name": rd(p.replace("_input", "_label")) or disk, "c": round(c, 1), "disk": disk})
        for p in sorted(glob.glob(h + "/fan*_input")):
            v = rd(p)
            if v.isdigit():
                fans.append({"name": rd(p.replace("_input", "_label")) or f"{comp} {os.path.basename(p)[:4]}", "rpm": int(v)})
    if not any(t["comp"] == "Processeur" for t in temps):
        for z in sorted(glob.glob("/sys/class/thermal/thermal_zone*")):
            typ, v = rd(z + "/type"), rd(z + "/temp")
            if v.lstrip("-").isdigit() and 0 < int(v) / 1000 < 130 and re.search("cpu|pkg|soc|dts", typ, re.I):
                temps.append({"comp": "Processeur", "name": typ, "c": round(int(v) / 1000, 1), "disk": ""})
    return temps, fans


@cached(300)
def smart_temps():
    out = {}
    if shutil.which("smartctl") and os.geteuid() == 0:
        for p in glob.glob("/sys/block/sd*"):
            dev = os.path.basename(p)
            for args in ((), ("-d", "sat"), ("-d", "sat,12"), ("-d", "usbjmicron")):
                txt = run("smartctl", "-n", "standby", "-H", "-A", "-j", *args, "/dev/" + dev)
                try:
                    d = json.loads(txt)
                except ValueError:
                    d = {}
                c = d.get("temperature", {}).get("current")
                if c or re.search(r"in standby mode", txt, re.I):
                    out[dev] = (c, not c)
                    if c:
                        HEALTH[dev] = health(d)
                    break
        for p in glob.glob("/dev/nvme[0-9]"):
            try:
                HEALTH[os.path.basename(p) + "n1"] = health(json.loads(run("smartctl", "-H", "-A", "-j", p)))
            except ValueError:
                pass
    return out


HEALTH = {}         # dernière santé lue, gardée quand le disque dort


def health(d):
    """Ce qui annonce une panne : verdict du disque, secteurs remplacés, illisibles ou en attente."""
    a = {x.get("id"): (x.get("raw") or {}).get("value", 0) for x in (d.get("ata_smart_attributes") or {}).get("table", [])}
    n = d.get("nvme_smart_health_information_log") or {}
    return {"ok": (d.get("smart_status") or {}).get("passed"), "realloc": a.get(5), "pending": a.get(197), "bad": a.get(198),
            "hours": (d.get("power_on_time") or {}).get("hours"), "wear": n.get("percentage_used"), "media": n.get("media_errors")}


@cached(60)
def block_devices():
    out = []
    for p in sorted(glob.glob("/sys/block/*")):
        n = os.path.basename(p)
        if re.match(r"(loop|ram|zram|dm-|md|sr|zd|nbd|fd)", n) or re.search(r"boot\d|rpmb", n):
            continue
        size = int(rd(p + "/size") or 0) * 512
        if size > 1e9:
            kind = "eMMC" if n.startswith("mmc") else "NVMe" if n.startswith("nvme") else \
                "HDD" if rd(p + "/queue/rotational") == "1" else "SSD"
            out.append({"dev": n, "model": rd(p + "/device/model") or rd(p + "/device/name") or n, "size": size,
                        "kind": kind, "usb": "/usb" in os.path.realpath(p)})
    return out


def filesystems():
    out, seen = [], set()
    for line in rd("/proc/mounts").splitlines():
        src, mnt, fs = line.split()[:3]
        if fs not in ("ext2", "ext3", "ext4", "btrfs", "xfs", "zfs", "f2fs", "ntfs", "ntfs3", "fuseblk", "exfat", "vfat") or src in seen:
            continue
        seen.add(src)
        mnt = mnt.replace("\\040", " ")
        try:
            s = os.statvfs(mnt)
        except OSError:
            continue
        total = s.f_blocks * s.f_frsize
        if total > 2e9:
            out.append({"mount": mnt, "fs": fs, "total": total, "used": total - s.f_bfree * s.f_frsize})
    return out


def gpu():
    if not shutil.which("nvidia-smi"):
        return []
    return parse_nvidia(run("nvidia-smi", "--query-gpu=name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
                            "--format=csv,noheader,nounits"))


def parse_nvidia(txt):
    out = []
    for line in txt.strip().splitlines():
        f = [x.strip() for x in line.split(",")]
        if len(f) == 6:
            v = [float(x) if re.fullmatch(r"[\d.]+", x) else None for x in f[1:]]
            out.append({"name": f[0], "pct": v[0], "mem_used": (v[1] or 0) * 2**20, "mem_total": (v[2] or 0) * 2**20,
                        "c": v[3], "watts": v[4]})
    return out


@cached(30)
def containers():
    try:
        return [{"name": c["name"], "project": c.get("project", "default"), "status": c["status"], "type": "VM" if c.get("type") == "virtual-machine" else "conteneur",
                 "mem": ((c.get("state") or {}).get("memory") or {}).get("usage", 0)}
                for c in json.loads(run("incus", "list", "--all-projects", "-f", "json"))] if shutil.which("incus") else []
    except (ValueError, KeyError, TypeError):
        return []


def energy():
    v = rd("/sys/class/powercap/intel-rapl:0/energy_uj")
    return int(v) if v.isdigit() else None


class Sampler:
    def __init__(self):
        self.t, self.cpu, self.net, self.e = time.monotonic(), cpu_ticks(), net()[2], energy()

    def sample(self):
        t, cpu, (macs, ip, n), e = time.monotonic(), cpu_ticks(), net(), energy()
        dt = max(t - self.t, 0.1)
        pct = [round(100 * (1 - (b[1] - a[1]) / max(b[0] - a[0], 1)), 1) for a, b in zip(self.cpu, cpu)]
        pct = [min(100, max(0, p)) for p in pct]
        same = n["iface"] == self.net["iface"]
        temps, fans = temps_fans()
        disks = [dict(d) for d in block_devices()]
        have = {x["disk"]: x["c"] for x in reversed(temps) if x["disk"]}
        smart = smart_temps()
        for d in disks:
            c, d["sleep"] = smart.get(d["dev"], (None, False))
            d["c"] = have.get(d["dev"], c)
            d["health"] = HEALTH.get(d["dev"])
            if d["dev"] not in have and c:
                temps.append({"comp": "Disque", "name": d["model"], "c": c, "disk": d["dev"]})
        names = {d["dev"]: d["model"] for d in disks}
        for t in temps:
            if t["name"] == t["disk"] and t["disk"] in names:
                t["name"] = names[t["disk"]]
        g = gpu()
        temps += [{"comp": "Carte graphique", "name": x["name"], "c": x["c"], "disk": ""} for x in g if x["c"]]
        ident = dict(identity())
        model = ident.pop("cpu_model")
        r = {**ident, "agent": "linux", "power": 1, "wol": wol(n["iface"]), "macs": macs, "ip": ip, "uptime": float(rd("/proc/uptime", "0").split()[0]),
             "cpu": {"model": model, "pct": pct[0] if pct else 0, "cores": pct[1:], "load": [float(x) for x in rd("/proc/loadavg").split()[:3]]},
             "mem": memory(), "temps": temps, "fans": fans, "disks": disks, "fs": filesystems(), "gpu": g,
             "watts": round((e - self.e) / 1e6 / dt, 1) if e is not None and self.e is not None and e >= self.e else None,
             "net": {"iface": n["iface"], "mbps": n["mbps"],
                     "rx": max(0, n["rx"] - self.net["rx"]) / dt if same else 0, "tx": max(0, n["tx"] - self.net["tx"]) / dt if same else 0},
             "containers": containers(), "caps": 2, "units": units(), "ssh": ssh_attempts(), "updates": dict(UPDATES),
             "session": True, "done": list(DONE)}
        self.t, self.cpu, self.net, self.e = t, cpu, n, e
        return r


# ------------------------------------------------------------------ services, connexions, mises à jour
# Seuls services que le dashboard a le droit de redémarrer. Ni ssh, ni le réseau : tu pourrais perdre l'accès.
UNITS = re.compile(r"(gitea|beszel-(hub|agent)|cockpit|nginx|apache2|mariadb|mysql|postgresql|redis-server|smbd|nmbd|php[\d.]+-fpm|"
                   r"ia-reveil|docker|jellyfin|pveproxy|devstudio-[\w.-]+|ylab-sauvegarde)\.service")


@cached(20)
def units():
    out = []
    for line in run("systemctl", "list-units", "--type=service", "--all", "--no-legend", "--plain", "--no-pager").splitlines():
        f = line.split(None, 4)
        if len(f) >= 4 and UNITS.fullmatch(f[0]) and f[1] == "loaded":
            out.append({"name": f[0][:-8], "state": f[2], "sub": f[3]})
    return out


@cached(300)
def ssh_attempts():
    """Connexions SSH des dernières 24 h : refusées par adresse, et dernières acceptées."""
    if os.geteuid() or not shutil.which("journalctl"):
        return None
    bad, users, good = {}, {}, []
    for line in run("journalctl", "-u", "ssh", "-u", "sshd", "-S", "-24h", "-o", "short-unix", "--no-pager", "-q", timeout=40).splitlines():
        m = re.search(r"Failed \S+ for (?:invalid user )?(.{0,40}?) from ([0-9a-fA-F.:]+) port", line)
        if m:
            bad[m[2]] = bad.get(m[2], 0) + 1
            users[m[1]] = users.get(m[1], 0) + 1
        elif m := re.match(r"([\d.]+) .*Accepted (\S+) for (\S+) from ([0-9a-fA-F.:]+) port", line):
            good.append({"ts": float(m[1]), "how": m[2], "user": m[3], "ip": m[4]})
    ban = re.search(r"Currently banned:\s*(\d+)", run("fail2ban-client", "status", "sshd")) if shutil.which("fail2ban-client") else None
    top = lambda d: [list(x) for x in sorted(d.items(), key=lambda x: -x[1])[:8]]
    return {"failed": sum(bad.values()), "ips": top(bad), "users": top(users), "ok": good[-5:][::-1], "banned": int(ban[1]) if ban else None}


UPDATES = {}
APT = ["systemd-run", "--quiet", "--collect", "--setenv=DEBIAN_FRONTEND=noninteractive", "--setenv=LC_ALL=C.UTF-8"]


def check_updates(refresh=True):
    """apt écrit sur le système, ce que l'agent n'a pas le droit de faire : systemd-run s'en charge."""
    if os.geteuid() or not shutil.which("apt-get"):
        return
    if refresh:
        run(*APT, "--wait", "apt-get", "update", "-qq", timeout=300)
    l = [x for x in run("env", "LC_ALL=C", "apt", "list", "--upgradable", timeout=60).splitlines() if "upgradable from" in x]
    try:
        kernel = os.path.basename(os.readlink("/vmlinuz")).replace("vmlinuz-", "")
    except OSError:
        kernel = ""
    UPDATES.update(count=len(l), security=sum("-security" in x.split()[0] for x in l), names=[x.split("/")[0] for x in l][:60],
                   ts=time.time(), reboot=os.path.exists("/run/reboot-required") or bool(kernel) and kernel != os.uname().release)


def updates_loop():
    time.sleep(20)
    while True:
        check_updates()
        time.sleep(6 * 3600)


def upgrade():
    """Installe les mises à jour en gardant tes fichiers de configuration, sans jamais retirer un paquet (sauf Proxmox, qui l'exige)."""
    how = ["full-upgrade"] if os.path.isdir("/etc/pve") else ["upgrade", "--with-new-pkgs"]
    UPDATES["running"] = True
    try:
        p = subprocess.run([*APT, "--wait", "--pipe", "apt-get", "-y", "-o", "Dpkg::Options::=--force-confdef", "-o", "Dpkg::Options::=--force-confold",
                            "-o", "DPkg::Lock::Timeout=300", *how], stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=3 * 3600)
        if p.returncode:
            raise ValueError("apt a échoué : " + " ".join(p.stdout.split("\n")[-6:]).strip()[-300:])
    finally:
        UPDATES["running"] = False
        check_updates(False)
    return "Mises à jour installées" + (", redémarrage conseillé" if UPDATES.get("reboot") else "")


# ------------------------------------------------------------------ sauvegarde vers le DAS
XDG = {"documents": "DOCUMENTS", "desktop": "DESKTOP", "pictures": "PICTURES", "videos": "VIDEOS", "downloads": "DOWNLOAD"}


def homes():
    out = []
    for line in rd("/etc/passwd").splitlines():
        f = line.split(":")
        if len(f) > 6 and 1000 <= int(f[2]) < 60000 and os.path.isdir(f[5]) and "nologin" not in f[6]:
            out.append((f[0], f[5]))
    return out


def sources(folders):
    """[(dossier réel, nom dans la sauvegarde)]"""
    out, people = [], homes()
    for f in folders:
        if f.get("path"):
            if f["path"].startswith("/"):
                out.append((os.path.normpath(f["path"]), f["as"]))
            continue
        for user, home in people:
            m = re.search(rf'^XDG_{XDG.get(f.get("key"), "-")}_DIR="([^"]+)"', rd(home + "/.config/user-dirs.dirs"), re.M)
            d = m[1].replace("$HOME", home).rstrip("/") if m else ""
            if d and d != home:
                out.append((d, f["as"] if len(people) == 1 else f"{user}/{f['as']}"))
    return out


def backup(t, server):
    base, sid = f"{urlsplit(server).hostname}:{int(t['port'])}", re.sub(r"[^0-9a-f]", "", t["session"])
    files, lines, warn = [], [], []
    src = sources(t["folders"])
    for d, name in src:
        if not os.path.isdir(d):
            warn.append(f"dossier absent : {d}")
        for top, dirs, names in os.walk(d, onerror=lambda e: warn.append(f"illisible : {e.filename}")):
            dirs[:] = [x for x in dirs if not os.path.islink(os.path.join(top, x))]
            for n in names:
                p = os.path.join(top, n)
                try:
                    st = os.lstat(p)
                except OSError:
                    continue
                rel = name + "/" + os.path.relpath(p, d)
                if stat.S_ISREG(st.st_mode) and not re.search(r"[\n\t\0]", rel):
                    files.append(p)
                    lines.append(f"{st.st_size}\t{int(st.st_mtime)}\t{rel}")
    c = http.client.HTTPConnection(base, timeout=600)

    def post(what, body, size=None):
        c.request("POST", f"/s/{sid}/{what}", body, {} if size is None else {"Content-Length": str(size)})
        r = c.getresponse()
        raw = r.read()
        if r.status != 200:
            try:
                raise ValueError(json.loads(raw)["error"])
            except (KeyError, TypeError):
                raise ValueError(f"erreur {r.status}") from None
        return raw
    need = post("liste", "\n".join(lines).encode("utf-8", "replace")).split()
    for i in need:
        for attempt in range(4):
            try:
                f = open(files[int(i)], "rb")
            except OSError:
                break                       # illisible : le serveur note ce qui n'est pas arrivé
            with f:
                n = os.fstat(f.fileno()).st_size
                try:
                    post(f"f/{int(i)}", Exactly(f, n), n)
                    break
                except (OSError, http.client.HTTPException):
                    c.close()
                    if attempt == 3:
                        raise
                    time.sleep(5 * (attempt + 1))
    post("fin", json.dumps({"warn": warn}).encode())
    return f"{len(files)} fichiers vus, {len(need)} envoyés"


class Exactly:
    """Lit exactement n octets, même si le fichier change pendant la copie."""
    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, k=-1):
        k = min(self.n, k if k and k > 0 else 1 << 20)
        b = self.f.read(k) or b"\0" * k
        self.n -= len(b)
        return b


# ------------------------------------------------------------------ ordres du dashboard
DONE = []               # résultats à rapporter à la prochaine mesure


def task(t, server):
    """Exécute un ordre. Tout ce qui n'est pas dans cette liste est refusé."""
    ok, msg = False, ""
    try:
        do = t.get("do")
        if do == "restart":
            u = str(t["unit"]) + ".service"
            if not UNITS.fullmatch(u) or u[:-8] not in [x["name"] for x in units()]:
                raise ValueError("service non autorisé")
            p = subprocess.run(["systemctl", "restart", u], capture_output=True, text=True, timeout=120)
            if p.returncode:
                raise ValueError(p.stderr.strip()[-250:])
            msg = f"{u[:-8]} redémarré"
        elif do == "incus":
            c = next((c for c in containers() if c["name"] == t["name"] and c["project"] == t.get("project", "default")), None)
            if not c or t["act"] not in ("start", "stop", "restart"):
                raise ValueError("conteneur ou action inconnus")
            p = subprocess.run(["incus", t["act"], c["name"], "--project", c["project"]] + ([] if t["act"] == "start" else ["--timeout", "90"]),
                               capture_output=True, text=True, timeout=180)
            if p.returncode:
                raise ValueError(p.stderr.strip()[-250:])
            msg = c["name"] + {"start": " démarré", "stop": " arrêté", "restart": " redémarré"}[t["act"]]
        elif do == "apt-check":
            check_updates()
            msg = f"{UPDATES.get('count', 0)} mise(s) à jour en attente"
        elif do == "upgrade":
            if UPDATES.get("running"):
                raise ValueError("déjà en cours")
            msg = upgrade()
        elif do == "backup":
            msg = backup(t, server)
        else:
            raise ValueError("ordre inconnu")
        ok = True
    except subprocess.TimeoutExpired:
        msg = "trop long, abandonné"
    except Exception as e:
        msg = str(e) or type(e).__name__
    units.box["t"] = containers.box["t"] = -1e9            # relit l'état tout de suite
    print(f"ordre {t.get('do')} : {msg}", flush=True)
    DONE.append({"id": t.get("id"), "ok": ok, "msg": msg[:400]})


def obey(order):
    """Ordre donné depuis le dashboard. Rien d'autre que ces deux mots n'est accepté."""
    if order in ("off", "reboot"):
        print("ordre du dashboard : " + ("extinction" if order == "off" else "redémarrage"), flush=True)
        run("systemctl", "--no-block", "poweroff" if order == "off" else "reboot")


def main():
    s = Sampler()
    if sys.argv[1:] == ["--print"]:
        time.sleep(1)
        return print(json.dumps(s.sample(), indent=1, ensure_ascii=False))
    url = (sys.argv[1] if len(sys.argv) > 1 else os.environ["YLAB_SERVER"]).rstrip("/") + "/api/push"
    token = sys.argv[2] if len(sys.argv) > 2 else os.environ["YLAB_TOKEN"]
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    wait, failed = 2, False
    threading.Thread(target=updates_loop, daemon=True).start()
    while True:
        time.sleep(wait)
        try:
            m = s.sample()
            req = urllib.request.Request(url, json.dumps(m).encode(),
                                         {"Content-Type": "application/json", "X-Token": token})
            with opener.open(req, timeout=10) as r:
                d = json.load(r)
            wait = min(max(d.get("interval", 15), 2), 60)
            del DONE[:len(m["done"])]              # résultats bien reçus
            obey(d.get("command"))
            for t in d.get("tasks") or []:
                threading.Thread(target=task, args=(t, url), daemon=True).start()
                wait = 2
            if failed:
                print("dashboard de nouveau joignable", flush=True)
            failed = False
        except (OSError, ValueError) as e:
            if not failed:
                print(f"envoi impossible : {e}", flush=True)
            wait, failed = 15, True


if __name__ == "__main__":
    main()
