import hashlib
import io
import json
import zipfile

import pytest

from Core.Gui import Updater as updates
from Core.Gui.Updater import DOWNLOADS, PROGRAM, VERSION, UpdateError, Updater

NEWER = "99.0"


def release(data, version=NEWER, url=DOWNLOADS + "v99/calc.zip", digest=None):
    asset = {"name": "calc.zip", "browser_download_url": url, "digest": digest or f"sha256:{hashlib.sha256(data).hexdigest()}"}
    return json.dumps({"tag_name": f"v{version}", "assets": [asset]}).encode()


@pytest.fixture
def github(monkeypatch):
    packed = io.BytesIO()
    with zipfile.ZipFile(packed, "w") as archive:
        archive.writestr(PROGRAM, b"new program")
    data = packed.getvalue()
    asked = []

    def give(**changes):
        pages = {updates.RELEASES: release(data, **changes)}

        def opened(url, timeout):
            asked.append(url)
            return io.BytesIO(pages.get(url, data))
        monkeypatch.setattr(updates, "urlopen", opened)
        return asked
    return give


@pytest.fixture
def program(tmp_path):
    exe = tmp_path / "My Calculator.exe"
    exe.write_bytes(b"old program")
    return exe


class Child:
    stdin = None

    def wait(self, limit=None):
        return 0


def test_versions_compare_as_numbers():
    assert updates.numbers("v1.10") > updates.numbers("1.9")


def test_it_looks_once_an_hour_and_ignores_its_own_version(github, program):
    asked = github(version=VERSION)
    updater = Updater(program)
    assert updater.News() == {"version": VERSION, "latest": "", "can": True, "failed": False}
    updater.News()
    assert len(asked) == 1


def test_no_internet_is_no_problem(monkeypatch, program):
    def offline(url, timeout):
        raise OSError("offline")
    monkeypatch.setattr(updates, "urlopen", offline)
    assert Updater(program).News()["latest"] == ""


def test_the_new_version_takes_the_old_ones_place(github, program, monkeypatch):
    github()
    updater = Updater(program)
    assert updater.News()["latest"] == NEWER
    updater.Download()
    child = Child()
    monkeypatch.setattr(updater, "_start", lambda: child)
    monkeypatch.setattr(updater, "_answers", lambda *_: True)
    assert updater.HandOver(1) is child
    assert program.read_bytes() == b"new program"
    updater.Clean()
    assert [file.name for file in program.parent.iterdir()] == [program.name]


def test_a_version_that_does_not_start_is_taken_back(github, program, monkeypatch):
    github()
    updater = Updater(program)
    updater.News()
    updater.Download()
    monkeypatch.setattr(updater, "_start", Child)
    monkeypatch.setattr(updater, "_answers", lambda *_: False)
    assert updater.HandOver(1) is None
    assert program.read_bytes() == b"old program" and updater.News()["failed"]


@pytest.mark.parametrize("changes, reason", [
    ({"digest": "sha256:0"}, "doesn't match"),
    ({"url": "https://example.com/calc.zip"}, "isn't on the calculator's GitHub page"),
])
def test_a_wrong_download_is_never_installed(github, program, changes, reason):
    github(**changes)
    updater = Updater(program)
    updater.News()
    with pytest.raises(UpdateError, match=reason):
        updater.Download()
    assert [file.name for file in program.parent.iterdir()] == [program.name]


def test_running_from_the_code_only_tells(github):
    github()
    updater = Updater()
    assert updater.News()["can"] is False
    with pytest.raises(UpdateError):
        updater.Download()
