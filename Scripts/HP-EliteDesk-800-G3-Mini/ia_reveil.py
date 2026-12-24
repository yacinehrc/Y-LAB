#!/usr/bin/env python3
import http.client, ipaddress, json, os, socket, sys, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlsplit

PC_IP = os.environ["PC_IP"]
PC_PORT = int(os.environ.get("PC_PORT", "11434"))
PC_MAC = bytes.fromhex(os.environ["PC_MAC"].replace(":", "").replace("-", ""))
BROADCAST = os.environ.get("BROADCAST", "255.255.255.255")
PORT = int(os.environ.get("PORT", "11435"))
WAIT = int(os.environ.get("WAIT", "120"))
CACHE = os.path.join(os.environ.get("STATE_DIRECTORY", "/tmp"), "cache.json")
ALLOW = [ipaddress.ip_network(n.strip()) for n in
         os.environ.get("ALLOW", "127.0.0.0/8,10.0.0.0/8,172.16.0.0/12").split(",")]

WAKE = {"/api/chat", "/api/generate", "/api/embed", "/api/embeddings",
        "/v1/chat/completions", "/v1/completions", "/v1/embeddings"}
INFO = {"/": "Ollama is running", "/api/version": {"version": "0.0.0"}, "/api/tags": {"models": []},
        "/api/ps": {"models": []}, "/v1/models": {"object": "list", "data": []}}
HOP = {"connection", "keep-alive", "transfer-encoding", "content-length", "host", "upgrade", "te", "trailer"}

wake_lock, cache_lock = threading.Lock(), threading.Lock()
last_wake = None


def log(msg):
    print(msg, flush=True)


def is_up(timeout=2):
    try:
        c = http.client.HTTPConnection(PC_IP, PC_PORT, timeout=timeout)
        c.request("GET", "/api/version")
        ok = c.getresponse().status == 200
        c.close()
        return ok
    except OSError:
        return False


def send_wol():
    packet = b"\xff" * 6 + PC_MAC * 16
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        s.sendto(packet, (BROADCAST, 9))


def ensure_awake():
    global last_wake
    if is_up():
        return True
    with wake_lock:
        if is_up():
            return True
        start = last_wake = time.time()
        log("PC eteint : envoi du signal de reveil")
        while time.time() - start < WAIT:
            if is_up():
                log(f"PC pret en {time.time() - start:.0f} s")
                return True
            try:
                send_wol()
            except OSError as e:
                log(f"Signal non envoye : {e}")
            time.sleep(2)
        log("Le PC n'a pas repondu")
        return False


def load_cache():
    try:
        with open(CACHE) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_cache(path, text):
    with cache_lock:
        data = load_cache()
        if data.get(path) != text:
            data[path] = text
            with open(CACHE + ".tmp", "w") as f:
                json.dump(data, f)
            os.replace(CACHE + ".tmp", CACHE)


class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def log_message(self, *a):
        pass

    def reply(self, code, body, ctype="application/json"):
        if not isinstance(body, (str, bytes)):
            body = json.dumps(body)
        raw = body.encode() if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(raw)

    def handle_any(self):
        if self.headers.get("Transfer-Encoding"):
            self.close_connection = True
            return self.reply(411, {"error": "Content-Length obligatoire"})
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        client = ipaddress.ip_address(self.client_address[0])
        path = urlsplit(self.path).path
        if path == "/reveil" and self.command == "GET" and str(client) == PC_IP:
            return self.reply(200, {"age": None if last_wake is None else round(time.time() - last_wake)})
        if not any(client in n for n in ALLOW):
            return self.reply(403, {"error": "client non autorise"})
        if path == "/api/show" and self.command == "POST":
            if not is_up():
                return self.reply(503, {"error": "PC eteint"})
        elif path in INFO and self.command in ("GET", "HEAD"):
            return self.info(path)
        elif path in WAKE and self.command == "POST":
            if not ensure_awake():
                return self.reply(503, {"error": "Le PC ne s'est pas reveille"})
        else:
            return self.reply(403, {"error": "action bloquee par le relais"})
        self.forward(body)

    def info(self, path):
        if is_up(1):
            try:
                c = http.client.HTTPConnection(PC_IP, PC_PORT, timeout=10)
                c.request("GET", path)
                r = c.getresponse()
                text = r.read().decode()
                if r.status == 200:
                    if path != "/api/ps":
                        save_cache(path, text)
                    return self.reply(200, text, r.getheader("Content-Type", "application/json"))
            except OSError:
                pass
        ctype = "text/plain" if path == "/" else "application/json"
        self.reply(200, load_cache().get(path, INFO[path]) if path != "/api/ps" else INFO[path], ctype)

    def forward(self, body):
        headers = {k: v for k, v in self.headers.items() if k.lower() not in HOP}
        c = http.client.HTTPConnection(PC_IP, PC_PORT, timeout=600)
        started = False
        try:
            c.request(self.command, self.path, body, headers)
            r = c.getresponse()
            self.send_response(r.status)
            for k, v in r.getheaders():
                if k.lower() not in HOP | {"date", "server"}:
                    self.send_header(k, v)
            self.send_header("Transfer-Encoding", "chunked")
            self.end_headers()
            started = True
            while True:
                data = r.read1(65536)
                if not data:
                    break
                self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
                self.wfile.flush()
            self.wfile.write(b"0\r\n\r\n")
        except (OSError, http.client.HTTPException) as e:
            log(f"Echange interrompu : {e!r}")
            self.close_connection = True
            if not started:
                self.reply(502, {"error": "connexion au PC perdue"})
        finally:
            c.close()

    do_GET = do_POST = do_HEAD = do_DELETE = do_PUT = handle_any


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "test":
        sys.exit(0 if ensure_awake() else 1)
    log(f"Relais pret sur le port {PORT}, PC {PC_IP}:{PC_PORT}")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
