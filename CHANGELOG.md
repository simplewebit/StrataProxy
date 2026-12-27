# Changelog

## 1.0

- First public release.
- GUI for the Strata proxy, in a thread inside the app, no command window.
- Automatic port: detects the current Strata port (`shell-prefs.json` + `/api/native`) and uses the same port with the last digit increased by one (default 47831 → 47832).
- Start/Stop proxy, Configure Unsloth (thread + spinner) and Restore Unsloth from the snapshot.
- One backup of `studio.db` (`studio.db.bak.sqlite`).
- Tray icon: X and minimize hide the window, tray menu Show and Quit; second launch brings the window forward.
- English and Italian interface.
- Downloadable EXE in the release.
- Source in the repository.
