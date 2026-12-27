#!/usr/bin/env python3
# App GUI Windows per il proxy Strata (compilata in StrataProxy.exe via PyInstaller).
# Grafica CustomTkinter come StrataSync: BG #161a1d, card #1c2226, verde #34d399.
# Ospita proxy_strata.make_server() in un thread; nessuna finestra cmd.
# Al fermo del proxy ripristina le impostazioni originali di Unsloth (snapshot JSON).
import ctypes, ctypes.wintypes as wt, json, locale, os, shutil, socket, sqlite3, sys, threading, time, urllib.request, uuid, winreg
from tkinter import messagebox
from datetime import datetime, timedelta, timezone
from pathlib import Path

HERE = os.path.dirname(os.path.abspath(sys.argv[0])) if len(sys.argv) > 0 else os.getcwd()

def _detect_upstream_port():
    # Porta Strata attuale, automatica: shell-prefs.json (porta impostata,
    # 0 = default 47831), poi verifica con /api/native; se non risponde,
    # prova le porte vicine. Il proxy usa la stessa porta +1 (ultima cifra).
    candidates = []
    try:
        with open(os.path.expanduser(r"~\AppData\Local\Strata\shell-prefs.json"), encoding="utf-8") as f:
            prefs = json.load(f)
        if isinstance(prefs.get("port"), int) and prefs["port"] > 0:
            candidates.append(prefs["port"])
    except Exception:
        pass
    candidates += [47831, 47830, 47832, 47833, 47834, 47835, 47836, 47837, 47838, 47839, 8791]
    seen = set()
    for p in candidates:
        if p in seen:
            continue
        seen.add(p)
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{p}/api/native", timeout=2) as r:
                if r.status == 200:
                    return p
        except Exception:
            pass
    return 47831

UPSTREAM_PORT = _detect_upstream_port()
UPSTREAM = f"http://127.0.0.1:{UPSTREAM_PORT}"
PORT = UPSTREAM_PORT + 1
LOG_PATH = os.path.join(HERE, "proxy.log")
SNAP_PATH = os.path.join(HERE, "studio_original.json")

APP_NAME = "Strata Proxy"
APP_VERSION = "1.0"
AUTHOR = "Mattia Di Giuseppe"
AUTHOR_SITE = "Simpleweb.it"
AUTHOR_MAIL = "mattia.digiuseppe@simpleweb.it"

# Lingua come StrataSync: rilevamento da locale, override con STRATAPROXY_LANG.
TXT = {
    "it": {
        "started": "avviato",
        "already": "gia attivo (server in esecuzione)",
        "port_busy": "porta {port} occupata da un altro processo",
        "started_log": "=== Proxy avviato da StrataProxy (porta {p}) ===",
        "restore_start": "Ripristino config: in corso...",
        "restore_none": "Ripristino config: nessun snapshot",
        "restore_done": "Ripristino config: fatto",
        "already_stopped": "gia fermo",
        "stopped": "fermato (impostazioni Studio ripristinato)",
        "no_loaded": "nessun modello caricato",
        "cfg_start": "Configura Studio: in corso...",
        "no_ready": "modelli ready non disponibili",
        "no_db": "studio.db non trovato",
        "already_cfg": "gia configurato",
        "ask_update": "Aggiorno la connessione 'StrataApp' in Unsloth Studio?\nPorta: {port}\nModelli: {models}",
        "update_refused": "aggiornamento rifiutato",
        "cfg_done": "Configura Studio: fatto ({n} modelli, porta {port}, backup {b})",
        "configured": "configurato (backup: {b})",
        "subtitle": "Proxy per Unsloth Studio  ·  127.0.0.1:{port}",
        "proxy_label": "Proxy:",
        "loaded_label": "-  Modello caricato:",
        "loadable": "Caricabili: ",
        "start_btn": "Avvia proxy",
        "stop_btn": "Ferma proxy",
        "cfg_btn": "Configura Unsloth",
        "configured_btn": "Unsloth configurato",
        "autostart_btn": "Autostart",
        "autostart_state": "Autostart: {state}",
        "restore_btn": "Ripristina Unsloth",
        "exit_btn": "Esci",
        "log_heading": "Log (proxy.log)",
        "active": "ATTIVO",
        "stopped_state": "FERMO",
        "started_btn": "Proxy avviato",
        "show_menu": "Mostra",
        "quit_menu": "Chiudi app",
    },
    "en": {
        "started": "started",
        "already": "already running (server running)",
        "port_busy": "port {port} occupied by another process",
        "started_log": "=== Proxy started by StrataProxy (port {p}) ===",
        "restore_start": "Restore config: in progress...",
        "restore_none": "Restore config: no snapshot",
        "restore_done": "Restore config: done",
        "already_stopped": "already stopped",
        "stopped": "stopped (Studio settings restored)",
        "no_loaded": "no model loaded",
        "cfg_start": "Configure Studio: in progress...",
        "no_ready": "no ready models available",
        "no_db": "studio.db not found",
        "already_cfg": "already configured",
        "ask_update": "Update the 'StrataApp' connection in Unsloth Studio?\nPort: {port}\nModels: {models}",
        "update_refused": "update refused",
        "cfg_done": "Configure Studio: done ({n} models, port {port}, backup {b})",
        "configured": "configured (backup: {b})",
        "subtitle": "Proxy for Unsloth Studio  ·  127.0.0.1:{port}",
        "proxy_label": "Proxy:",
        "loaded_label": "-  Loaded model:",
        "loadable": "Loadable: ",
        "start_btn": "Start proxy",
        "stop_btn": "Stop proxy",
        "cfg_btn": "Configure Unsloth",
        "configured_btn": "Unsloth configured",
        "autostart_btn": "Autostart",
        "autostart_state": "Autostart: {state}",
        "restore_btn": "Restore Unsloth",
        "exit_btn": "Exit",
        "log_heading": "Log (proxy.log)",
        "active": "ACTIVE",
        "stopped_state": "STOPPED",
        "started_btn": "Proxy started",
        "show_menu": "Show",
        "quit_menu": "Quit app",
    },
}

