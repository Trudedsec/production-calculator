# Production Calculator for Incremental Factory

A strategy guide for [Incremental Factory](https://store.steampowered.com/app/2449430/), not the answer.

Pick a product and how many you want per tick. The calculator plans four factories for it, runs each one tick by tick the way the game does, and shows you the numbers. You choose which one to build.

| Plan | Saves on |
|---|---|
| **Fewest parcels** | space |
| **Least power** | energy |
| **Least raw** | ore and other raw materials |
| **Least build cost** | what the buildings, beacons and parcels cost. It may make up to 5% more or less than you asked, if that is cheaper to build |

Made for game version **9.0.1**: Factory Empire, Infinite, and the upcoming Custom mode.

## What you get

Every plan covers each parcel, maker, beacon, hub and link, for anything from gears to science packs and drones. Each plan card shows what it makes per tick twice: by the math, and in the simulation.

The plans open as one page with four tabs:

| Tab | Shows |
|---|---|
| **Tree list** | What each item needs, down to the raw materials, with parcels, power and how busy each one is. Tick off what you've built. |
| **Items** | Every item once with its total per tick, sortable, and saved as CSV if you like. |
| **Build cost** | Everything to build, and the whole bill of materials. |
| **Network** | A map of the factory with how much goes along each line. Click an item to see every parcel, node and link that moves it, and anything that's wrong. |

The same page runs **inside the game** as a panel. There it reads your save, so it knows your mode and research, and marks the products you can't make yet with the research they need. It follows the game's light or dark theme and the colour of the mode you're playing.

## Just playing?

Download **Production Calculator.exe** from the [latest release](https://github.com/Trudedsec/production-calculator/releases/latest) and follow [INSTALL.md](INSTALL.md). It needs nothing but the game: you add one line to the game's Launch Options in Steam, and the calculator starts and stops with the game.

## Setup

To run it from the code you need Windows, Python 3.13 and Incremental Factory installed through Steam.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## In the game

```powershell
.venv\Scripts\python.exe mod.py
```

This adds the mod to the game and starts the calculator. Keep that window open, start the game from Steam, then click **Calculator** or press **Alt+C**.

**Settings** remembers your mode, whether to use your save's research, the theme, the default amount and spare room, which beacons, parcels and links may be used, and the hotkey and button position.

The panel reads the last autosave, so it can be a few minutes behind. Press **Sync** to read it again.

To take the mod out:

```powershell
.venv\Scripts\python.exe mod.py remove
```

To start it with the game instead, put this in the game's Launch Options in Steam, with your own folder:

```
"E:\Production Calculator\.venv\Scripts\python.exe" "E:\Production Calculator\mod.py" %command%
```

The mod changes one line in the game's `index.html` and keeps the original next to it as `index.html.before-mod`. A Steam update or "Verify integrity of game files" removes the mod: run `mod.py` again after one, or let the Launch Options do it. The game folder is found by asking Steam where it keeps its games.

## In the terminal

```powershell
.venv\Scripts\python.exe main.py
```

It asks for the mode, the power source, anything you don't want to use, the product and the amount. It prints the four plans side by side and saves the page, opening it in your browser if you want. Then pick a plan to see its parcels, raw materials and nodes, and look closer at any item.

## For developers

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m mypy Core main.py mod.py tests
.venv\Scripts\python.exe -m PyInstaller calculator.spec   # dist\Production Calculator.exe
```

| Folder | Holds |
|---|---|
| `Core/Data` | Game facts: recipes, parcels, power, research, supply |
| `Core/Logic` | The choosing and calculating: plans, layouts, the tick simulation, build cost |
| `Core/Gui` | What people see: the page and the in-game mod |

- [documents.md](documents.md): every file, the path from a product to four plans, how the mod talks to the calculator, and what the tags in the code notes mean.
- [history.md](history.md): how the calculator grew, from a spreadsheet in September 2024 to now.

## Not covered yet

- Edge Throughput Tiers 4–5 and Input/Output Parcels Limit Tier 10.
- Custom mode has no rules of its own in the game yet. Until it does, the calculator plans it on Factory Empire or Infinite rules, with a dial for each tier.
