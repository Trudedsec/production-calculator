import hashlib
import io
import json
import re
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
    news = updater.News()
    assert (news["version"], news["latest"], news["newest"], news["can"], news["failed"]) == (VERSION, "", VERSION, True, False)
    assert news["phase"] == "current" and news["checked"]
    updater.News()
    updater.News(now=True)
    assert len(asked) == 1
    updater.checked -= updates.ASK_AGAIN + 1
    updater.News()
    assert len(asked) == 1
    updater.News(now=True)
    assert len(asked) == 2


def test_the_panels_hourly_question_always_gets_a_fresh_answer():
    assert updates.CHECK_AGAIN < 3600


def test_the_release_notes_become_a_plain_list():
    notes = "Intro.\r\n\r\n**New in this version**\r\n- **Bigger.** See [the guide](https://x.y) or `mod.py`.\r\n- Faster.\r\n\r\n**Good to know**\r\n- Not this."
    assert updates.whats_new(notes) == ["Bigger. See the guide or mod.py.", "Faster."]
    assert updates.whats_new("") == []


def test_the_window_says_what_an_update_does(github, program, caplog):
    github()
    updater = Updater(program)
    with caplog.at_level("INFO", logger="calculator"):
        updater.News()
        updater.Download()
    said = "\n".join(caplog.messages)
    for part in ("Asking GitHub", f"Version {NEWER} is out", "Downloading https://github.com/", "It matches: sha256:", "Unpacked it as"):
        assert part in said
    status = updater.Status()
    assert status["phase"] == "ready" and status["got"] > 0


def test_no_internet_is_no_problem(monkeypatch, program):
    def offline(url, timeout):
        raise OSError("offline")
    monkeypatch.setattr(updates, "urlopen", offline)
    news = Updater(program).News()
    assert news["latest"] == "" and news["phase"] == "offline" and "internet" in news["error"]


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
    assert updater.Status()["phase"] == "failed" and re.search(reason, updater.Status()["error"])
    assert [file.name for file in program.parent.iterdir()] == [program.name]


def test_running_from_the_code_only_tells(github):
    github()
    updater = Updater()
    assert updater.News()["can"] is False
    with pytest.raises(UpdateError):
        updater.Download()
