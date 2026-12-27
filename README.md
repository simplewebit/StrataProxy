# StrataProxy

<p align="center">
  <img src="simpleweb_logo.png" alt="SimpleWeb" height="72" /> &nbsp;·&nbsp; <img src="strata-proxy.png" alt="StrataProxy" height="72" />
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

**Not an official Unsloth app.** There is no affiliation with Unsloth, Unsloth AI or Unsloth Studio. StrataProxy is an independent desktop app by SimpleWeb that works alongside Unsloth Studio.

## The problem

Choosing a different model in Strata meant doing it by hand: unload and load the model on the Strata host, then refresh and save the provider in Unsloth Studio. The Studio model dropdown shows the saved `models_json`, not the live list, and picking a model in the dropdown does not load it. So a model that was ready on the host stayed invisible in Studio until the provider was refreshed by hand.

## How it was solved

StrataProxy hosts the proxy inside the app itself, in a thread, with no command window. The port is automatic: the app detects the current Strata port (from `shell-prefs.json`, verified with `/api/native`), and the proxy uses the same port with the last digit increased by one (default 47831 → 47832). The app shows the proxy state, the loaded model and the loadable models, and it starts and stops the proxy from buttons. Configure Unsloth writes the ready models into the Studio provider (`models_json` and `available_models_json`, base URL `http://127.0.0.1:<proxy port>/v1`), in a thread with a progress spinner, so the loadable models appear in the Studio dropdown; it keeps one backup of `studio.db` as `studio.db.bak.sqlite` plus a snapshot of the original settings. Restore Unsloth brings back the original Studio settings from the snapshot. The X and minimize buttons hide the window in the tray instead of closing it; the tray menu has Show and Quit. A second launch brings the window back to the foreground instead of opening a duplicate.

## What it does

- Hosts `proxy_strata.py` inside the app, without a command window, on the automatic proxy port (Strata port +1, default 47832).
- Shows proxy state, loaded model and loadable models.
- Start and Stop proxy buttons; Configure Unsloth updates Studio (in a thread, with a progress spinner); Restore Unsloth restores the original Studio settings from the snapshot.
- Configure shows "Unsloth configured" when Studio is already configured.
- X and minimize hide the window in the tray; tray menu Show and Quit.
- Second launch brings the window to the foreground instead of opening a duplicate.
- Keeps one backup of `studio.db` (`studio.db.bak.sqlite`).
- English and Italian interface, selected from the system locale (override with `STRATAPROXY_LANG` or `--lang`).

## Highlights

- **Automatic port** — detects the current Strata port (`shell-prefs.json` + `/api/native`) and uses the same port with the last digit increased by one (default 47831 → 47832).
- **No command window** — the proxy runs in a thread inside the app.
- **Safe restore** — Restore Unsloth brings back the original Studio settings from the snapshot.
- **Single backup** — only the last `studio.db.bak.sqlite` is kept.
- **Tray and single instance** — X and minimize hide in the tray, second launch brings the window forward.
- **Bilingual** — English and Italian.
- **Downloadable EXE** — `StrataProxy.exe` in the release, source in the repository.

## Screenshots (English version)

<p align="center">
  <img src="screen_en.png" alt="StrataProxy English - stopped" width="400" />
</p>

<p align="center">
  <img src="screen_en2.png" alt="StrataProxy English - proxy active" width="400" />
</p>

<p align="center">
  <img src="screen_en3.png" alt="StrataProxy English - restore" width="400" />
</p>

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

Based on [Unsloth Studio](https://github.com/unslothai). **Not an official Unsloth app — no affiliation with Unsloth.**