def detect_lang():
    # Argomento da riga di comando: StrataProxy.exe --lang en  (o --lang=en, --en)
    # Precedenza: argomento > STRATAPROXY_LANG > locale di sistema.
    args = sys.argv[1:]
    for i, a in enumerate(args):
        low = a.lower()
        if low in ("--en", "--english", "--lang=en"):
            return "en"
        if low in ("--it", "--italian", "--lang=it"):
            return "it"
        if low == "--lang" and i + 1 < len(args) and args[i + 1].lower() in TXT:
            return args[i + 1].lower()
    env = (os.environ.get("STRATAPROXY_LANG") or "").lower()
    if env in TXT:
        return env
    try:
        import warnings
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", DeprecationWarning)
            loc = locale.getdefaultlocale()[0] or ""
    except Exception:
        loc = ""
    return "it" if loc.lower().startswith("it") else "en"

LANG = detect_lang()
T = TXT[LANG]

server = None

def proxy_running():
    return server is not None

def port_open():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=2):
            return True
    except OSError:
        return False

def start_proxy():
    global server
    if proxy_running():
        return T["already"]
    if port_open():
        return T["port_busy"].format(port=PORT)
    os.environ["STRATAPROXY_UPSTREAM"] = UPSTREAM
    os.environ["STRATAPROXY_PORT"] = str(PORT)
    import proxy_strata
    server = proxy_strata.make_server()
    threading.Thread(target=server.serve_forever, daemon=True).start()
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(f"{(datetime.now(timezone.utc) + timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')}  {T['started_log'].format(p=PORT)}\n")
    return T["started"]

def log_line(msg):
    # Solo voci utili all'utente: proxy, configurazione, ripristino.
    # Le voci da sviluppatore (tray, icone) non vanno nel log.
    if not (msg.startswith("Configura Studio:") or msg.startswith("Ripristino config:")
            or msg.startswith("Configure Studio:") or msg.startswith("Restore config:")
            or msg.startswith("Proxy")):
        return
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write(f"{(datetime.now(timezone.utc) + timedelta(hours=1)).strftime('%Y-%m-%d %H:%M:%S')}  {msg}\n")
    except Exception:
        pass

def restore_studio():
    log_line(T["restore_start"])
    if not os.path.exists(SNAP_PATH):
        log_line(T["restore_none"])
        return
    try:
        with open(SNAP_PATH, encoding="utf-8") as f:
            snap = json.load(f)
        db = sqlite3.connect(os.path.expanduser(r"~/.unsloth/studio/studio.db"))
        if snap.get("created"):
            db.execute("DELETE FROM llm_providers WHERE id=?", (snap["id"],))
        else:
            cols = list(snap["row"].keys())
            db.execute(f"UPDATE llm_providers SET {', '.join(c + '=?' for c in cols)} WHERE id=?",
                       [snap["row"][c] for c in cols] + [snap["id"]])
        db.commit()
        db.close()
        os.remove(SNAP_PATH)
        log_line(T["restore_done"])
    except Exception:
        pass

