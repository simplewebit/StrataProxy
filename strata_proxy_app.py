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
UPSTREAM = "http://127.0.0.1:47831"
PORT = 47832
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
        "port_busy": "porta 47832 occupata da un altro processo",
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
        "ask_update": "Aggiorno la connessione 'StrataApp' in Unsloth Studio?\nPorta: 47832\nModelli: {models}",
        "update_refused": "aggiornamento rifiutato",
        "cfg_done": "Configura Studio: fatto ({n} modelli, porta 47832, backup {b})",
        "configured": "configurato (backup: {b})",
        "subtitle": "Proxy per Unsloth Studio  ·  127.0.0.1:47832",
        "proxy_label": "Proxy:",
        "loaded_label": "-  Modello caricato:",
        "loadable": "Caricabili: ",
        "start_btn": "Avvia proxy",
        "stop_btn": "Ferma proxy",
        "cfg_btn": "Configura Studio",
        "autostart_btn": "Autostart",
        "autostart_state": "Autostart: {state}",
        "restore_btn": "Ripristina config",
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
        "port_busy": "port 47832 occupied by another process",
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
        "ask_update": "Update the 'StrataApp' connection in Unsloth Studio?\nPort: 47832\nModels: {models}",
        "update_refused": "update refused",
        "cfg_done": "Configure Studio: done ({n} models, port 47832, backup {b})",
        "configured": "configured (backup: {b})",
        "subtitle": "Proxy for Unsloth Studio  ·  127.0.0.1:47832",
        "proxy_label": "Proxy:",
        "loaded_label": "-  Loaded model:",
        "loadable": "Loadable: ",
        "start_btn": "Start proxy",
        "stop_btn": "Stop proxy",
        "cfg_btn": "Configure Studio",
        "autostart_btn": "Autostart",
        "autostart_state": "Autostart: {state}",
        "restore_btn": "Restore config",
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
        return T["port_busy"]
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

def autostart_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                            r"Software\Microsoft\Windows\CurrentVersion\Run") as k:
            return winreg.QueryValueEx(k, "StrataProxyTray")[0] != ""
    except FileNotFoundError:
        return False

def set_autostart(on):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Run", 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, "StrataProxyTray", 0, winreg.Reg_SZ, f'"{sys.executable}"')
        else:
            try:
                winreg.DeleteValue(k, "StrataProxyTray")
            except FileNotFoundError:
                pass

