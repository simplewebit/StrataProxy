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

Unsloth Studio needed a local proxy on port 47832 to reach the Strata host. When the proxy was started as a separate process, it ended on its own and Studio kept pointing to 47832 while nothing was listening there. The result was the error "Failed to list models from custom" and a Studio that could not see the models. Starting and stopping the proxy by hand, with a command window open, was fragile: every restart risked leaving Studio in a broken state, with no single backup and no way to bring the window back once it was minimized to the tray.

## How it was solved

StrataProxy hosts the proxy inside the app itself, in a thread, with no command window. The app shows the proxy state, the loaded model and the loadable models, and it starts and stops the proxy from buttons. Configure Unsloth updates Studio to the StrataApp connection on port 47832 (in a thread, with a progress spinner while it runs), and keeps one backup of `studio.db` as `studio.db.bak.sqlite` plus a snapshot of the original settings. Restore Unsloth brings back the original Studio settings from the snapshot. The X and minimize buttons hide the window in the tray instead of closing it; the tray menu has Show and Quit. A second launch brings the window back to the foreground instead of opening a duplicate.

## What it does

- Hosts `proxy_strata.py` on port 47832 inside the app, without a command window.
- Shows proxy state, loaded model and loadable models.
- Start and Stop proxy buttons; Configure Unsloth updates Studio (in a thread, with a progress spinner); Restore Unsloth restores the original Studio settings from the snapshot.
- Configure shows "Unsloth configured" when Studio is already configured.
- X and minimize hide the window in the tray; tray menu Show and Quit.
- Second launch brings the window to the foreground instead of opening a duplicate.
- Keeps one backup of `studio.db` (`studio.db.bak.sqlite`).
- English and Italian interface, selected from the system locale (override with `STRATAPROXY_LANG` or `--lang`).

## Highlights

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
