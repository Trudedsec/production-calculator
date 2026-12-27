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

Every plan covers each parcel, building, beacon, hub and link, for anything from gears to science packs and drones. Each plan card shows the most it makes per tick, with bars that compare its parcels, power, raw materials and build cost with the other plans. Above the cards, **Most output** shows the raw materials of the Fewest parcels plan, the limit of what they can make with your beacons, and the smallest factory that gets within 2% of it. It's a full plan with its own parcels to build and its own map. It saves on nothing but raw material, so expect many parcels and a lot of power. Very long chains stop at 1,500 parcels, and the page says how much of the limit they reach.

**Any size works.** A factory of more than 576 parcels, as many as fit behind one last node, is planned as one block to build several times. The page shows how many copies, and what all of them take together. When your biggest Source level is too little for the rate, it plans the most that level can make.

**Research that helps** lists the research you don't have yet that would make the plan smaller or let it reach its rate, and what to research first. You can also plan a product you haven't researched yet.

The plans open as one page with five tabs:

| Tab | Shows |
|---|---|
| **Overview** | What limits the plan, every parcel to build and how to fill its slots, supply against demand, and where the power goes. |
| **Map** | The factory drawn like the game draws it, from raw materials to product: parcels, Sources or Hubs, item ports, and links that get thicker the more they carry. Click an item to see its parcels, nodes and links, and anything that's wrong. |
| **Production Line** | What each item needs, down to the raw materials. Tick off what you've built. |
| **Items** | Every item once, sortable, and saved as CSV if you like. Click one to see what goes in and out, its building slots, and the other setups or Source levels against your demand. |
| **Build cost** | Everything to build, and the whole bill of materials. |

The same page runs **inside the game** as a panel. There it reads your save, so it knows your mode and research, and marks the products you can't make yet with the research they need. It follows the game's light or dark theme and the colour of the mode you're playing.

The panel has four tools:

| Tool | What you give it | What you get |
|---|---|---|
| **Production Planner** | a product and how many per tick | the four plans above |
| **Supply Check** | your supply and the product you want | whether it's enough, and the most it can make |
| **Item Uses** | an item and how many per tick | everything that supply can keep going, each one a click away from its plan |
| **Factory Analyzer** | parcels you copied in the game (Ctrl+C) | what each parcel makes, what holds it back, and what to change |

You can type in the item pickers to find an item by any part of its name, and halve or double a rate with **÷2** and **×2**. Each tool keeps its last result while you switch between them, and starts with your recent ones to open again. While a plan is being worked out you see which steps are done, and you can stop it.

The **Factory Analyzer** works on your real factory. Select parcels in the game, press **Ctrl+C** (it needs the Blueprint research), then paste in the panel with **Ctrl+V**. It runs your parcels tick by tick with the game's own rules and starts with what holds them back, the biggest loss first, with a button that tries each fix. Every product has its own tab: its parcels with their buildings and links, what they make now, the change to make, and what they make after. Parcels that are the same share one row, and what you type there counts for all of them. It reads each Source's rank from your save, so it knows how much ore really comes in. If 512 ore a tick feeds 16 parcels that need 64 each, it tells you that runs 8 of them at full speed, and doesn't ask for links the ore can't fill. Type in other numbers (a Source's rate, power, buildings, links) and it works it out again.

## Just playing?

Download **Production Calculator.exe** from the [latest release](https://github.com/Trudedsec/production-calculator/releases/latest) and follow [INSTALL.md](INSTALL.md). It needs nothing but the game: you add one line to the game's Launch Options in Steam, and the calculator starts and stops with the game. It updates itself from the GitHub releases while the game runs. The version is next to the panel's title and at the bottom of every page, and the calculator's own window says what it's doing: what it plans, when it asks GitHub, and each step of an update.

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

**Settings** remembers your mode, whether to use your save's research, the theme, the default rate and headroom, which beacons, parcels and links may be used, and the hotkey and button position.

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

- Custom mode has no rules of its own in the game yet. Until it does, the calculator plans it on Factory Empire or Infinite rules, with a dial for each tier.
