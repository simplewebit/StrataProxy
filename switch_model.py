#!/usr/bin/env python3
# Switch modello Strata (host Node, porta 47831) + verifica /v1/models.
# Uso (PowerShell):
#   C:\Users\Mattia\AppData\Local\Python\pythoncore-3.14-64\python.exe "E:\Materiale lavoro\AI\Qwen\Generale\lavoro\2026-12-26-nuove-funzionalita-app-unsloth\switch_model.py"
#   C:\Users\Mattia\AppData\Local\Python\pythoncore-3.14-64\python.exe "E:\Materiale lavoro\AI\Qwen\Generale\lavoro\2026-12-26-nuove-funzionalita-app-unsloth\switch_model.py" <modello>
# Log: switch_model.log nella stessa cartella (append, timestamp UTC+1, risultati rilevanti).
# Il load scarica il modello attuale: eseguirlo fa terminare una generazione in corso.
import json, os, sys, time, urllib.request, urllib.error
from datetime import datetime, timezone, timedelta

HOST = "http://127.0.0.1:47831"
LOG_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "switch_model.log")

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

def get(path):
    log(f"GET {path}")
    try:
        with urllib.request.urlopen(HOST + path, timeout=10) as r:
            data = json.load(r)
        log(f"GET {path} -> {r.status}")
        return data
    except Exception as e:
        log(f"GET {path} -> ERRORE {e!r}")
        raise

def post(path, body):
    log(f"POST {path} body={json.dumps(body)}")
    req = urllib.request.Request(HOST + path, data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=15) as r:
            data = json.load(r)
        log(f"POST {path} -> {r.status} resp={json.dumps(data)[:500]}")
        return r.status, data
    except urllib.error.HTTPError as e:
        try:
            data = json.load(e)
        except Exception:
            data = {"raw": e.read().decode()[:300]}
        log(f"POST {path} -> HTTP {e.code} resp={json.dumps(data)[:500]}")
        return e.code, data
    except Exception as e:
        log(f"POST {path} -> ERRORE {e!r}")
        return 0, {"error": str(e)}

def riepilogo(d):
    inst = ", ".join(f"{i['model']} status={i['status']} port={i['port']}"
                     for i in d.get("instances", [])) or "nessuna istanza"
    jobs = ", ".join(f"{j.get('kind')} id={j.get('id')} state={j.get('state')}"
                     for j in d.get("jobs", [])) or "nessun job"
    log(f"poll: istanze [{inst}] | jobs [{jobs}]")

def lista():
    log("=== LISTA (sola lettura) ===")
    d = get("/api/native")
    log("Modelli installati (scaricati):")
    for m in d["installed"]["models"]:
        log(f"  {m['model']} ready={m.get('ready')} missing={m.get('missing')} diskGb={m.get('diskGb')}")
    log("Istanza ora caricata:")
    for i in d["instances"]:
        log(f"  {i['model']} status={i['status']} port={i['port']}")
    return d

def attesa(modello, timeout_s=600):
    log(f"Attesa ready per {modello} (timeout {timeout_s} s)")
    t0 = time.time()
    while time.time() - t0 < timeout_s:
        d = get("/api/native")
        riepilogo(d)
        for i in d["instances"]:
            if i["model"] == modello and i["status"] == "ready":
                log(f"ESITO OK: {modello} READY (port {i['port']})")
                return True
        for j in d.get("jobs", []):
            if j.get("kind") == "load" and j.get("state") in ("error", "failed", "cancelled"):
                log(f"ESITO PROBLEMA: job load fallito: {json.dumps(j)[:500]}")
                return False
        time.sleep(5)
    log(f"ESITO PROBLEMA: timeout {timeout_s} s, {modello} non ready")
    return False

def main():
    log(f"=== AVVIO switch_model.py args={sys.argv[1:]} ===")
    if len(sys.argv) < 2:
        lista()
        log("=== FINE (lista) ===")
        return
    modello = sys.argv[1]
    d = lista()
    ok = {m["model"]: m for m in d["installed"]["models"]}.get(modello)
    if not ok:
        log(f"ESITO PROBLEMA: {modello} non è tra i modelli installati.")
        sys.exit(1)
    if not ok.get("ready"):
        log(f"ATTENZIONE: {modello} ready=False, missing={ok.get('missing')}. Il load può fallire.")
    status, resp = post("/api/native/operations", {"kind": "load", "args": {"model": modello}})
    if status != 202:
        log("ESITO PROBLEMA: operazione rifiutata, load non partito.")
        sys.exit(1)
    if not attesa(modello):
        log("=== FINE (fallita) ===")
        sys.exit(1)
    log("Verifica /v1/models:")
    log(json.dumps(get("/v1/models"), indent=1)[:2000])
    log("ESITO OK: load completato. Ora in Unsloth Studio: refresh provider StrataApp e salva, poi scegli il modello nella tendina.")
    log("=== FINE (ok) ===")

if __name__ == "__main__":
    main()
