# Production Calculator for Incremental Factory

A strategy guide for [Incremental Factory](https://store.steampowered.com/app/2449430/), not the answer.

Pick a product and how many you want per tick. The calculator plans four factories for it, runs each one tick by tick the way the game does, and shows you the numbers. You choose which plan to build.

| Plan | Saves on |
|---|---|
| **Fewest parcels** | space |
| **Least power** | energy |
| **Least raw** | ore and other raw materials |
| **Least build cost** | what the buildings, beacons and parcels cost to build. This one may make 5% more or less than you asked if that is cheaper to build |

Made for game version **9.0.1**: Factory Empire, Infinite, and the upcoming Custom mode.

## What it does

- **Plans** every parcel, maker, beacon, hub and link for any product, from gears to science packs and drones.
- **Simulates** each plan tick by tick and reports what it really makes, not just what it should make.
- **Shows** the plans as a clickable tree: what each item needs, how many parcels, power, and how busy each one is. A checkbox per row lets you tick off what you've built. An Items list, a Build cost bill and a Network map of the whole factory sit next to it.
- **Runs inside the game** as a panel (Alt+C). It reads your save, so it knows your mode and research. Products you can't make yet are marked with the research they need.
- **Matches the game's look**: light or dark theme, and the colour of the mode you're playing.

## Setup

You need Windows, Python 3.13 and Incremental Factory installed through Steam.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

## Use it

**In the terminal**

```powershell
.venv\Scripts\python.exe main.py
```

It asks for the product, the amount, the mode and the power source. Then it prints the 4 plans and opens the tree page in your browser.

**Inside the game**

```powershell
.venv\Scripts\python.exe mod.py
```

This adds the mod to the game and starts the calculator. Keep the window open. Start the game from Steam, then click **Calculator** or press **Alt+C**.

The **Settings** button lets you change the following, and remembers it:
- the mode
- whether to use your save's research
- the theme
- the default amount and spare room
- which beacons, parcels and links may be used
- the hotkey and where the button sits

To take the mod out again:

```powershell
.venv\Scripts\python.exe mod.py remove
```

The mod changes one line in the game's `index.html` and keeps the original next to it as `index.html.before-mod`. A Steam update or "Verify integrity of game files" removes the mod. Run `mod.py` again after one.

The game folder is found automatically in the usual Steam locations on C:, D: and E:.

## For developers

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.venv\Scripts\python.exe -m pytest
.venv\Scripts\python.exe -m mypy Core main.py mod.py tests
```

The code is split three ways:

| Folder | Holds |
|---|---|
| `Core/Data` | Game facts: recipes, parcels, power, research, supply |
| `Core/Logic` | The choosing and calculating: plans, layouts, the tick simulation |
| `Core/Gui` | What people see: the tree page and the in-game mod |

[documents.md](documents.md) explains every file, the path from a product to 4 plans, how the mod talks to the calculator, and what the tags in the code notes mean.

[history.md](history.md) tells how the calculator grew, from a spreadsheet in September 2024 to now.

## Not covered yet

- Edge Throughput Tiers 4–5 and Input/Output Parcels Limit Tier 10.
- Custom mode has no rules of its own in the game yet. Until it does, the calculator plans it on Factory Empire or Infinite rules, with a dial for each tier.
- The in-game panel reads the last autosave, so it can be a few minutes behind. Press **Sync** to read it again.
