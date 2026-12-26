"""Allumer (Wake-on-LAN), éteindre et redémarrer les machines.

Allumer : ce serveur envoie le signal sur le réseau local.
Éteindre ou redémarrer : l'agent de la machine reçoit l'ordre en réponse à sa mesure suivante.
Aucun port n'est ouvert sur les machines, et l'agent ne connaît que ces deux ordres."""
import ipaddress, json, socket, threading, time

ORDERS = {"off": "Extinction", "reboot": "Redémarrage"}
ORDER_TTL, WAKE_TIME, OFF_TIME, REBOOT_TIME = 45, 180, 180, 420


class Power:
    def __init__(self, mon):
        self.mon = mon
        # Extinctions voulues, gardées en base : elles ne doivent pas déclencher d'alerte.
        self.off = json.loads(mon.kv("off") or "{}")          # {machine: {at, action}}
        self.orders, self.pending = {}, {}                     # ordre à remettre ; action affichée en cours

    def save(self):
        self.mon.kv("off", json.dumps(self.off))

    def is_self(self, mid):
        """Cette machine est-elle celle qui fait tourner le dashboard ?"""
        return self.mon.machines[mid]["report"].get("ip") in self.mon.services.own

    def wanted(self, mid):
        """Extinction demandée ici : pas une panne. Un redémarrage qui ne revient pas en est une."""
        o = self.off.get(mid)
        return bool(o) and (o["action"] == "off" or time.time() - o["at"] < REBOOT_TIME)

    def public(self):
        now, out = time.time(), {}
        for mid, m in self.mon.machines.items():
            r = m["report"]
            out[mid] = {"can": bool(r.get("power")), "self": self.is_self(mid), "wol": r.get("wol")}
        for i, p in list(self.pending.items()):
            if now - p["at"] > p["for"] + 60:
                del self.pending[i]
            else:
                out.setdefault(i, {}).update(action=p["action"], failed=p.get("failed") or now - p["at"] > p["for"])
        return out

    # -- demandes de la page, sous mon.lock
    def ask(self, i, action):
        mon, m = self.mon, self.mon.machines.get(i)
        if action == "on":
            d = mon.devices.get(i)
            if not m and not (d and d["wired"]):
                raise ValueError("seule une machine reliée par câble peut être allumée à distance")
            if m and m["online"] or not m and i in mon.present:
                raise ValueError("cette machine est déjà allumée")
            macs = list(m["report"].get("macs") or []) if m else [i]
            self.orders.pop(i, None)
            self.pending[i] = p = {"action": "on", "at": time.time(), "for": WAKE_TIME}
            mon.event("power", f"{mon.label(i)} : allumage depuis le dashboard", i)
            threading.Thread(target=self.wake, args=(i, macs, p), daemon=True).start()
        elif action in ORDERS:
            if not m or not m["online"]:
                raise ValueError("cette machine ne répond pas, impossible de lui envoyer l'ordre")
            if not m["report"].get("power"):
                raise ValueError("l'agent de cette machine est trop ancien : relance sa commande d'installation")
            now = time.time()
            self.orders[i] = {"action": action, "at": now}
            self.pending[i] = {"action": action, "at": now, "for": OFF_TIME if action == "off" else REBOOT_TIME}
            mon.event("power", f"{mon.label(i)} : {ORDERS[action].lower()} depuis le dashboard", i)
        else:
            raise ValueError("action inconnue")
        mon.db.commit()

    def wake(self, i, macs, p):
        """Répète le signal jusqu'à ce que la machine réponde."""
        while time.time() - p["at"] < WAKE_TIME and self.pending.get(i) is p:
            try:
                self.send(macs)
            except OSError as e:
                print(f"signal d'allumage non envoyé : {e}", flush=True)
            time.sleep(4)
            with self.mon.lock:
                m = self.mon.machines.get(i)
                if not m and i in self.mon.present:       # sans agent : le switch la voit de nouveau
                    self.pending.pop(i, None)
        self.mon.dirty.set()

    def send(self, macs):
        targets = {"255.255.255.255"}
        try:
            targets.add(str(ipaddress.ip_network(self.mon.my_ip + "/24", strict=False).broadcast_address))
        except ValueError:
            pass
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
            sent, err = 0, None
            for mac in macs[:8]:
                raw = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
                for t in targets:
                    try:
                        s.sendto(raw, (t, 9))
                        sent += 1
                    except OSError as e:
                        err = e
            if not sent and err:
                raise err

    # -- mesure reçue d'un agent, sous mon.lock
    def seen(self, mid, r):
        """Rend l'ordre à remettre à cette machine, une seule fois."""
        now, up = time.time(), float(r.get("uptime") or 0)
        o, p = self.off.get(mid), self.pending.get(mid)
        if o and (up < now - o["at"] or now - o["at"] > OFF_TIME):      # redémarrée depuis, ou jamais éteinte
            del self.off[mid]
            self.save()
        if p and (p["action"] == "on" or p.get("sent") and up < now - p["sent"]):
            del self.pending[mid]
        order = self.orders.pop(mid, None)
        if not order:
            return None
        if now - order["at"] > ORDER_TTL or not r.get("power"):
            if p:
                p["failed"] = True
            return None
        if p:
            p["sent"] = now
        self.off[mid] = {"at": now, "action": order["action"]}
        self.save()                  # écrit avant de répondre : cette machine peut être le serveur lui-même
        return order["action"]

    def gone(self, mid):
        """La machine ne répond plus."""
        p = self.pending.get(mid)
        if p and p["action"] == "off":
            del self.pending[mid]
        self.orders.pop(mid, None)

    def forget(self, mid):
        self.orders.pop(mid, None), self.pending.pop(mid, None)
        if self.off.pop(mid, None):
            self.save()
