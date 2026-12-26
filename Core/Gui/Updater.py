from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
import sys
import threading
import time
import zipfile
from pathlib import Path
from urllib.request import urlopen

from Core.errors import CalcError, log

VERSION = "1.6"
RELEASES = "https://api.github.com/repos/Trudedsec/production-calculator/releases/latest"
DOWNLOADS = "https://github.com/Trudedsec/production-calculator/releases/download/"
PROGRAM = "Production Calculator.exe"
TAKE_OVER = "take-over"
CHECK_AGAIN = 3600
LARGEST_DOWNLOAD = 200 * 1024 * 1024
START_LIMIT = 90
LEFTOVERS = (".old", ".new", ".failed")


class UpdateError(CalcError):
    pass


def numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.lstrip("v").split("."))


# INFO: Finds a newer release, downloads it and hands the running calculator over to it.
class Updater:
    def __init__(self, program: Path | None = None):
        self.program = program or (Path(sys.executable) if getattr(sys, "frozen", False) else None)
        self.release: dict | None = None
        self.checked: float | None = None
        self.ready: Path | None = None
        self.failed = ""
        self.lock = threading.Lock()

    def News(self) -> dict:
        with self.lock:
            if self.ready is None and (self.checked is None or time.monotonic() - self.checked > CHECK_AGAIN):
                self.checked = time.monotonic()
                try:
                    self.release = self._newer()
                except (OSError, ValueError, KeyError, TypeError) as error:
                    log.info("Couldn't look for a new version: %s", error)
        latest = self.release["version"] if self.release else ""
        return {"version": VERSION, "latest": latest, "can": self.program is not None, "failed": bool(latest) and self.failed == latest}

    @staticmethod
    def _newer() -> dict | None:
        with urlopen(RELEASES, timeout=10) as reply:
            release = json.load(reply)
        version = release["tag_name"].lstrip("v")
        if numbers(version) <= numbers(VERSION):
            return None
        asset = next((one for one in release["assets"] if one["name"].endswith(".zip")), None)
        if asset is None:
            return None
        return {"version": version, "url": asset["browser_download_url"], "digest": asset.get("digest") or ""}

    # CODE_INTERACT: Saves the new program next to this one, only if it is exactly the file GitHub lists.
    def Download(self) -> None:
        with self.lock:
            if self.program is None or self.release is None:
                raise UpdateError("There is no update to install.")
            if self.ready:
                return
            if not self.release["url"].startswith(DOWNLOADS):
                raise UpdateError("The update isn't on the calculator's GitHub page, so it wasn't downloaded.")
            try:
                with urlopen(self.release["url"], timeout=30) as reply:
                    data = reply.read(LARGEST_DOWNLOAD + 1)
            except OSError as error:
                raise UpdateError(f"Couldn't download the update: {error}.") from error
            if self.release["digest"] != f"sha256:{hashlib.sha256(data).hexdigest()}":
                raise UpdateError("The download doesn't match the file on GitHub, so it wasn't installed.")
            new = self.program.with_name(f"{self.program.name}.{self.release['version']}.new")
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as packed:
                    new.write_bytes(packed.read(PROGRAM))
            except (OSError, KeyError, zipfile.BadZipFile) as error:
                raise UpdateError(f"Couldn't save the update in {self.program.parent}: {error}.") from error
            self.ready = new

    # SPECIAL_CASE: Windows can't overwrite a running program but can rename it; if the new one doesn't start, the old one gets its name back.
    def HandOver(self, port: int) -> subprocess.Popen | None:
        assert self.program and self.ready and self.release
        new, self.ready = self.ready, None
        old = self.program.with_name(f"{self.program.name}.{VERSION}.old")
        child = None
        moved = False
        try:
            old.unlink(missing_ok=True)
            self.program.rename(old)
            moved = True
            new.rename(self.program)
            child = self._start()
            if self._answers(child, port, self.release["version"]):
                return child
            log.error("Version %s didn't start, so version %s goes on.", self.release["version"], VERSION)
        except OSError as error:
            log.error("Couldn't install the update: %s", error)
        self.failed = self.release["version"]
        if child:
            self._end(child)
        if moved:
            if self.program.exists():
                self.program.replace(new.with_suffix(".failed"))
            old.rename(self.program)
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
                except OSError:
                    pass
