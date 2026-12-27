from __future__ import annotations

import hashlib
import io
import json
import os
import re
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path
from urllib.request import urlopen

from Core.errors import CalcError
from Core.errors import log as main_log

VERSION = "1.7"
GAME_VERSION = "9.0.1"
RELEASES = "https://api.github.com/repos/Trudedsec/production-calculator/releases/latest"
DOWNLOADS = "https://github.com/Trudedsec/production-calculator/releases/download/"
PAGE = "https://github.com/Trudedsec/production-calculator/releases"
PROGRAM = "Production Calculator.exe"
TAKE_OVER = "take-over"
# SPECIAL_CASE: A little under the hour the panel waits between questions, so every question gets a fresh answer.
CHECK_AGAIN = 3500
ASK_AGAIN = 10
PIECE = 256 * 1024
LARGEST_DOWNLOAD = 200 * 1024 * 1024
START_LIMIT = 90
LEFTOVERS = (".old", ".new", ".failed")
MEGABYTE = 1024 * 1024

log = main_log.getChild("update")


class UpdateError(CalcError):
    pass


def numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.lstrip("v").split("."))


# INFO: The list under "New in this version" of the release notes, as plain text.
def whats_new(notes: str) -> list[str]:
    found: list[str] = []
    for line in notes.replace("\r", "").split("\n"):
        if line.startswith("- "):
            found.append(re.sub(r"\[([^]]*)\]\([^)]*\)", r"\1", line[2:]).replace("**", "").replace("`", ""))
        elif found and line.strip():
            break
    return found


