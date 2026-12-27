# INFO: Builds the calculator as one Production Calculator.exe for players without Python: pyinstaller calculator.spec
import re

from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo, StringFileInfo, StringStruct, StringTable, VarFileInfo, VarStruct, VSVersionInfo,
)

version = re.search(r'^VERSION = "([\d.]+)"', open("Core/Gui/Updater.py", encoding="utf-8").read(), re.M)[1]
numbers = tuple((*map(int, version.split(".")), 0, 0, 0)[:4])
# INFO: What Windows shows under Properties, Details.
details = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        StringFileInfo([StringTable("040904B0", [
            StringStruct("FileDescription", "Production Calculator for Incremental Factory"),
            StringStruct("FileVersion", version),
            StringStruct("ProductName", "Production Calculator"),
            StringStruct("ProductVersion", version),
        ])]),
        VarFileInfo([VarStruct("Translation", [1033, 1200])]),
    ],
)
a = Analysis(
    ["mod.py"],
    datas=[
        ("Core/Gui/mod.js", "Core/Gui"),
        ("Core/Gui/shared.html", "Core/Gui"),
        ("Core/Gui/tree.html", "Core/Gui"),
        ("Core/Gui/reach.html", "Core/Gui"),
        ("Core/Gui/analyze.html", "Core/Gui"),
        ("Core/Resources/Upgrades.json", "Core/Resources"),
    ],
    excludes=["kivy", "pyarrow", "matplotlib", "tkinter", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="Production Calculator", console=True, version=details)
