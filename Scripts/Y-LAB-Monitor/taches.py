"""Ordres donnés aux agents : redémarrer un service, gérer un conteneur, installer les mises à jour, sauvegarder.
Chaque agent vérifie lui-même qu'un ordre fait partie de ceux qu'il accepte."""
import secrets, time

LABEL = {"restart": "Redémarrage de {unit}", "incus": "{verb} de {name}", "apt-check": "Recherche de mises à jour", "upgrade": "Installation des mises à jour",
         "backup": "Sauvegarde"}
VERB = {"start": "Démarrage", "stop": "Arrêt", "restart": "Redémarrage"}
LIMIT = {"upgrade": 3 * 3600 + 600, "backup": 12 * 3600, "apt-check": 400}


class Tasks:
    def __init__(self, mon):
        self.mon, self.queue, self.items = mon, {}, {}       # {machine: [ordres à remettre]}, {id: suivi}

    def add(self, mid, t, quiet=False):
        """Appelée sous mon.lock."""
        m = self.mon.machines.get(mid)
        if not m or not m["online"]:
            raise ValueError("cette machine ne répond pas")
        if (m["report"].get("caps") or 0) < 2:
            raise ValueError("l'agent de cette machine est trop ancien : relance sa commande d'installation")
        i = secrets.token_hex(8)
        what = LABEL[t["do"]].format(**{"unit": "", "name": "", **t}, verb=VERB.get(t.get("act"), ""))
        self.items[i] = {"id": i, "machine": mid, "do": t["do"], "what": what, "key": t.get("unit") or t.get("name") or t["do"], "at": time.time(), "state": "encours", "msg": "", "quiet": quiet}
        self.queue.setdefault(mid, []).append({**t, "id": i})
        if not quiet:
            self.mon.event("task", f"{what} demandé sur {self.mon.label(mid)}", mid)
        self.mon.wake.set()
        return i

    def ask(self, mid, d):
        """Demande venue de la page. La sauvegarde passe par nuit.py."""
        do = d.get("do")
        if do == "restart":
            t = {"do": do, "unit": str(d.get("unit") or "")[:80]}
        elif do == "incus" and d.get("act") in VERB:
            t = {"do": do, "name": str(d.get("name") or "")[:80], "project": str(d.get("project") or "default")[:80], "act": d["act"]}
        elif do in ("apt-check", "upgrade"):
            t = {"do": do}
        else:
            raise ValueError("action inconnue")
        if any(x["machine"] == mid and x["state"] == "encours" and x["do"] == do and x["key"] == (t.get("unit") or t.get("name") or do) for x in self.items.values()):
            raise ValueError("déjà en cours")
        return self.add(mid, t)

    def seen(self, mid, r):
        """Mesure reçue : range les résultats, rend les ordres en attente."""
        for d in r.pop("done", None) or []:
            t = self.items.get(d.get("id"))
            if t and t["machine"] == mid and t["state"] == "encours":
                t.update(state="ok" if d.get("ok") else "echec", msg=str(d.get("msg") or "")[:400], end=time.time())
                if not t["quiet"]:
                    self.mon.event("task", f"{self.mon.label(mid)} : " + (t["msg"] if d.get("ok") else f"{t['what']} a échoué. {t['msg']}"), mid)
        out = self.queue.pop(mid, [])
        return [t for t in out if time.time() - self.items[t["id"]]["at"] < 90]

    def tick(self):
        now = time.time()
        for i, t in list(self.items.items()):
            if t["state"] == "encours" and now - t["at"] > LIMIT.get(t["do"], 240):
                t.update(state="echec", msg="pas de réponse de la machine", end=now)
            if t["state"] != "encours" and now - t["end"] > (3600 if t["do"] == "backup" else 45):
                del self.items[i]

    def public(self):
        self.tick()
        return [{k: t[k] for k in ("machine", "do", "what", "key", "state", "msg", "at")} for t in self.items.values() if t["do"] != "backup"]
