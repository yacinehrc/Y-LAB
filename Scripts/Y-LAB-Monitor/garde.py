#!/usr/bin/env python3
"""Lancé toutes les 2 minutes sur le HP : prévient sur Discord si la machine du dashboard ne répond plus."""
import json, os, sys, urllib.error, urllib.request

CONF, STATE = "/etc/ylab-garde.json", os.path.join(os.environ.get("STATE_DIRECTORY", "/tmp"), "etat.json")
c = json.load(open(os.environ.get("CONF", CONF)))
try:
    s = json.load(open(STATE))
except (OSError, ValueError):
    s = {"vu": False, "rates": 0, "prevenu": False}
net = urllib.request.build_opener(urllib.request.ProxyHandler({}))
try:
    ok = net.open(c["url"], timeout=10).status < 500
except urllib.error.HTTPError as e:
    ok = e.code < 500
except OSError:
    ok = False


def tell(text):
    req = urllib.request.Request(c.get("discord", "https://discord.com") + "/api/webhooks/" + c["hook"], json.dumps({"content": text, "allowed_mentions": {"parse": []}}).encode(),
                                 {"Content-Type": "application/json", "User-Agent": "DiscordBot (ylab-garde, 1.0)"})
    try:
        urllib.request.urlopen(req, timeout=15).read()
        return True
    except OSError as e:
        print(f"message non envoyé : {type(e).__name__}", file=sys.stderr)
        return False


s["rates"] = 0 if ok else s["rates"] + 1
s["vu"] = s["vu"] or ok
if s["vu"] and s["rates"] >= 3 and not s["prevenu"]:
    s["prevenu"] = tell("🔴 Le dashboard ne répond plus depuis environ 5 minutes. Vérifie que le Dell est allumé et branché.")
elif ok and s["prevenu"]:
    s["prevenu"] = not tell("🟢 Le dashboard répond de nouveau.")
with open(STATE, "w") as f:
    json.dump(s, f)
