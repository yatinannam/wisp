import hashlib
import json

import pytest

from wisp.updates import DOWNLOADS, Updater, newest, version_of


def release(tag, *names, prerelease=True, draft=False, base=DOWNLOADS, data=b"installer"):
    assets = [
        {"name": n, "size": len(data), "digest": "sha256:" + hashlib.sha256(data).hexdigest(),
         "browser_download_url": f"{base}{tag}/{n}"}
        for n in names
    ]  # fmt: skip
    return {"tag_name": tag, "prerelease": prerelease, "draft": draft, "assets": assets}


@pytest.mark.parametrize(("text", "version"), [("v0.2.0", (0, 2, 0)), ("1.10.3", (1, 10, 3)), ("v1.2", None), ("", None), (None, None)])
def test_versions_are_read(text, version):
    assert version_of(text) == version


def test_the_newest_installer_wins_and_drafts_are_skipped():
    releases = [
        release("v0.3.0", "wisp-setup-0.3.0.exe", draft=True),
        release("v0.2.0", "wisp-setup-0.2.0.exe", "notes.txt"),
        release("v0.10.0", "wisp-setup-0.10.0.exe"),
        release("v0.1.0", "wisp-setup-0.1.0.exe"),
    ]
    found = newest(releases, (0, 1, 0))
    assert found[0] == (0, 10, 0) and found[1]["name"] == "wisp-setup-0.10.0.exe"
    assert newest(releases, (0, 10, 0)) is None
    assert newest([release("v0.5.0", "other.exe")], (0, 1, 0)) is None


class Server:
    """Stands in for GitHub."""

    def __init__(self, releases, data=b"installer"):
        self.releases, self.data, self.asked = releases, data, []

    def fetch(self, url):
        self.asked.append(url)
        if "api" in url or url.startswith("http://127.0.0.1:9/releases"):
            return json.dumps(self.releases).encode()
        return self.data


def updater(tmp_path, server, version="0.1.0", **more):
    return Updater(version, tmp_path, fetch=server.fetch, **more)


def test_a_newer_version_is_downloaded_checked_and_ready(tmp_path):
    made = updater(tmp_path, Server([release("v0.2.0", "wisp-setup-0.2.0.exe")]))
    made.check()
    assert made.status == "ready" and made.version == "0.2.0"
    assert made.path.read_bytes() == b"installer"


def test_nothing_happens_when_wisp_is_up_to_date(tmp_path):
    made = updater(tmp_path, Server([release("v0.1.0", "wisp-setup-0.1.0.exe")]))
    made.check()
    assert made.status == "current"
    assert list(tmp_path.iterdir()) == []


def test_a_file_that_does_not_match_its_checksum_is_deleted(tmp_path):
    server = Server([release("v0.2.0", "wisp-setup-0.2.0.exe")], data=b"tampered!")
    made = updater(tmp_path, server)
    made.check()
    assert made.status == "error" and "SHA-256" in made.error
    assert list(tmp_path.iterdir()) == []


@pytest.mark.parametrize(
    "bad",
    [
        {"browser_download_url": "https://evil.example/wisp-setup-0.2.0.exe"},
        {"digest": None},
        {"size": 0},
        {"size": 10**10},
    ],
)
def test_suspicious_releases_are_refused(tmp_path, bad):
    found = release("v0.2.0", "wisp-setup-0.2.0.exe")
    found["assets"][0].update(bad)
    made = updater(tmp_path, Server([found]))
    made.check()
    assert made.status == "error"
    assert list(tmp_path.iterdir()) == []


def test_no_internet_is_not_a_drama(tmp_path):
    def offline(url):
        raise OSError("no connection")

    made = Updater("0.1.0", tmp_path, fetch=offline)
    made.check()
    assert made.status == "error" and "connection" in made.error


def test_a_local_test_server_is_only_trusted_on_this_computer(tmp_path):
    local = "http://127.0.0.1:9/releases"
    server = Server([release("v0.2.0", "wisp-setup-0.2.0.exe", base="http://127.0.0.1:9/download/")])
    made = updater(tmp_path, server, api=local)
    made.check()
    assert made.status == "ready"
    elsewhere = updater(tmp_path, Server([]), api="https://example.com/releases")
    assert elsewhere.api.startswith("https://api.github.com/")


def test_old_installers_are_cleaned_up(tmp_path):
    for name in ("wisp-setup-0.1.0.exe", "wisp-setup-0.2.0.exe", "wisp-setup-0.3.0.exe", "other.txt"):
        (tmp_path / name).write_bytes(b"x")
    Updater("0.2.0", tmp_path, fetch=None).clean()
    assert sorted(p.name for p in tmp_path.iterdir()) == ["other.txt", "wisp-setup-0.3.0.exe"]


def test_installing_starts_the_installer_quietly(tmp_path, monkeypatch):
    started = []
    made = updater(tmp_path, Server([release("v0.2.0", "wisp-setup-0.2.0.exe")]), start=lambda command: started.append(command))
    assert not made.install()  # nothing ready yet
    made.check()
    assert made.install(restart=True)
    assert started == [[str(made.path), "/S", "/RESTART"]]
    made.install(restart=False)
    assert started[-1] == [str(made.path), "/S"]


def test_a_blocked_installer_is_reported(tmp_path):
    def blocked(command):
        raise OSError("blocked by antivirus")

    made = updater(tmp_path, Server([release("v0.2.0", "wisp-setup-0.2.0.exe")]), start=blocked)
    made.check()
    assert not made.install()
    assert made.status == "error" and "antivirus" in made.error
