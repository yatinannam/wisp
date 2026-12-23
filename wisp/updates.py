"""Keeps Wisp up to date from GitHub Releases, as Yatin's project Island does.

Asks GitHub for the newest release, downloads its installer, and checks it against the
SHA-256 that GitHub publishes for every file, and against its size, after the download and
again just before it runs. A file that does not match is deleted. The installer runs silently: it asks the running Wisp to quit,
replaces it, and starts it again.

Only github.com/yatinannam/wisp is trusted. For tests, WISP_UPDATES may point at a
server on this computer, and downloads must then come from that same server.
GitHub sees an ordinary download. Nothing about the person or the camera is sent.
"""

import hashlib
import json
import os
import re
import subprocess
import threading
import time
import urllib.request
from contextlib import contextmanager
from ctypes import WinDLL, WinError, get_last_error, wintypes
from pathlib import Path

from wisp.foreground import is_administrator

REPOSITORY = "yatinannam/wisp"
API = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=10"
DOWNLOADS = f"https://github.com/{REPOSITORY}/releases/download/"
INSTALLER = re.compile(r"^wisp-setup-(\d+\.\d+\.\d+)\.exe$")
MOST_BYTES, MOST_LIST_BYTES = 200 * 1024 * 1024, 2 * 1024 * 1024
TIMEOUT_S = 30  # without a single byte
DOWNLOAD_S = 1200  # for the whole file
FIRST_CHECK_S, EVERY_S = 60, 6 * 3600
LOCAL = re.compile(r"^http://(127\.0\.0\.1|localhost)(:\d+)?/")
DETACHED = 0x00000008 | 0x00000200  # the installer must outlive Wisp


def version_of(text):
    found = re.fullmatch(r"v?(\d+)\.(\d+)\.(\d+)", str(text or "").strip())
    return tuple(map(int, found.groups())) if found else None


def newest(releases, current):
    """(version, asset) of the newest installer newer than `current`, or None."""
    best = None
    for release in releases:
        if release.get("draft"):
            continue
        for asset in release.get("assets", ()):
            named = INSTALLER.match(asset.get("name", ""))
            version = version_of(named.group(1)) if named else None
            if version and version > current and (best is None or version > best[0]):
                best = version, asset
    return best


def fetch(url, most=MOST_LIST_BYTES):
    request = urllib.request.Request(url, headers={"User-Agent": "Wisp", "Accept": "application/vnd.github+json"})
    data, give_up_at = bytearray(), time.monotonic() + DOWNLOAD_S
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as answer:
        while piece := answer.read(1 << 20):
            data += piece
            if len(data) > most:
                raise ValueError("GitHub's answer is too large.")
            if time.monotonic() > give_up_at:
                raise OSError("The download took too long.")
    return bytes(data)


_kernel32 = WinDLL("kernel32", use_last_error=True)
_kernel32.CreateFileW.restype = wintypes.HANDLE
_kernel32.CreateFileW.argtypes = [
    wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD, wintypes.LPVOID, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE,
]  # fmt: skip
_kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
READ, SHARE_READING, EXISTING = 0x80000000, 1, 3


@contextmanager
def held(path):
    """While this is open, nobody can change, replace or delete the file."""
    handle = _kernel32.CreateFileW(str(path), READ, SHARE_READING, None, EXISTING, 0, None)
    if handle == wintypes.HANDLE(-1).value:
        raise WinError(get_last_error())
    try:
        yield
    finally:
        _kernel32.CloseHandle(handle)


def start_installer(command):
    subprocess.Popen(command, creationflags=DETACHED, close_fds=True)


