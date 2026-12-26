"""Qualité d'Internet : une mesure par minute, les coupures, et un test de débit."""
import socket, threading, time, urllib.request

TARGETS = [("1.1.1.1", 443), ("8.8.8.8", 443), ("9.9.9.9", 443)]
DOWN, UP = "https://speed.cloudflare.com/__down?bytes={}", "https://speed.cloudflare.com/__up"
EVERY, KEEP = 60, 31 * 86400
CAP_DOWN, CAP_UP, SECONDS = 250_000_000, 100_000_000, 8


def latency(targets=None):
    """Temps de connexion en ms vers le premier service qui répond, ou None. Trois adresses : une seule en panne ne compte pas."""
    for t in targets or TARGETS:
        t0 = time.monotonic()
        try:
            socket.create_connection(t, timeout=3).close()
            return round((time.monotonic() - t0) * 1000, 1)
        except OSError:
            pass
    return None


def speed(up=False):
    """Mbit/s, avec 4 connexions pendant quelques secondes au plus."""
    done, lock, stop = [0], threading.Lock(), time.monotonic() + SECONDS
    cap, errs = CAP_UP if up else CAP_DOWN, []
    t0 = time.monotonic()

    def count(n):
        with lock:
            done[0] += n
            return done[0] < cap and time.monotonic() < stop

    def work():
        try:
            while count(0):
                h = {"User-Agent": "Mozilla/5.0 Y-LAB-Monitor"}
                if up:
                    n = 5_000_000
                    body = b"0" * n
                    urllib.request.urlopen(urllib.request.Request(UP, body, {**h, "Content-Type": "application/octet-stream"}), timeout=15).read()
                    count(n)
                else:
                    with urllib.request.urlopen(urllib.request.Request(DOWN.format(25_000_000), headers=h), timeout=15) as r:
                        while (b := r.read(1 << 17)) and count(len(b)):
                            pass
        except OSError as e:
            errs.append(e)
    ths = [threading.Thread(target=work, daemon=True) for _ in range(4)]
    [t.start() for t in ths]
    [t.join(SECONDS + 20) for t in ths]
    if done[0] < 1_000_000:
        raise OSError(errs[0] if errs else "aucune donnée")
    return round(done[0] * 8 / 1e6 / (time.monotonic() - t0), 1)


class Internet:
    def __init__(self, mon):
        self.mon, self.now, self.down, self.testing, self.error = mon, None, None, False, ""
        self.fails, self.cut = 0, 0              # cut : début de la coupure en cours
        mon.db.executescript("""CREATE TABLE IF NOT EXISTS net(ts REAL PRIMARY KEY, ms REAL);
            CREATE TABLE IF NOT EXISTS cuts(start REAL PRIMARY KEY, end REAL);
            CREATE TABLE IF NOT EXISTS speeds(ts REAL PRIMARY KEY, down REAL, up REAL);""")

    def loop(self):
        while True:
            t0 = time.time()
            ms = latency()
            if ms is None and not self.fails:
                time.sleep(5)                    # un paquet perdu n'est pas une coupure
                ms = latency()
            self.record(t0, ms)
            time.sleep(max(1, (10 if self.fails else EVERY) - (time.time() - t0)))

    def record(self, t, ms):
        mon = self.mon
        with mon.lock:
            self.now = ms
            mon.db.execute("REPLACE INTO net VALUES(?,?)", (t, ms))
            if ms is None:
                if not self.fails:
                    self.cut = t
                    mon.event("net", "Internet ne répond plus")
                self.fails += 1
            elif self.fails:
                mon.db.execute("REPLACE INTO cuts VALUES(?,?)", (self.cut, t))
                mon.event("net", f"Internet est revenu après {round(t - self.cut)} s de coupure")
                if t - self.cut >= 60:
                    mon.alerts.note("internet", "Internet était coupé", f"La connexion est revenue après {mon.alerts.dur(t - self.cut)} de coupure.")
                self.fails, self.cut = 0, 0
            mon.db.execute("DELETE FROM net WHERE ts<?", (t - KEEP,))
            mon.db.execute("DELETE FROM cuts WHERE start<?", (t - 366 * 86400,))
            mon.db.commit()
        mon.dirty.set()

    def test(self):
        """Lance le test de débit en arrière-plan."""
        if self.testing:
            raise ValueError("un test est déjà en cours")
        self.testing, self.error = True, ""
        threading.Thread(target=self._test, daemon=True).start()

    def _test(self):
        try:
            down, up = speed(), None
            try:
                up = speed(True)
            except OSError:
                pass
            with self.mon.lock:
                self.mon.db.execute("REPLACE INTO speeds VALUES(?,?,?)", (time.time(), down, up))
                self.mon.db.commit()
        except OSError as e:
            self.error = f"Test impossible : {getattr(e, 'reason', e)}"
        finally:
            self.testing = False
            self.mon.dirty.set()

    def summary(self, since):
        """Sous mon.lock."""
        q = lambda s, *a: self.mon.db.execute(s, a).fetchone()
        r = q("SELECT COUNT(*) n, COUNT(ms) ok, AVG(ms) ms FROM net WHERE ts>?", since)
        cuts = [dict(x) for x in self.mon.db.execute("SELECT start, end FROM cuts WHERE end>? ORDER BY start DESC LIMIT 30", (since,))]
        lost = sum(c["end"] - max(c["start"], since) for c in cuts) + (time.time() - self.cut if self.cut else 0)
        first = q("SELECT MIN(ts) t FROM net WHERE ts>?", since)["t"] or time.time()
        span = max(time.time() - first, 1)
        return {"ms": r["ms"], "cuts": cuts, "lost": lost, "up": max(0, 100 * (1 - lost / span)) if r["n"] else None}

    def public(self):
        sp = [dict(x) for x in self.mon.db.execute("SELECT * FROM speeds ORDER BY ts DESC LIMIT 30")]
        return {"ms": self.now, "cut": self.cut, "testing": self.testing, "error": self.error, "speeds": sp,
                "day": self.summary(time.time() - 86400), "month": self.summary(time.time() - 30 * 86400)}

    def history(self, seconds):
        step = max(60, seconds / 240)
        rows = self.mon.db.execute("SELECT CAST(ts/? AS INT)*? t, AVG(ms) ms FROM net WHERE ts>? GROUP BY 1 ORDER BY 1", (step, step, time.time() - seconds)).fetchall()
        return {"step": step, "now": time.time(), "rows": [[round(r["t"]), None if r["ms"] is None else round(r["ms"], 1)] for r in rows]}