def ensure_studio_config():
    log_line(T["cfg_start"])
    models = ready_models()
    if not models:
        return T["no_ready"]
    db_path = os.path.expanduser(r"~/.unsloth/studio/studio.db")
    if not os.path.exists(db_path):
        return T["no_db"]
    db = sqlite3.connect(db_path)
    cols = [r[1] for r in db.execute("PRAGMA table_info(llm_providers)").fetchall()]
    row = db.execute("SELECT * FROM llm_providers WHERE display_name='StrataApp'").fetchone()
    if row and row[cols.index("base_url")] == "http://127.0.0.1:47832/v1" \
            and json.loads(row[cols.index("models_json")]) == models:
        db.close()
        return T["already_cfg"]
    if row:
        if not messagebox.askyesno("Strata Proxy",
                T["ask_update"].format(models=', '.join(models))):
            db.close()
            return T["update_refused"]
    with open(SNAP_PATH, "w", encoding="utf-8") as f:
        json.dump({"created": not bool(row), "id": row[0] if row else uuid.uuid4().hex,
                   "row": {c: row[i] for i, c in enumerate(cols)} if row else {}}, f)
    # Solo l'ultimo backup: nome fisso, vecchi .bak-* cancellati prima.
    import glob as _glob
    for _old in _glob.glob(os.path.join(HERE, "studio.db.bak-*.sqlite")):
        try: os.remove(_old)
        except Exception: pass
    backup = os.path.join(HERE, "studio.db.bak.sqlite")
    shutil.copyfile(db_path, backup)
    now = datetime.now(timezone.utc).isoformat()
    if row:
        db.execute("UPDATE llm_providers SET base_url=?, models_json=?, available_models_json=?, updated_at=? WHERE display_name='StrataApp'",
                   ("http://127.0.0.1:47832/v1", json.dumps(models), json.dumps(models), now))
    else:
        db.execute("INSERT INTO llm_providers (id, provider_type, display_name, base_url, is_enabled, created_at, updated_at, models_json, available_models_json, api_type, max_output_tokens, reasoning_config_json, shared, auto_compact_tokens, manual_models_json, request_usage) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (uuid.uuid4().hex, "custom", "StrataApp", "http://127.0.0.1:47832/v1", 1, now, now, json.dumps(models), json.dumps(models), "chat_completions", 32768, '{"enabled":true,"style":"reasoning_effort"}', 0, 95, "[]", 1))
    db.commit()
    db.close()
    log_line(T["cfg_done"].format(n=len(models), b=os.path.basename(backup)))
    return T["configured"].format(b=os.path.basename(backup))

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
    """Una sola istanza: se esiste gia, porta la finestra in primo piano e esci."""
    try:
        import ctypes, subprocess
        h = ctypes.windll.kernel32.CreateMutexW(None, False, "StrataProxySingleInstance")
        if ctypes.windll.kernel32.GetLastError() == 183:  # ERROR_ALREADY_EXISTS
            try:
                pids = subprocess.check_output(
                    ['powershell', '-NoProfile', '-Command',
                     'Get-Process StrataProxy -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id'],
                    text=True).split()
            except Exception:
                pids = []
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
                if str(pid.value) in pids:
                    buf = ctypes.create_string_buffer(512)
                    n = user32.GetWindowTextW(hwnd, buf, 512)
                    title = buf.value.decode('utf-16', 'replace').strip()
                    candidates.append((title == 'Strata Proxy', hwnd))
                return 1
            user32.EnumWindows(CB(cb), 0)
            candidates.sort(reverse=True)
            hwnd = candidates[0][1] if candidates else 0
            if hwnd:
                try:
                    open(os.path.join(HERE, "show_requested.txt"), "w").close()
                except Exception:
                    pass
                user32.ShowWindow(hwnd, 9)  # SW_RESTORE
                user32.SetForegroundWindow(hwnd)
            return True
    except Exception:
        pass
    return False

def run_gui():
    import customtkinter as ctk
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:
        pass
    if _single_instance():
        return
    ctk.set_appearance_mode("dark")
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
            self.geometry("820x920")
            self.minsize(780, 720)
            self.resizable(False, False)
            self.configure(fg_color=BG)
            set_window_icon(self)
            ctk.CTkLabel(self, text="STRATA  PROXY", font=ctk.CTkFont(size=22, weight="bold"),
                         text_color=GREEN).pack(padx=18, pady=(12, 2))
            ctk.CTkLabel(self, text=T["subtitle"],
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
            self.models_label = ctk.CTkLabel(card_s, text="...", font=ctk.CTkFont(size=12),
                                             text_color=DIMC, justify="left", wraplength=700)
            self.models_label.pack(anchor="w", padx=14, pady=(8, 10))
            bar = ctk.CTkFrame(self, fg_color="transparent")
            bar.pack(fill="x", padx=18, pady=6)
            self.btn_start = ctk.CTkButton(bar, text=T["start_btn"], height=32, width=100,
                                           fg_color=GREEN, hover_color=GREEN_H, text_color=ON_GREEN,
                                           command=lambda: run_with_progress(start_proxy))
            self.btn_start.configure(state="normal")
            self.btn_start.pack(side="left", padx=5)
            self.btn_stop = ctk.CTkButton(bar, text=T["stop_btn"], height=32, width=100,
                                          fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                          command=lambda: run_with_progress(stop_proxy))
            self.btn_stop.pack(side="left", padx=5)
            # Pista chiara: TRACK si fondeva col fondo e la barra non si vedeva.
            # Progress sul pulsante premuto: il suo sfondo si riempie dal
            # colore originale al verde in 1200 ms, poi torna. Niente barra sotto.
            # Spinner verde al centro, sopra il log (place, non pack).
            def start_spinner():
                try:
                    self.spinner.place(relx=0.5, rely=0.5, anchor="center")
                    self.spinner.start()
                except Exception:
                    pass
            def stop_spinner():
                try:
                    self.spinner.stop()
                    self.spinner.place_forget()
                except Exception:
                    pass
            def run_with_progress(fn):
                start_spinner()
                fn()
                self.after(1200, lambda: (stop_spinner(), self.refresh()))
            def run_cfg():
                start_spinner()
                result = ensure_studio_config()
                self.after(1200, lambda: (stop_spinner(),
                                         messagebox.showinfo('Strata Proxy', result),
                                         self.refresh()))
            def run_restore():
                start_spinner()
                restore_studio()
                self.after(1200, lambda: (stop_spinner(), self.refresh()))
            self.btn_cfg = ctk.CTkButton(bar, text=T["cfg_btn"], height=32, width=100,
                                         fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                         command=lambda: run_cfg())
            self.btn_cfg.pack(side="left", padx=5)
            self.btn_auto = ctk.CTkButton(bar, text=T["autostart_btn"], height=32, width=90,
                                          fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                          command=lambda: (run_with_progress(
                                              lambda: set_autostart(not autostart_enabled())),
                                              self.after(1200, lambda: self.btn_auto.configure(
                                                  text=T["autostart_state"].format(state="ON" if autostart_enabled() else "OFF")))))
            self.btn_auto.pack(side="left", padx=5)
            self.btn_auto.configure(text=T["autostart_state"].format(state='ON' if autostart_enabled() else 'OFF'))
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
            self.btn_exit = ctk.CTkButton(bar, text=T["exit_btn"], height=32, width=100,
                                          fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                          command=lambda: self.on_close())
            self.btn_exit.pack(side="left", padx=5)
            card_l = ctk.CTkFrame(self, corner_radius=12, fg_color=CARD)
            card_l.pack(fill="both", expand=True, padx=18, pady=6)
            ctk.CTkLabel(card_l, text=T["log_heading"], font=ctk.CTkFont(size=13),
                         text_color=FG).pack(anchor="w", padx=14, pady=(10, 2))
            self.log_box = ctk.CTkTextbox(card_l, fg_color="#12161a", text_color=FG,
                                          font=ctk.CTkFont(size=11), height=220, state="disabled")
            self.log_box.pack(fill="both", expand=True, padx=12, pady=(4, 12))
            self.spinner = ctk.CTkProgressBar(card_l, mode="indeterminate", width=300, height=14,
                                              fg_color="#454e57", progress_color=GREEN)
            self.spinner.place_forget()
            self.btn_restore = ctk.CTkButton(bar, text=T["restore_btn"], height=32, width=100,
                                             fg_color=TRACK, hover_color="#3a454c", text_color=FG,
                                             command=lambda: run_restore())
            self.btn_restore.pack_forget()
            self.restore_visible = False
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
            self.hide_tray()
            stop_proxy()
            try:
                open(LOG_PATH, "w", encoding="utf-8").close()
            except Exception:
                pass
            self.destroy()

        def minimize_to_tray(self):
            self.withdraw()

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
            # Il pulsante di minimizzazione non chiama withdraw(): la finestra
            # resterebbe nella barra delle applicazioni. Se Tk la segna
            # iconic la ritiro subito: resta solo l'icona in tray.
            # IsIconic(winfo_id()) non va: winfo_id() non è l'HWND top-level
            # (verificato: state() diventa "iconic", IsIconic resta 0).
            try:
                if self.state() == "iconic":
                    if time.time() - getattr(self, "_show_grace", 0) > 5:
                        self.withdraw()
                    else:
                        try: self.deiconify()
                        except Exception: pass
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
            running = proxy_running()
            self.state_label.configure(text=T['active'] if running else T['stopped_state'],
                                      text_color=GREEN if running else "#e57373")
            self.model_label.configure(text=loaded_model())
            self.btn_start.configure(state="normal", text=T['started_btn'] if running else T['start_btn'],
                                    fg_color=GREEN, text_color=ON_GREEN)
            self.btn_stop.configure(state="normal" if running else "disabled",
                                   fg_color=TRACK, text_color=FG)
            want_restore = running and os.path.exists(SNAP_PATH)
            if want_restore and not self.restore_visible:
                self.btn_restore.pack(side="left", padx=5)
                self.restore_visible = True
            elif not want_restore and self.restore_visible:
                self.btn_restore.pack_forget()
                self.restore_visible = False
            self.models_label.configure(text=T["loadable"] + ", ".join(ready_models()))
            if os.path.exists(LOG_PATH):
                try:
                    with open(LOG_PATH, encoding="utf-8", errors="replace") as f:
                        self.log_box.configure(state="normal")
                        self.log_box.delete("1.0", "end")
                        self.log_box.insert("1.0", "".join(f.readlines()[-30:]))
                        self.log_box.configure(state="disabled")
                except Exception:
                    pass
            self.after(3000, self.refresh)

    App().mainloop()

if __name__ == "__main__":
    run_gui()
