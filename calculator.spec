# INFO: Builds the calculator as one Production Calculator.exe for players without Python: pyinstaller calculator.spec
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
exe = EXE(pyz, a.scripts, a.binaries, a.datas, name="Production Calculator", console=True)
