#!/usr/bin/env python3
# App Windows con icona in tray che ospita il proxy Strata.
# Lancia proxy_strata.py come processo figlio con pythonw.exe (nessuna finestra).
# Autostart: chiave Run di HKCU (toggle dal menu). Solo stdlib.
import ctypes, ctypes.wintypes as wt, json, os, shutil, socket, sqlite3, subprocess, sys, threading, time, urllib.request, uuid, winreg
from datetime import datetime, timezone

HERE = os.path.dirname(os.path.abspath(__file__))
PROXY_PY = os.path.join(HERE, "proxy_strata.py")
PYTHONW = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
if not os.path.exists(PYTHONW):
    PYTHONW = sys.executable
UPSTREAM = "http://127.0.0.1:47831"
PORT = 47832
WM_TRAYICON = 0x0401  # WM_USER + 1

user32 = ctypes.windll.user32
kernel32 = ctypes.windll.kernel32
proc = None

def port_open():
    try:
        with socket.create_connection(("127.0.0.1", PORT), timeout=2):
            return True
    except OSError:
        return False

def is_running():
    return (proc is not None and proc.poll() is None) or port_open()

def start_proxy():
    global proc
    if port_open():
        return "gia attivo (porta 47832 in uso)"
    proc = subprocess.Popen([PYTHONW, PROXY_PY], stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=0x08000000)
    time.sleep(1)
    return "avviato" if proc.poll() is None else "fallito (processo uscito)"

def stop_proxy():
    global proc
    if proc is not None and proc.poll() is None:
        proc.terminate()
        try:
            proc.wait(timeout=5)
        except subprocess.TimeoutExpired:
            proc.kill()
        proc = None
        return "fermato"
    return "gia fermo"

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
            winreg.SetValueEx(k, "StrataProxyTray", 0, winreg.Reg_SZ,
                              f'"{PYTHONW}" "{os.path.abspath(__file__)}"')
        else:
            try:
                winreg.DeleteValue(k, "StrataProxyTray")
            except FileNotFoundError:
                pass

def loaded_model():
    try:
        with urllib.request.urlopen(UPSTREAM + "/api/native", timeout=5) as r:
            d = json.load(r)
        for i in d["instances"]:
            if i["status"] == "ready":
                return i["model"]
    except Exception:
        pass
    return "nessun modello caricato"

class NOTIFYICONDATA(ctypes.Structure):
    _fields_ = [
        ("cbSize", wt.DWORD), ("hWnd", wt.HWND), ("uID", wt.UINT),
        ("uFlags", wt.UINT), ("hIcon", wt.HICON), ("szTip", ctypes.c_wchar * 128),
        ("dwState", wt.DWORD), ("uVersion", wt.UINT),
        ("szInfo", ctypes.c_wchar * 256), ("dwInfoTipVersion", wt.DWORD),
        ("szInfoTitle", ctypes.c_wchar * 64), ("dwInfoTitleVersion", wt.DWORD),
    ]

def set_icon(hwnd, tip):
    data = NOTIFYICONDATA()
    data.cbSize = ctypes.sizeof(NOTIFYICONDATA)
    data.hWnd = hwnd
    data.uID = 1
    data.uFlags = 0x7  # NIF_ICON | NIF_TIP | NIF_MESSAGE
    data.hIcon = user32.LoadImage(0, 32767, 0x3, 32, 32, 0x10)  # IDI_APPLICATION
    data.szTip = tip[:128]
    user32.Shell_NotifyIcon(0x1, ctypes.byref(data))  # NIM_MODIFY

