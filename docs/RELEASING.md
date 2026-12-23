# Releasing Wisp

Like Yatin's project Island: an installer on GitHub Releases that anyone can run.

## What people get

`wisp-setup-<version>.exe` installs for the current user, without administrator rights, into `%LOCALAPPDATA%\Programs\Wisp`. It adds a Start menu entry and an uninstaller. Running a newer one updates Wisp and keeps the settings in `%APPDATA%\Wisp`.

The folder has two programs. `Wisp.exe` is the app. `wisp-console.exe` is the same program with a console, for `--doctor` and the lessons.

## Updates

`wisp/updates.py` looks at the newest releases on GitHub a minute after Wisp starts and then every 6 hours, pre-releases included. It downloads an installer named `wisp-setup-<version>.exe` that is newer than the running version, and checks its size and the SHA-256 that GitHub publishes for every file. The installer waits in `%LOCALAPPDATA%\Wisp\updates` and is checked again before it runs. It installs with `/S /RESTART`, or `/S /RESTART=off` if Wisp was turned off, once nobody has used Wisp for 10 minutes, on quitting, or from the tray menu. The installer asks the running Wisp to quit and starts the new one with `--hidden --updated`.

The installer unpacks the new version next to the old one, and only then swaps the folders. If anything fails, the old version stays and is started again.

So a release only needs an installer with exactly that name. Version 0.1.0 has no updater, so its users have to install a newer version once by hand.

For tests, `WISP_UPDATES` can point the installed app at a server on the same computer, such as `http://127.0.0.1:8765/releases`. Any other address is ignored.

## Steps

1. Set the version in `pyproject.toml` and `wisp/__init__.py`, then run `uv lock`.
2. Run the tests.
3. Run `packaging\test_installer.ps1`. It installs, updates, breaks and removes a stand-in under another name, so an installed Wisp is not touched.
4. Run `packaging\build.ps1`. It stops if the installed packages differ from `uv.lock`. Then it builds the app, collects the licences, makes the installer and prints its SHA-256. It needs [NSIS 3](https://nsis.sourceforge.io), which is also found in the cache of electron-builder.
5. Install it, start it, run `wisp-console.exe --doctor` from the installed folder, and uninstall it again.
6. Merge into `main`, then create the release `v<version>` with the installer. Put the SHA-256 in the notes. Mark it as a pre-release until the final tuning round is done.

## Known limits

- The installer is not signed, so SmartScreen warns about it, and Smart App Control blocks it. The README explains this.
- It has not been tried on a computer without developer tools.