def stop_proxy():
    global server
    if server is None:
        return T["already_stopped"]
    server.shutdown()
    server.server_close()
    server = None
    restore_studio()
    return T["stopped"]

def ready_models():
    try:
        with urllib.request.urlopen(UPSTREAM + "/api/native", timeout=5) as r:
            d = json.load(r)
        return [m["model"] for m in d["installed"]["models"] if m.get("ready")]
    except Exception:
        return []

def loaded_model():
    try:
        with urllib.request.urlopen(UPSTREAM + "/api/native", timeout=5) as r:
            d = json.load(r)
        for i in d["instances"]:
            if i["status"] == "ready":
                return i["model"]
    except Exception:
        pass
    return T["no_loaded"]

def _apply_studio_config(app, db_path, row, cols, models):
    # Thread: snapshot + copia db + aggiornamento DB. Il risultato va in
    # app.cfg_thread_result; il thread principale lo raccoglie con polling.
    # Nessun widget qui: messagebox/refresh restano nel thread principale.
    try:
        with open(SNAP_PATH, "w", encoding="utf-8") as f:
            json.dump({"created": not bool(row), "id": row[0] if row else uuid.uuid4().hex,
                       "row": {c: row[i] for i, c in enumerate(cols)} if row else {}}, f)
        import glob as _glob
        for _old in _glob.glob(os.path.join(HERE, "studio.db.bak-*.sqlite")):
            try: os.remove(_old)
            except Exception: pass
        backup = os.path.join(HERE, "studio.db.bak.sqlite")
        shutil.copyfile(db_path, backup)
        now = datetime.now(timezone.utc).isoformat()
        db = sqlite3.connect(db_path)
        try:
            if row:
                db.execute("UPDATE llm_providers SET base_url=?, models_json=?, available_models_json=?, updated_at=? WHERE display_name='StrataApp'",
                           (f"http://127.0.0.1:{PORT}/v1", json.dumps(models), json.dumps(models), now))
            else:
                db.execute("INSERT INTO llm_providers (id, provider_type, display_name, base_url, is_enabled, created_at, updated_at, models_json, available_models_json, api_type, max_output_tokens, reasoning_config_json, shared, auto_compact_tokens, manual_models_json, request_usage) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                           (uuid.uuid4().hex, "custom", "StrataApp", f"http://127.0.0.1:{PORT}/v1", 1, now, now, json.dumps(models), json.dumps(models), "chat_completions", 32768, '{"enabled":true,"style":"reasoning_effort"}', 0, 95, "[]", 1))
            db.commit()
        finally:
            db.close()
        log_line(T["cfg_done"].format(n=len(models), b=os.path.basename(backup), port=PORT))
        app.cfg_thread_result = T["configured"].format(b=os.path.basename(backup))
    except Exception:
        app.cfg_thread_result = T["update_refused"]

def already_configured():
    # Lettura sola dal DB di Unsloth: esiste una connessione verso Strata
    # (base_url http://127.0.0.1:...) in qualunque provider, senza legarsi
    # a porta (47831 host o 47832 proxy) ne' a nome. All'avvio: se gia'
    # configurato, Ripristina subito e Configura disabilitato come Avviato.
    try:
        db_path = os.path.expanduser(r"~/.unsloth/studio/studio.db")
        if not os.path.exists(db_path):
            return False
        db = sqlite3.connect(db_path)
        try:
            rows = db.execute("SELECT base_url FROM llm_providers").fetchall()
        finally:
            db.close()
        return any(isinstance(r[0], str) and r[0].startswith("http://127.0.0.1:") for r in rows)
    except Exception:
        return False

def ensure_studio_config_async(app):
    # Thread principale: controlli rapidi + ask. Ritorna una stringa se gia'
    # concluso (no_ready/no_db/already_cfg/rifiuto), None se ha avviato il
    # thread (copia + DB): la finestra resta viva durante la copia.
    log_line(T["cfg_start"])
    models = ready_models()
    if not models:
        return T["no_ready"]
    db_path = os.path.expanduser(r"~/.unsloth/studio/studio.db")
    if not os.path.exists(db_path):
        return T["no_db"]
    db = sqlite3.connect(db_path)
    try:
        cols = [r[1] for r in db.execute("PRAGMA table_info(llm_providers)").fetchall()]
        row = db.execute("SELECT * FROM llm_providers WHERE display_name='StrataApp'").fetchone()
    finally:
        db.close()
    if row and row[cols.index("base_url")] == f"http://127.0.0.1:{PORT}/v1" \
            and json.loads(row[cols.index("models_json")]) == models:
        return T["already_cfg"]
    if row:
        if not messagebox.askyesno("Strata Proxy",
                T["ask_update"].format(models=', '.join(models), port=PORT)):
            return T["update_refused"]
    app.cfg_thread_result = None
    threading.Thread(target=_apply_studio_config, args=(app, db_path, row, cols, models),
                     daemon=True).start()
    return None

def set_window_icon(win):
    # Come StrataSync: iconbitmap sulla finestra (exe -> _MEIPASS, sorgente -> cartella script).
    try:
        base = Path(getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent)))
        ico = base / "strata-proxy.ico"
        if ico.exists():
            win.iconbitmap(str(ico))
    except Exception:
        pass  # solo sviluppatore: non va nel log dell'utente