def show_menu(hwnd):
    menu = user32.CreatePopupMenu()
    user32.AppendMenu(menu, 0x400, 1, ctypes.c_wchar_p("Avvia proxy"))
    user32.AppendMenu(menu, 0x400, 2, ctypes.c_wchar_p("Ferma proxy"))
    user32.AppendMenu(menu, 0x800, 0, None)  # separatore
    user32.AppendMenu(menu, 0x400, 3, ctypes.c_wchar_p("Stato"))
    user32.AppendMenu(menu, 0x400, 4, ctypes.c_wchar_p("Autostart al login: " + ("ON" if autostart_enabled() else "OFF")))
    user32.AppendMenu(menu, 0x400, 6, ctypes.c_wchar_p("Configura Studio"))
    user32.AppendMenu(menu, 0x800, 0, None)
    user32.AppendMenu(menu, 0x400, 5, ctypes.c_wchar_p("Esci"))
    user32.EnableMenuItem(menu, 1, 0x2 if is_running() else 0x0)  # MF_DISABLED
    user32.EnableMenuItem(menu, 2, 0x0 if is_running() else 0x2)
    pt = wt.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    user32.SetForegroundWindow(hwnd)
    clicked = user32.TrackPopupMenu(menu, 0x10, pt.x, pt.y, 0, hwnd, None)  # TPM_RIGHTBUTTON
    user32.DestroyMenu(menu)
    if clicked == 1:
        start_proxy()
    elif clicked == 2:
        stop_proxy()
    elif clicked == 3:
        user32.MessageBoxW(0, f"Proxy: {'attivo' if is_running() else 'fermo'}\nModello caricato: {loaded_model()}",
                           "Strata Proxy", 0)
    elif clicked == 4:
        set_autostart(not autostart_enabled())
    elif clicked == 6:
        user32.MessageBoxW(0, ensure_studio_config(), "Strata Proxy", 0)
    elif clicked == 5:
        stop_proxy()
        user32.Shell_NotifyIcon(0x2, ctypes.byref(NOTIFYICONDATA()))  # NIM_DELETE
        user32.PostQuitMessage(0)

WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_int, wt.HWND, wt.UINT, wt.WPARAM, wt.LPARAM)

def wndproc(hwnd, msg, wparam, lparam):
    if msg == WM_TRAYICON and lparam == 0x204:  # WM_RBUTTONUP
        show_menu(hwnd)
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

def ready_models():
    try:
        with urllib.request.urlopen(UPSTREAM + "/api/native", timeout=5) as r:
            d = json.load(r)
        return [m["model"] for m in d["installed"]["models"] if m.get("ready")]
    except Exception:
        return []

def ensure_studio_config():
    models = ready_models()
    if not models:
        return "modelli ready non disponibili"
    db_path = os.path.expanduser(r"~/.unsloth/studio/studio.db")
    if not os.path.exists(db_path):
        return "studio.db non trovato"
    db = sqlite3.connect(db_path)
    row = db.execute("SELECT id, base_url, models_json FROM llm_providers WHERE display_name='StrataApp'").fetchone()
    if row and row[1] == "http://127.0.0.1:47832/v1" and json.loads(row[2]) == models:
        db.close()
        return "gia configurato"
    if row:
        msg = (f"Aggiorno la connessione 'StrataApp' in Unsloth Studio?\n"
               f"Porta: 47832\nModelli: {', '.join(models)}")
        if user32.MessageBoxW(0, msg, "Strata Proxy", 0x4) != 6:  # MB_YESNO -> IDYES=6
            db.close()
            return "aggiornamento rifiutato"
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
    return f"configurato (backup: {os.path.basename(backup)})"

def refresh_tooltip(hwnd):
    while True:
        try:
            set_icon(hwnd, f"Strata proxy - {loaded_model()}"[:128])
        except Exception:
            pass
        time.sleep(5)

def main():
    class WNDCLASSEX(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("style", wt.DWORD), ("lpfnWndProc", ctypes.c_void_p),
                    ("cbClsExtra", wt.DWORD), ("cbWndExtra", wt.DWORD), ("hInstance", wt.HINSTANCE),
                    ("hIcon", wt.HICON), ("hCursor", wt.HCURSOR), ("hbrBackground", wt.HBRUSH),
                    ("lpszMenuName", ctypes.c_wchar_p), ("lpszClassName", ctypes.c_wchar_p)]
    cls = WNDCLASSEX()
    cls.cbSize = ctypes.sizeof(cls)
    cls.lpfnWndProc = ctypes.cast(WNDPROC(wndproc), ctypes.c_void_p)
    cls.hInstance = kernel32.GetCurrentProcessId()
    cls.lpszClassName = "StrataTrayWindow"
    if not user32.RegisterClassExW(ctypes.byref(cls)):
        raise SystemExit("RegisterClassExW fallita")
    hwnd = user32.CreateWindowExW(0, "StrataTrayWindow", "Strata Proxy", 0, 0, 0, 0, 0, 0, 0, cls.hInstance, 0)
    if not hwnd:
        raise SystemExit("CreateWindowExW fallita")
    start_proxy()
    ensure_studio_config()
    set_icon(hwnd, f"Strata proxy - {loaded_model()}"[:128])
    threading.Thread(target=refresh_tooltip, args=(hwnd,), daemon=True).start()
    msg = wt.MSG()
    while user32.GetMessageW(ctypes.byref(msg), 0, 0, 0) > 0:
        user32.TranslateMessage(ctypes.byref(msg))
        user32.DispatchMessageW(ctypes.byref(msg))

if __name__ == "__main__":
    main()