class Updater:
    """`status` is idle, checking, current, downloading, ready or error."""

    def __init__(
        self, version, folder, fetch=fetch, start=start_installer, api=None, on_change=lambda: None,
        wanted=lambda: True, administrator=is_administrator,
    ):  # fmt: skip
        self.current = version_of(version)
        self.folder = Path(folder)
        self.api = api if api and LOCAL.match(api) else API
        self._downloads = api.rsplit("/", 1)[0] + "/" if self.api is not API else DOWNLOADS
        self._fetch, self._start, self.on_change, self._wanted = fetch, start, on_change, wanted
        self._administrator = administrator
        self.status, self.version, self.path, self.error = "idle", None, None, None
        self._digest = None  # of the installer that is ready
        self._stopping = threading.Event()
        self._thread = None

    def start(self):
        """Check now and then, on a thread of its own."""
        self._thread = threading.Thread(target=self._run, name="wisp-updates", daemon=True)
        self._thread.start()

    def stop(self):
        self._stopping.set()

    def _run(self):
        wait = FIRST_CHECK_S
        while not self._stopping.wait(wait):
            if self._wanted():
                self.check()
            wait = EVERY_S

    def check(self):
        """Look for a newer version and download it. Also notices when a waiting one was withdrawn."""
        waiting = self.version if self.status == "ready" else None
        if not waiting:
            self._set("checking")
        try:
            found = newest(json.loads(self._fetch(self.api, MOST_LIST_BYTES)), self.current)
            version = ".".join(map(str, found[0])) if found else None
            if waiting and version == waiting and found[1].get("digest") == f"sha256:{self._digest}":
                return
            if waiting:
                self._forget()
            if found is None:
                self._set("current")
                return
            self._download(found[1])
            self.version = version
            self._set("ready")
        except Exception as problem:  # whatever a hotel's Wi-Fi answers, the next check must still come
            if self.status != "ready":
                self._fail(str(problem) or type(problem).__name__)

    def _download(self, asset):
        url, size, digest = asset.get("browser_download_url", ""), asset.get("size", 0), asset.get("digest") or ""
        if not url.startswith(self._downloads):
            raise ValueError("The installer is not from Wisp's own page.")
        if not 0 < size <= MOST_BYTES:
            raise ValueError("The installer's size makes no sense.")
        if not digest.startswith("sha256:"):
            raise ValueError("GitHub gave no SHA-256 for the installer.")
        self._set("downloading")
        data = self._fetch(url, size)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest.removeprefix("sha256:"):
            raise ValueError("The download does not match its published SHA-256, so it was thrown away.")
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / asset["name"]
        unfinished = path.with_suffix(".part")
        unfinished.write_bytes(data)
        unfinished.replace(path)
        self.path, self._digest = path, digest.removeprefix("sha256:")

    def install(self, restart=True, stay_off=False, asked=False):
        """Start the installer. True if it started: the caller should then quit, or the installer will ask it to.

        With `stay_off`, the new Wisp starts without turning the camera on. `asked` means that the
        person chose this update, so it goes ahead even with updates turned off.
        """
        if self.status != "ready" or not (asked or self._wanted()):
            return False
        if self._administrator():
            # The installer would get these rights too, from a file that any program may write to.
            self.error = "Wisp does not update itself while it runs as administrator."
            return False
        how = ["/RESTART=off" if stay_off else "/RESTART"] if restart else []
        try:
            with held(self.path):  # it may have been waiting for days
                if hashlib.sha256(self.path.read_bytes()).hexdigest() == self._digest:
                    self._start([str(self.path), "/S", *how])
                    return True
            problem = "it was changed after the download, so it was thrown away"
        except OSError as error:
            problem = error
        self._forget()
        self._fail(f"The installer did not start: {problem}")
        return False

    def _forget(self):
        """Drop the installer that was waiting."""
        try:
            self.path.unlink(missing_ok=True)
        except OSError:
            pass  # clean() tries again
        self.version = self.path = self._digest = None

    def _fail(self, problem):
        self.error = problem
        self._set("error")

    def clean(self):
        """Remove installers of this version or older, which have been used."""
        for file in self.folder.glob("wisp-setup-*.exe") if self.folder.is_dir() else ():
            named = INSTALLER.match(file.name)
            if named and version_of(named.group(1)) <= self.current:
                file.unlink(missing_ok=True)

    def _set(self, status):
        self.status = status
        self.on_change()


def default_folder():
    """Not TEMP: other programs on some computers can write there."""
    return Path(os.environ.get("LOCALAPPDATA", Path.home())) / "Wisp" / "updates"
