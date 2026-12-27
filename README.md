# StrataProxy

<p align="center">
  <img src="strata-proxy.png" alt="StrataProxy" height="72" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Windows-10%2B-3ddc84" alt="Windows 10+" />
  <img src="https://img.shields.io/badge/build-Python%20%2B%20PyInstaller-f9d423" alt="Python + PyInstaller" />
  <a href="https://github.com/simplewebit/StrataProxy/releases/latest"><img src="https://img.shields.io/badge/download-EXE-4ea72e" alt="Download EXE" /></a>
</p>

<p align="center">
  <strong>Strata Proxy app for Unsloth Studio.</strong>
</p>

---

**Not an official Unsloth app.** This is a desktop app by [SimpleWeb](https://www.simpleweb.it) that hosts a proxy for Unsloth Studio.

## What it does

- Hosts `proxy_strata.py` on port 47832 in a thread, without a command window.
- CustomTkinter GUI with log, model list and start/stop controls.
- On proxy stop, restores the original Unsloth settings (snapshot JSON).
- Tray icon: minimize to tray, single instance (a second launch brings the window to the foreground).
- Backup of Unsloth `studio.db` kept as a single `studio.db.bak.sqlite`.

## Install

1. Grab the latest EXE from the [releases page](https://github.com/simplewebit/StrataProxy/releases/latest).
2. Run `StrataProxy.exe`.

## Build from source

```bash
python -m venv .venv
.venv\Scripts\pip install PyInstaller customtkinter pystray pillow
.venv\Scripts\python -m PyInstaller --noconfirm --clean StrataProxy.spec
```

The built EXE is written to `dist/StrataProxy.exe`.

## Credits

Developed by **Mattia Di Giuseppe** — [mattia.digiuseppe@simpleweb.it](mailto:mattia.digiuseppe@simpleweb.it) · [simpleweb.it](https://www.simpleweb.it)

Based on [Unsloth Studio](https://github.com/unslothai). Not an official Unsloth app.
