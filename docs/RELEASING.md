# Releasing Wisp

Like Yatin's project Island: an installer on GitHub Releases that anyone can run.

## What people get

`wisp-setup-<version>.exe` installs for the current user, without administrator rights, into `%LOCALAPPDATA%\Programs\Wisp`. It adds a Start menu entry and an uninstaller. Running a newer one updates Wisp and keeps the settings in `%APPDATA%\Wisp`.

The folder has two programs. `Wisp.exe` is the app. `wisp-console.exe` is the same program with a console, for `--doctor` and the lessons.

## Steps

1. Set the version in `pyproject.toml` and `wisp/__init__.py`.
2. Run the tests.
3. Run `packaging\build.ps1`. It builds the app, collects the licences, makes the installer and prints its SHA-256. It needs [NSIS 3](https://nsis.sourceforge.io), which is also found in the cache of electron-builder.
4. Install it, start it, run `wisp-console.exe --doctor` from the installed folder, and uninstall it again.
5. Merge into `main`, then create the release `v<version>` with the installer. Put the SHA-256 in the notes. Mark it as a pre-release until the final tuning round is done.

## Known limits

- The installer is not signed, so SmartScreen warns about it, and Smart App Control blocks it. The README explains this.
- There are no automatic updates yet.
- It has not been tried on a computer without developer tools.
