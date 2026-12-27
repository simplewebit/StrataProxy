#!/usr/bin/env python3
# Proxy tra Unsloth Studio e Strata host.
# Studio base_url deve essere http://127.0.0.1:47832/v1 (non più 47831).
# - GET /v1/models: restituisce TUTTI i modelli installati ready (da /api/native),
#   così il refresh del provider li salva nella tendina.
# - POST /v1/chat/completions, /v1/messages, /v1/responses: se il model chiesto
#   è installato ma non caricato, fa il load (POST /api/native/operations) e aspetta
#   ready, poi inoltra la richiesta a Strata. Streaming preservato.
# Log: proxy.log nella stessa cartella.
import json, os, sys, threading, time, urllib.request, urllib.error, http.client
from datetime import datetime, timezone, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

# Porta upstream/proxy automatiche: l'app le imposta via env
# (porta Strata attuale +1 per il proxy). Default 47831 -> 47832.
UPSTREAM = os.environ.get("STRATAPROXY_UPSTREAM", "http://127.0.0.1:47831")
PORT = int(os.environ.get("STRATAPROXY_PORT", "47832"))
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(sys.argv[0])), "proxy.log")
LOAD_LOCK = threading.Lock()

def stamp():
    return (datetime.now(timezone.utc) + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")

def log(msg):
    line = f"{stamp()}  {msg}"
    print(line, flush=True)
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def get_json(path):
    with urllib.request.urlopen(UPSTREAM + path, timeout=10) as r:
        return json.load(r)

def post_json(path, body):
    req = urllib.request.Request(UPSTREAM + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            return r.status, json.load(r)
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.load(e)
        except Exception:
            return e.code, {"raw": e.read().decode()[:300]}

def installed_ready():
    d = get_json("/api/native")
    ready = {m["model"] for m in d["installed"]["models"] if m.get("ready")}
    loaded = {i["model"] for i in d["instances"] if i["status"] == "ready"}
    return d, ready, loaded

def models_payload():
    d, ready, loaded = installed_ready()
    entries = []
    for m in d["installed"]["models"]:
        if not m.get("ready"):
            continue
        entries.append({
            "id": m["model"], "object": "model", "owned_by": "strata",
            "status": {"value": "loaded" if m["model"] in loaded else "available"},
            "architecture": {
                "input_modalities": ["text", "image"] if m.get("images") == "yes" else ["text"],
                "output_modalities": ["text"],
            },
            "context_length": m.get("context") or 262144,
            "meta": {"label": m["model"], "aliases": [m["model"]]},
        })
    return {"object": "list", "data": entries}

def ensure_loaded(model):
    """True se il modello è pronto (o già caricato). False se non caricabile/fallito."""
    if model not in installed_ready()[1]:
        log(f"ensure_loaded: {model} non installato ready, inoltro così")
        return True
    _, _, loaded = installed_ready()
    if model in loaded:
        log(f"ensure_loaded: {model} già caricato")
        return True
    with LOAD_LOCK:
        _, _, loaded = installed_ready()
        if model in loaded:
            log(f"ensure_loaded: {model} caricato durante la attesa")
            return True
        log(f"ensure_loaded: load di {model} avviato")
        status, resp = post_json("/api/native/operations", {"kind": "load", "args": {"model": model}})
        log(f"POST operations -> {status} {json.dumps(resp)[:300]}")
        if status != 202:
            log(f"ensure_loaded: operazione rifiutata per {model}")
            return False
        t0 = time.time()
        while time.time() - t0 < 600:
            _, _, loaded = installed_ready()
            if model in loaded:
                log(f"ensure_loaded: {model} READY")
                return True
            time.sleep(5)
        log(f"ensure_loaded: timeout 600 s per {model}")
        return False

class Handler(BaseHTTPRequestHandler):
    def _forward(self, body_bytes):
        path = self.path
        log(f"{self.command} {path} -> upstream")
        conn = http.client.HTTPConnection("127.0.0.1", int(UPSTREAM.rsplit(":", 1)[1]), timeout=3600)
        headers = {k: v for k, v in self.headers.items()
                   if k.lower() not in ("host", "content-length")}
        if body_bytes is not None:
            headers["Content-Length"] = str(len(body_bytes))
        conn.request(self.command, path, body=body_bytes, headers=headers)
        resp = conn.getresponse()
        log(f"upstream {self.command} {path} -> {resp.status}")
        self.send_response(resp.status)
        for k, v in resp.getheaders():
            if k.lower() in ("transfer-encoding", "connection"):
                continue
            self.send_header(k, v)
        self.end_headers()
        while True:
            chunk = resp.read(65536)
            if not chunk:
                break
            self.wfile.write(chunk)
            self.wfile.flush()
        conn.close()

    def _body(self):
        n = int(self.headers.get("Content-Length") or 0)
        return self.rfile.read(n) if n else None

    def do_GET(self):
        if self.path.split("?", 1)[0] == "/v1/models":
            try:
                payload = models_payload()
                log(f"GET /v1/models -> {len(payload['data'])} modelli caricabili")
                data = json.dumps(payload).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)
            except Exception as e:
                log(f"GET /v1/models ERRORE {e!r}")
                self.send_response(502)
                self.end_headers()
                self.wfile.write(json.dumps({"error": str(e)}).encode())
            return
        self._forward(None)

    def do_POST(self):
        body = self._body()
        if self.path.split("?", 1)[0] in ("/v1/chat/completions", "/v1/messages", "/v1/responses"):
            try:
                model = (json.loads(body or b"{}") or {}).get("model")
            except Exception:
                model = None
            if model and not ensure_loaded(model):
                self.send_response(409)
                self.send_header("Content-Type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(
                    {"error": {"message": f"Load di {model} fallito o rifiutato."}}).encode())
                return
        self._forward(body)

    def do_PUT(self):
        self._forward(self._body())

    def do_DELETE(self):
        self._forward(None)

    def log_message(self, *args):
        pass

def make_server():
    return ThreadingHTTPServer(("127.0.0.1", PORT), Handler)

if __name__ == "__main__":
    log(f"=== Proxy Strata avviato su 127.0.0.1:{PORT} -> {UPSTREAM} ===")
    make_server().serve_forever()