# INFO: Finds a newer release, downloads it and hands the running calculator over to it.
class Updater:
    def __init__(self, program: Path | None = None):
        self.program = program or (Path(sys.executable) if getattr(sys, "frozen", False) else None)
        self.release: dict | None = None
        self.checked: float | None = None
        self.ready: Path | None = None
        self.failed = ""
        self.lock = threading.Lock()
        self.phase = ""
        self.error = ""
        self.got = self.size = 0
        self.looked: float | None = None
        self.newest = ""
        self.notes: list[str] = []

    # INFO: Looks on GitHub at most once an hour, or right away when the player asks.
    def News(self, now: bool = False) -> dict:
        with self.lock:
            wait = ASK_AGAIN if now else CHECK_AGAIN
            if self.ready is None and (self.checked is None or time.monotonic() - self.checked > wait):
                self.checked = time.monotonic()
                self._look()
        return self.Status()

    # INFO: What the updater is doing right now; it never waits, so the panel can follow a download.
    def Status(self) -> dict:
        latest = self.release["version"] if self.release else ""
        return {
            "version": VERSION, "latest": latest, "can": self.program is not None, "failed": bool(latest) and self.failed == latest,
            "phase": self.phase, "error": self.error, "got": self.got, "size": self.size, "checked": self.looked,
            "newest": self.newest, "notes": self.notes, "page": PAGE,
        }

    def _look(self) -> None:
        self.phase, self.error = "checking", ""
        log.info("Asking GitHub for the newest version. You have %s.", VERSION)
        try:
            self.release = self._newer()
        except (OSError, ValueError, KeyError, TypeError) as error:
            self.phase, self.error = "offline", "Couldn't reach GitHub. Check your internet connection."
            log.warning("Couldn't look for a new version: %s", error)
            return
        self.looked = time.time()
        if self.release is None:
            self.phase = "current"
            log.info("Version %s is the newest. Nothing to install.", VERSION)
            return
        self.phase = "available"
        log.info("Version %s is out (%.1f MB).", self.release["version"], self.release["size"] / MEGABYTE)
        for line in self.notes:
            log.info("  New: %s", line)
        if self.program is None:
            log.info("This calculator runs from its code, so it can't install it. Use git pull, then start mod.py again.")

    def _newer(self) -> dict | None:
        with urlopen(RELEASES, timeout=10) as reply:
            release = json.load(reply)
        version = release["tag_name"].lstrip("v")
        self.newest, self.notes = version, whats_new(release.get("body") or "")
        if numbers(version) <= numbers(VERSION):
            return None
        asset = next((one for one in release["assets"] if one["name"].endswith(".zip")), None)
        if asset is None:
            return None
        return {
            "version": version, "url": asset["browser_download_url"], "digest": asset.get("digest") or "",
            "size": asset.get("size") or 0,
        }

    # CODE_INTERACT: Saves the new program next to this one, only if it is exactly the file GitHub lists.
    def Download(self) -> None:
        with self.lock:
            if self.program is None or self.release is None:
                raise UpdateError("There is no update to install.")
            if self.ready:
                return
            try:
                self._download(self.program, self.release)
            except UpdateError as error:
                self.phase, self.error = "failed", str(error)
                log.error("%s", error)
                raise

    def _download(self, program: Path, release: dict) -> None:
        if not release["url"].startswith(DOWNLOADS):
            raise UpdateError("The update isn't on the calculator's GitHub page, so it wasn't downloaded.")
        self.phase, self.error, self.got, self.size = "downloading", "", 0, release["size"]
        log.info("Downloading %s", release["url"])
        data = bytearray()
        told = 0
        try:
            with urlopen(release["url"], timeout=30) as reply:
                while piece := reply.read(PIECE):
                    data += piece
                    self.got = len(data)
                    if self.got > LARGEST_DOWNLOAD:
                        raise UpdateError("The download is far too big, so it was stopped.")
                    if self.size and self.got * 4 // self.size > told:
                        told = self.got * 4 // self.size
                        log.info("  %d%%  %.1f of %.1f MB", told * 25, self.got / MEGABYTE, self.size / MEGABYTE)
        except OSError as error:
            raise UpdateError(f"Couldn't download the update: {error}.") from error

        self.phase = "verifying"
        found = f"sha256:{hashlib.sha256(data).hexdigest()}"
        log.info("Checking the download against GitHub's fingerprint of it.")
        if release["digest"] != found:
            raise UpdateError("The download doesn't match the file on GitHub, so it wasn't installed.")
        log.info("  It matches: %s", found)
        new = program.with_name(f"{program.name}.{release['version']}.new")
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as packed:
                new.write_bytes(packed.read(PROGRAM))
        except (OSError, KeyError, zipfile.BadZipFile) as error:
            raise UpdateError(f"Couldn't save the update in {program.parent}: {error}.") from error
        log.info("Unpacked it as %s", new)
        self.ready, self.phase = new, "ready"

    # SPECIAL_CASE: Windows can't overwrite a running program but can rename it; if the new one doesn't start, the old one gets its name back.
    def HandOver(self, port: int) -> subprocess.Popen | None:
        assert self.program and self.ready and self.release
        new, self.ready = self.ready, None
        old = self.program.with_name(f"{self.program.name}.{VERSION}.old")
        child = None
        moved = False
        self.phase = "installing"
        log.info("Installing version %s.", self.release["version"])
        try:
            old.unlink(missing_ok=True)
            self.program.rename(old)
            moved = True
            new.rename(self.program)
            log.info("  %s is now version %s. Version %s waits as %s.", self.program.name, self.release["version"], VERSION, old.name)
            log.info("Starting version %s.", self.release["version"])
            child = self._start()
            if self._answers(child, port, self.release["version"]):
                log.info("Version %s answers and does the work from here. The game kept running.", self.release["version"])
                return child
            log.error("Version %s didn't start.", self.release["version"])
        except OSError as error:
            log.error("Couldn't install the update: %s", error)
        self.failed = self.release["version"]
        if child:
            self._end(child)
        if moved:
            if self.program.exists():
                self.program.replace(new.with_suffix(".failed"))
            old.rename(self.program)
        self.phase, self.error = "failed", f"Version {self.failed} didn't start here, so you still have version {VERSION}."
        log.warning("Version %s is back in place and goes on.", VERSION)
        return None

    def _start(self) -> subprocess.Popen:
        return subprocess.Popen([str(self.program), TAKE_OVER], stdin=subprocess.PIPE, env={**os.environ, "PYINSTALLER_RESET_ENVIRONMENT": "1"})

    @staticmethod
    def _answers(child: subprocess.Popen, port: int, version: str) -> bool:
        until = time.monotonic() + START_LIMIT
        while time.monotonic() < until and child.poll() is None:
            try:
                with urlopen(f"http://127.0.0.1:{port}/version", timeout=2) as reply:
                    return json.load(reply)["version"] == version
            except (OSError, ValueError):
                time.sleep(0.3)
        return False

    @staticmethod
    def _end(child: subprocess.Popen) -> None:
        if child.stdin:
            child.stdin.close()
        try:
            child.wait(10)
        except subprocess.TimeoutExpired:
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(child.pid)], capture_output=True)

    # INFO: Deletes what earlier updates left behind; a file still in use stays for next time.
    def Clean(self) -> None:
        if self.program is None:
            return
        for file in self.program.parent.iterdir():
            if file.name.startswith(f"{self.program.name}.") and file.suffix in LEFTOVERS:
                try:
                    file.unlink()
                    log.info("Removed %s, left over from an earlier update.", file.name)
                except OSError:
                    pass