def logo_image():
    base = Path(getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent)))
    png = base / "simpleweb_logo.png"
    return str(png) if png.exists() else None

def tray_image():
    # PNG 256 (strata-proxy.png) ridimensionato a 32 per la tray pystray.
    try:
        from PIL import Image
        base = Path(getattr(sys, "_MEIPASS", str(Path(__file__).resolve().parent)))
        png = base / "strata-proxy.png"
        if png.exists():
            return Image.open(png).convert("RGBA").resize((32, 32))
    except Exception:
        pass  # solo sviluppatore: non va nel log dell'utente
    return None

def _single_instance():
    """Una sola istanza. Il mutex viene prima: il lancio PyInstaller
    crea due processi (bootloader + child) con lo stesso nome, e il
    controllo processi da solo vede il fratello e esce subito (la
    finestra spariva in fretta). Se il mutex esiste gia' (183), un'
    altra istanza vera gira: porta la sua finestra in primo piano
    ed esci. Il processo padre (bootloader) e' escluso dai candidati."""
    try:
        import ctypes, subprocess
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "StrataProxySingleInstance")
        if h and ctypes.windll.kernel32.GetLastError() == 183:
            # Padre (bootloader) con argtypes: senza, parent resta 0.
            parent = ctypes.c_ulong(0)
            try:
                ctypes.windll.kernel32.GetParentProcessId.argtypes = [ctypes.POINTER(ctypes.c_ulong), ctypes.c_void_p]
                ctypes.windll.kernel32.GetParentProcessId.restype = ctypes.c_int
                ctypes.windll.kernel32.GetParentProcessId(ctypes.byref(parent), None)
            except Exception:
                pass
            try:
                pids = [int(x) for x in subprocess.check_output(
                    ['powershell', '-NoProfile', '-Command',
                     'Get-Process StrataProxy -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id'],
                    text=True).split() if x.strip().isdigit()]
            except Exception:
                pids = []
            others = [p for p in pids if p != os.getpid() and p != parent.value]
            try:
                with open(os.path.join(HERE, "single.log"), "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now(timezone.utc).isoformat()} mutex-exists others={others} parent={parent.value} pid={os.getpid()}\n")
            except Exception:
                pass
            # Flag sempre: la prima istanza ritira/deiconify anche se
            # ShowWindow fallisce (finestra withdrawn).
            try:
                open(os.path.join(HERE, "show_requested.txt"), "w").close()
            except Exception:
                pass
            if others:
                user32 = ctypes.windll.user32
                user32.GetWindowThreadProcessId.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_ulong)]
                user32.GetWindowThreadProcessId.restype = ctypes.c_ulong
                user32.GetWindowTextW.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_int]
                user32.GetWindowTextW.restype = ctypes.c_int
                user32.EnumWindows.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
                user32.EnumWindows.restype = ctypes.c_int
                user32.ShowWindow.argtypes = [ctypes.c_void_p, ctypes.c_int]
                user32.ShowWindow.restype = ctypes.c_int
                user32.SetForegroundWindow.argtypes = [ctypes.c_void_p]
                user32.SetForegroundWindow.restype = ctypes.c_int
                CB = ctypes.WINFUNCTYPE(ctypes.c_int, ctypes.c_void_p, ctypes.c_void_p)
                candidates = []
                def cb(hwnd, _):
                    pid = ctypes.c_ulong(0)
                    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
                    if pid.value in others:
                        buf = ctypes.create_string_buffer(512)
                        user32.GetWindowTextW(hwnd, buf, 512)
                        # GetWindowTextW scrive UTF-16LE senza BOM:
                        # decode('utf-16') dava titolo vuoto.
                        title = buf.raw.decode('utf-16-le', 'replace').strip()
                        candidates.append((title == 'Strata Proxy', hwnd))
                    return 1
                user32.EnumWindows(CB(cb), 0)
                candidates.sort(reverse=True)
                hwnd = candidates[0][1] if candidates else 0
                if hwnd:
                    user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                    user32.SetForegroundWindow(hwnd)
            return True
        try:
            with open(os.path.join(HERE, "single.log"), "a", encoding="utf-8") as f:
                f.write(f"{datetime.now(timezone.utc).isoformat()} mutex-created pid={os.getpid()}\n")
        except Exception:
            pass
        return False
    except Exception:
        pass
    return False

