"""Keeps Wisp up to date from GitHub Releases, as Yatin's project Island does.

Asks GitHub for the newest release, downloads its installer, and checks it against the
SHA-256 that GitHub publishes for every file, and against its size. A file that does
not match is deleted. The installer runs silently: it asks the running Wisp to quit,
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
import urllib.request
from pathlib import Path

REPOSITORY = "yatinannam/wisp"
API = f"https://api.github.com/repos/{REPOSITORY}/releases?per_page=10"
DOWNLOADS = f"https://github.com/{REPOSITORY}/releases/download/"
INSTALLER = re.compile(r"^wisp-setup-(\d+\.\d+\.\d+)\.exe$")
MOST_BYTES = 400 * 1024 * 1024
TIMEOUT_S = 30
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


def fetch(url):
    request = urllib.request.Request(url, headers={"User-Agent": "Wisp", "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_S) as answer:
        return answer.read(MOST_BYTES + 1)


def start_installer(command):
    subprocess.Popen(command, creationflags=DETACHED, close_fds=True)


class Updater:
    """`status` is idle, checking, current, downloading, ready or error."""

    def __init__(
        self, version, folder, fetch=fetch, start=start_installer, api=None, on_change=lambda: None, wanted=lambda: True
    ):  # fmt: skip
        self.current = version_of(version)
        self.folder = Path(folder)
        self.api = api if api and LOCAL.match(api) else API
        self._downloads = api.rsplit("/", 1)[0] + "/" if self.api is not API else DOWNLOADS
        self._fetch, self._start, self.on_change, self._wanted = fetch, start, on_change, wanted
        self.status, self.version, self.path, self.error = "idle", None, None, None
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
            if self.status != "ready" and self._wanted():
                self.check()
            wait = EVERY_S

    def check(self):
        self._set("checking")
        try:
            found = newest(json.loads(self._fetch(self.api)), self.current)
            if found is None:
                self._set("current")
                return
            version, asset = found
            self._download(asset)
            self.version = ".".join(map(str, version))
            self._set("ready")
        except (OSError, ValueError, KeyError, TypeError) as problem:
            self.error = str(problem) or type(problem).__name__
            self._set("error")

    def _download(self, asset):
        url, size, digest = asset.get("browser_download_url", ""), asset.get("size", 0), asset.get("digest") or ""
        if not url.startswith(self._downloads):
            raise ValueError("The installer is not from Wisp's own page.")
        if not 0 < size <= MOST_BYTES:
            raise ValueError("The installer's size makes no sense.")
        if not digest.startswith("sha256:"):
            raise ValueError("GitHub gave no SHA-256 for the installer.")
        self._set("downloading")
        data = self._fetch(url)
        if len(data) != size or hashlib.sha256(data).hexdigest() != digest.removeprefix("sha256:"):
            raise ValueError("The download does not match its published SHA-256, so it was thrown away.")
        self.folder.mkdir(parents=True, exist_ok=True)
        path = self.folder / asset["name"]
        unfinished = path.with_suffix(".part")
        unfinished.write_bytes(data)
        unfinished.replace(path)
        self.path = path

    def install(self, restart=True):
        """Start the installer. True if it started: the caller should then quit, or the installer will ask it to."""
        if self.status != "ready":
            return False
        try:
            self._start([str(self.path), "/S", *(["/RESTART"] if restart else [])])
        except OSError as problem:
            self.error = f"The installer did not start: {problem}"
            self._set("error")
            return False
        return True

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
    return Path(os.environ.get("TEMP", Path.home())) / "Wisp updates"