def run_gui():
    import customtkinter as ctk
    if _single_instance():
        return
    ctk.set_appearance_mode("dark")
    ctk.set_window_scaling(0.8)
    BG, CARD = "#161a1d", "#1c2226"
    FG, DIMC = "#eef1f3", "#9aa0a6"
    GREEN, GREEN_H = "#34d399", "#2bb886"
    ON_GREEN = "#101417"
    TRACK = "#2a3237"
    MUTED = "#7d8590"

    class App(ctk.CTk):
        def __init__(self):
            super().__init__()
            self.title("Strata Proxy")
            self.geometry("1000x920+0+0")
            self.minsize(950, 500)
            self.resizable(False, False)
            self.configure(fg_color=BG)
            set_window_icon(self)
            ctk.CTkLabel(self, text="STRATA  PROXY", font=ctk.CTkFont(size=22, weight="bold"),
                         text_color=GREEN).pack(padx=18, pady=(12, 2))
            ctk.CTkLabel(self, text=T["subtitle"].format(port=PORT),
                         font=ctk.CTkFont(size=12), text_color=DIMC).pack(padx=18, pady=(0, 8))
            card_s = ctk.CTkFrame(self, corner_radius=12, fg_color=CARD)
            card_s.pack(fill="x", padx=18, pady=6)
            self.state_row = ctk.CTkFrame(card_s, fg_color="transparent")
            self.state_row.pack(anchor="w", padx=14, pady=(6, 2))
            ctk.CTkLabel(self.state_row, text=T["proxy_label"], font=ctk.CTkFont(size=13, weight="bold"),
                         text_color=FG).pack(side="left")
            self.state_label = ctk.CTkLabel(self.state_row, text="...", font=ctk.CTkFont(size=13),
                                            text_color="#e57373")
            self.state_label.pack(side="left", padx=6)
            ctk.CTkLabel(self.state_row, text=T["loaded_label"], font=ctk.CTkFont(size=13, weight="bold"),
                         text_color=FG).pack(side="left", padx=6)
            self.model_label = ctk.CTkLabel(self.state_row, text="...", font=ctk.CTkFont(size=13),
                                            text_color=FG)
            self.model_label.pack(side="left", padx=6)
            # Senza wraplength: una sola riga (prima wraplength=500 faceva
            # andare a capo la lista dei modelli caricabili).
            self.models_label = ctk.CTkLabel(card_s, text="...", font=ctk.CTkFont(size=12),
                                             text_color=DIMC, justify="left")
            self.models_label.pack(anchor="w", padx=14, pady=(8, 10))
            bar = ctk.CTkFrame(self, fg_color="transparent")
            bar.pack(fill="x", padx=18, pady=6)
            # Pulsanti in pack con expand: lo spazio extra della bar si divide
            # in modo uguale fra tutti, quindi insieme occupano tutta la
            # larghezza della bar (e della finestra).
            # Avvia: verde/nero SOLO se avviato (refresh); fermo = grigio.
            self.btn_start = ctk.CTkButton(bar, text=T["start_btn"], height=36, width=80,
                                           fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                           command=lambda: run_with_progress(start_proxy))
            self.btn_start.configure(state="normal")
            self.btn_start.pack(side="left", fill="x", expand=True, padx=5)
            # Ferma: creato ma non in pack finche' il proxy non e' avviato
            # (refresh lo mostra/s nasconde, fra Avvia e Configura).
            self.btn_stop = ctk.CTkButton(bar, text=T["stop_btn"], height=36, width=80,
                                          fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                          command=lambda: run_with_progress(stop_proxy))
            self.stop_visible = False
            # Pista chiara: TRACK si fondeva col fondo e la barra non si vedeva.
            # Progress sul pulsante premuto: il suo sfondo si riempie dal
            # colore originale al verde in 1200 ms, poi torna. Niente barra sotto.
            # Spinner verde al centro, sopra il log (place, non pack).
            _spin_frames = "⠋⠙⠹⠟⠛⠳⠲"
            def start_spinner():
                # Spinner testo al centro (niente barra che sporge ai lati).
                try:
                    if getattr(self, "_spin_id", None) is not None:
                        return
                    self.spinner.place(relx=0.5, rely=0.5, anchor="center")
                    self._spin_i = 0
                    def _tick():
                        self.spinner.configure(text=_spin_frames[self._spin_i % len(_spin_frames)])
                        self._spin_i += 1
                        self._spin_id = self.after(100, _tick)
                    _tick()
                except Exception:
                    pass
            def stop_spinner():
                try:
                    if getattr(self, "_spin_id", None) is not None:
                        self.after_cancel(self._spin_id)
                        self._spin_id = None
                    self.spinner.configure(text="")
                    self.spinner.place_forget()
                except Exception:
                    pass
            def run_with_progress(fn):
                start_spinner()
                fn()
                self.after(1200, lambda: (stop_spinner(), self.refresh()))
            def _finish_cfg(result):
                # Solo se ha funzionato: Configura diventa verde e non cliccabile
                # (come Proxy avviato). Rifiuto/errori restano cliccabili.
                if ("fatto" in result or "done" in result.lower()
                        or "gia configurato" in result or "already configured" in result
                        or "configurato (" in result or "configured (" in result):
                    self.cfg_done = True
                stop_spinner()
                messagebox.showinfo('Strata Proxy', result)
                self.refresh()
            def _wait_cfg():
                # Polling nel thread principale: il thread copia/DB scrive in
                # self.cfg_thread_result, qui si raccoglie senza bloccare la UI.
                if getattr(self, "cfg_thread_result", None) is None:
                    self.after(200, _wait_cfg)
                    return
                result = self.cfg_thread_result
                self.cfg_thread_result = None
                _finish_cfg(result)
            def run_cfg():
                start_spinner()
                result = ensure_studio_config_async(self)
                if result is not None:
                    self.after(1200, lambda: _finish_cfg(result))
                else:
                    self.after(200, _wait_cfg)
            def run_restore():
                start_spinner()
                restore_studio()
                # Ripristino fatto: Configura torna cliccabile (snapshot sparito).
                self.cfg_done = False
                self.after(1200, lambda: (stop_spinner(), self.refresh()))
            self.btn_cfg = ctk.CTkButton(bar, text=T["cfg_btn"], height=36, width=80,
                                         fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                         command=lambda: run_cfg())
            self.btn_cfg.pack(side="left", fill="x", expand=True, padx=5)
            self.btn_restore = ctk.CTkButton(bar, text=T["restore_btn"], height=36, width=80,
                                            fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                            command=lambda: run_restore())
            # Creato ma non in pack finche' non serve: si mostra in refresh(),
            card_l = ctk.CTkFrame(self, corner_radius=12, fg_color=CARD)
            card_l.pack(fill="both", expand=True, padx=18, pady=6)
            ctk.CTkLabel(card_l, text=T["log_heading"], font=ctk.CTkFont(size=13),
                         text_color=FG).pack(anchor="w", padx=14, pady=(10, 2))
            self.log_box = ctk.CTkTextbox(card_l, fg_color="#12161a", text_color=FG,
                                          font=ctk.CTkFont(size=11), height=220, state="disabled")
            self.log_box.pack(fill="both", expand=True, padx=12, pady=(4, 12))
            # Spinner: un solo carattere verde, al centro (place, non pack).
            self.spinner = ctk.CTkLabel(card_l, text="", text_color=GREEN,
                                        font=ctk.CTkFont(size=28))
            self._spin_id = None
            self._spin_i = 0
            self.spinner.place_forget()
            # credits in fondo come in StrataSync: logo, autore, versione —
            # riservati in basso (side=bottom) cosi il log (expand=True) non li copre
            card_c = ctk.CTkFrame(self, fg_color="transparent")
            card_c.pack(side="bottom", anchor="center", padx=16, pady=(4, 10))
            png = logo_image()
            if png:
                try:
                    from PIL import Image
                    img = ctk.CTkImage(light_image=Image.open(png), dark_image=Image.open(png),
                                       size=(120, 38))
                    ctk.CTkLabel(card_c, image=img, text="").pack(side="left", padx=(0, 14))
                except Exception:
                    pass  # solo sviluppatore: non va nel log dell'utente
            col = ctk.CTkFrame(card_c, fg_color="transparent")
            col.pack(side="left")
            ctk.CTkLabel(col, text=f"{APP_NAME} {APP_VERSION}",
                         font=ctk.CTkFont(size=12, weight="bold"),
                         text_color=MUTED).pack(anchor="w")
            ctk.CTkLabel(col, justify="left",
                         font=ctk.CTkFont(size=11), text_color=MUTED,
                         text=f"{AUTHOR}\n{AUTHOR_SITE} · {AUTHOR_MAIL}").pack(anchor="w")
            self.btn_exit = ctk.CTkButton(bar, text=T["exit_btn"], height=36, width=80,
                                          fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                          command=lambda: self.on_close())
            self.btn_exit.pack(side="left", fill="x", expand=True, padx=5)
            self.restore_visible = False
            # All'avvio: se Unsloth e' gia' configurato, Configura verde e
            # disabilitato (come Avviato) e Ripristina subito visibile.
            self.cfg_done = already_configured()
            self.show_requested = False
            self.quit_requested = False
            self.tray_setup()
            self._tray_minimize_watch()
            try:
                open(LOG_PATH, "w", encoding="utf-8").close()
            except Exception:
                pass  # log pulito ad ogni nuovo avvio dell'app
            self.refresh()

        def on_close(self):
            try:
                with open(os.path.join(HERE, "close.log"), "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now(timezone.utc).isoformat()} on_close pid={os.getpid()}\n")
            except Exception:
                pass
            self.hide_tray()
            stop_proxy()
            try:
                open(LOG_PATH, "w", encoding="utf-8").close()
            except Exception:
                pass
            self.destroy()

        # X chiude davvero (non nasconde in tray): prima la finestra
        # spariva da sola al primo avvio.
        def minimize_to_tray(self):
            # X e _ nascondono in tray (withdraw), non chiudono:
            # chiude solo il menu tray "Chiudi app".
            try:
                with open(os.path.join(HERE, "close.log"), "a", encoding="utf-8") as f:
                    f.write(f"{datetime.now(timezone.utc).isoformat()} WM_DELETE_WINDOW withdraw pid={os.getpid()}\n")
            except Exception:
                pass
            try: self.withdraw()
            except Exception: pass

        def _tray_minimize_watch(self):
            # Consuma qui (thread principale Tk) le richieste della tray:
            # le callback pystray girano nel thread pystray, dove
            # deiconify()/destroy() non vanno. Qui si fanno in main thread.
            if getattr(self, "quit_requested", False):
                self.quit_requested = False
                self.on_close()
                return
            if getattr(self, "show_requested", False):
                self.show_requested = False
                try:
                    self.deiconify()
                except Exception:
                    pass
            _flag = os.path.join(HERE, "show_requested.txt")
            if os.path.exists(_flag):
                try: os.remove(_flag)
                except Exception: pass
                self._show_grace = time.time()
                try: self.deiconify()
                except Exception: pass
            # _ (minimizza) nasconde in tray: se iconic, ritira.
            # Grace dopo "Mostra" per non ritirare subito.
            try:
                if self.state() == "iconic" and time.time() - getattr(self, "_show_grace", 0) > 2:
                    self.withdraw()
            except Exception:
                pass
            self.after(400, self._tray_minimize_watch)

        def tray_setup(self):
            self.tray_icon = None
            try:
                self.protocol("WM_DELETE_WINDOW", self.minimize_to_tray)
            except Exception:
                pass
            try:
                from PIL import Image, ImageDraw
                import pystray
                img = tray_image()
                if img is None:
                    img = Image.new("RGB", (32, 32), "#34d399")
                    d = ImageDraw.Draw(img)
                    d.text((10, 8), "S", fill="#101417")
                # default=True: il click sinistro sull'icona attiva
                # "Mostra" (pystray cerca un item default, altrimenti il
                # click sinistro non fa niente). Le callback impostano solo
                # flag: l'azione vera la fa il polling nel thread Tk.
                def on_show(icon, item):
                    self.show_requested = True
                def on_quit(icon, item):
                    self.quit_requested = True
                self.tray_icon = pystray.Icon("Strata Proxy", img,
                    menu=pystray.Menu(pystray.MenuItem(T["show_menu"], on_show, default=True),
                                      pystray.MenuItem(T["quit_menu"], on_quit)),
                    tooltip="Strata Proxy")
                self.tray_icon.run_detached()
            except Exception:
                pass  # solo sviluppatore: non va nel log dell'utente

        def hide_tray(self):
            if self.tray_icon is not None:
                try:
                    self.tray_icon.stop()
                except Exception:
                    pass
                self.tray_icon = None

        def refresh(self):
            # Sfarfallaio: configure() ridisegna ogni pulsante ogni 3 s anche
            # se nulla cambia. Qui si aggiorna solo quando il valore cambia.
            running = proxy_running()
            # Snapshot sparito (ripristino): ricontrolla il DB. Se gia'
            # configurato resta cfg_done, altrimenti Configura torna grigio.
            if not os.path.exists(SNAP_PATH):
                self.cfg_done = already_configured()
            # Verde e bloccato solo dopo configurazione riuscita (cfg_done),
            # con gli stessi colori di "Avviato". Dopo Ripristina (snapshot
            # sparito) torna grigio e cliccabile anche se il proxy gira.
            cfg_green = getattr(self, "cfg_done", False)
            cfg_disabled = cfg_green
            if running != getattr(self, "_last_running", None):
                self._last_running = running
                self.state_label.configure(text=T['active'] if running else T['stopped_state'],
                                          text_color=GREEN if running else "#e57373")
                # Avvia verde/nero solo se avviato; fermo grigio/FG.
                self.btn_start.configure(state="normal", text=T['started_btn'] if running else T['start_btn'],
                                        fg_color=GREEN if running else TRACK,
                                        text_color=ON_GREEN if running else FG)
                # Ferma: visibile SOLO se avviato (fra Avvia e Configura).
                if running and not self.stop_visible:
                    self.btn_stop.pack(side="left", fill="x", expand=True, padx=5, before=self.btn_cfg)
                    self.stop_visible = True
                elif not running and self.stop_visible:
                    self.btn_stop.pack_forget()
                    self.stop_visible = False
                self.btn_stop.configure(state="normal", fg_color=TRACK, text_color=FG)
            if (cfg_green, cfg_disabled) != getattr(self, "_last_cfg", None):
                self._last_cfg = (cfg_green, cfg_disabled)
                # Disabilitato: CTk usa text_color_disabled (non disabled_*,
                # che da ValueError a configure). Sfondo resta fg_color.
                # Verde/nero come Avviato quando cfg_done.
                # Solo il testo cambia quando configurato: "Studio configurato".
                self.btn_cfg.configure(state="disabled" if cfg_disabled else "normal",
                                      text=T["configured_btn"] if cfg_green else T["cfg_btn"],
                                      fg_color=GREEN if cfg_green else TRACK,
                                      text_color=ON_GREEN if cfg_green else FG,
                                      text_color_disabled=ON_GREEN if cfg_green else FG)
            model_text = loaded_model()
            if model_text != getattr(self, "_last_model_text", None):
                self._last_model_text = model_text
                self.model_label.configure(text=model_text)
            # Ripristina appena dopo Configura, dinamico: quando e' gia'
            # configurato (cfg_done, rilevato dal DB all'avvio o dopo
            # Configura) deve uscire subito, anche con proxy fermo. Quando
            # presente, Configura e' disabilitato con lo stesso colore di
            # Avviato (cfg_green = cfg_done, ON_GREEN).
            want_restore = getattr(self, "cfg_done", False)
            if want_restore and not self.restore_visible:
                # before=btn_exit: fra Configura e Esci (Autostart tolto).
                self.btn_restore.pack(side="left", fill="x", expand=True, padx=5, before=self.btn_exit)
                self.restore_visible = True
            elif not want_restore and self.restore_visible:
                self.btn_restore.pack_forget()
                self.restore_visible = False
            models_text = T["loadable"] + ", ".join(ready_models())
            if models_text != getattr(self, "_last_models_text", None):
                self._last_models_text = models_text
                self.models_label.configure(text=models_text)
            if os.path.exists(LOG_PATH):
                try:
                    with open(LOG_PATH, encoding="utf-8", errors="replace") as f:
                        log_text = "".join(f.readlines()[-30:])
                    if log_text != getattr(self, "_last_log_text", None):
                        self._last_log_text = log_text
                        self.log_box.configure(state="normal")
                        self.log_box.delete("1.0", "end")
                        self.log_box.insert("1.0", log_text)
                        self.log_box.configure(state="disabled")
                except Exception:
                    pass
            self.after(3000, self.refresh)

    try:
        App().mainloop()
    except Exception:
        # Se la finestra sparisce in fretta, l'errore resta in crash.log
        # invece di sparire con il processo.
        import traceback
        try:
            with open(os.path.join(HERE, "crash.log"), "w", encoding="utf-8") as f:
                traceback.print_exc(file=f)
        except Exception:
            pass
    try:
        with open(os.path.join(HERE, "mainloop.log"), "a", encoding="utf-8") as f:
            f.write(f"{datetime.now(timezone.utc).isoformat()} mainloop-returned pid={os.getpid()}\n")
    except Exception:
        pass

if __name__ == "__main__":
    run_gui()
