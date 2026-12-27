# Production Calculator for Incremental Factory

A strategy guide, not the answer. You pick a product and how many per tick. The calculator plans four factories for it (**Fewest parcels**, **Least power**, **Least raw**, **Least build cost**), runs each one tick by tick the way the game does, and shows confident numbers. It never says "build this".

It runs on its own (`main.py`) or inside the game as a mod (`mod.py`).

## Running it

| Command | What it does |
|---|---|
| `.venv\Scripts\python.exe main.py` | Asks questions in the terminal, prints the 4 plans and opens the tree page in your browser. |
| `.venv\Scripts\python.exe mod.py` | Puts the mod into the game and answers it. Keep the window open while you play. |
| `.venv\Scripts\python.exe mod.py remove` | Takes the mod out and gives the game its own start page back. |
| `.venv\Scripts\python.exe mod.py <the game's command>` | What Steam runs with `... mod.py %command%` in the Launch Options: puts the mod in, starts the game and stops with it. |
| `.venv\Scripts\python.exe -m PyInstaller calculator.spec` | Builds `dist\Production Calculator.exe`, the calculator for players without Python. |
| `.venv\Scripts\python.exe -m pytest` | Runs the tests. |
| `.venv\Scripts\python.exe -m mypy Core main.py mod.py tests` | Checks the types. |

Python 3.13. `requirements.txt` is what it needs to run, `requirements-dev.txt` adds testing and type checking.

## Folders

```
main.py          the calculator in a terminal
mod.py           the calculator inside the game
calculator.spec  how Production Calculator.exe is built
INSTALL.md       how a player sets it up through Steam
documents.md     this file
roadmap.md       what the game does that the calculator does not yet, and the focus being worked on
Core/
  errors.py      every error the calculator can give, and the checks that raise them
  Data/          game facts: recipes, parcels, power, research, supply. No choosing happens here.
  Logic/         choosing and calculating: plans, layouts, the tick simulation
  Gui/           what people see: the tree page and the in-game mod
  Resources/     Upgrades.json, and Temp/ where tree pages are saved
tests/           one test file per part
```

The rule that keeps it followable: **game facts go in `Core/Data`, choosing goes in `Core/Logic`, the page goes in `Core/Gui`.** If the game changes a number, only `Core/Data` changes.

## How the files are imported

`Core/Data/__init__.py` is the one door to the game facts. Everything outside `Core/Data` imports from it:

```python
from Core.Data import EMPIRE, POWER_SOURCES, Production_Chain, shown_name
```

Files inside `Core/Data` import each other directly (`from Core.Data.modes import EMPIRE`). Going through the door from inside would make a file wait on itself.

The door lists exactly what the rest of the project uses. A game fact nobody uses doesn't get a place in it. When you add a fact other parts need, add it to the door too.

`Core/__init__.py`, `Core/Logic/__init__.py` and `Core/Gui/__init__.py` are empty on purpose. They only mark the folders as packages so `from Core.Logic.Factory import Factory` works the same for Python, pytest and mypy. Logic files are imported by their own file name because they import each other a lot, and a door there would tie them in loops.

## From a product to 4 plans

```
Selector ──> Optimizer ──> Plan ──> Layout ──> FactorySim ──> Blueprint ──> TreeView / Bridge
   │            │
   │            ├─ ProdEng   (production parcels, through Production)
   │            ├─ ExtEng    (extraction parcels)
   │            └─ SupEng    (hubs and Source levels)
   └─ mode, research, power, what is switched off
```

1. **Selector** (`Logic/Selector.py`) is the switch. It holds the mode, the research you have, the power source and anything you switched off, and says what the factory may use.
2. **Optimizer** (`Logic/Optimizer.py`) prices every way to fill a parcel for every item, then picks the cheapest mix for each goal in `GOALS`. It swaps setups like a bubble sort until the factory stops getting cheaper, and skips setups that can't win, like a quick sort.
3. **ProdEng**, **ExtEng** and **SupEng** find every parcel worth building: production, extraction and raw supply.
4. **Plan** (`Logic/Plan.py`) is the result: every step, its parcels, power and raw material. `estimate` is what it can make by the math alone, from its tightest parcels or raw material.
5. **Layout** (`Logic/Layout.py`) places the parcels and nodes and links them.
6. **FactorySim** (`Logic/FactorySim.py`) runs the whole factory tick by tick, using **Tick** (`Logic/Tick.py`) for what one parcel makes and how links share items. It runs longer until two windows agree, or stops as soon as a window makes what `Plan.estimate` says (within `AT_ESTIMATE`) while no stock is running down (`DRAINING`). Each item's **Network** (`Tick.py`) keeps what every link carried, which the run gives back as `flows`.
7. **Factory** (`Logic/Factory.py`) does all of the above for the 4 goals and gives more room to whatever ran short. Each result is a **Blueprint**: the plan, its layout and its simulation, shown as tables. `Factory.Most` then finds the limit of what the Fewest parcels plan's raw materials allow (`Plan.feed`, without coal burned for power), and simulates the smallest factory within 2% of it (`NEAR_LIMIT`) that has at most `MOST_PARCELS` parcels. `MOST_WEIGHTS` are the steps it tries, from the limit itself down to fewer parcels.
8. **BuildCost** (`Logic/BuildCost.py`) adds up what a finished Blueprint costs to build from the `Build` tags and the other costs. `raw_worth` values every item by the raw material it takes, so a bill becomes one number: the Least build cost goal prices setups with it, and tries rates within `RATE_BAND` of the goal.
9. **TreeView** (`Gui/TreeView.py`) turns the plans into one clickable page (`Gui/tree.html`) with the tabs Overview, Map, Production Line, Items and Build Cost. Overview shows what limits the plan (`Plan.limited_by`), the parcels to build with their slots and utilization, supply against demand, and power. Goals that end on the same factory share one card. Opening an item shows its inputs, its parcel's slots, where it goes and the other setups or Source levels. The bars and slot drawings are shared by all pages, in `shared.html`. Map uses the game's look (brown parcels, grey Sources and round nodes, one port per item, purple links, orange when full) and draws one box per item with what goes along each line; clicking one shows every parcel and node that moves it, from the layout's own links, with the most each link has to carry (`Blueprint.flows`, which works it out from what the parcels take when a full byproduct makes the game take nothing), the links that bring its makers what they need, parcels that do the same thing grouped, and what the layout or the simulation found wrong. It zooms and fits the screen.

**AnalyzeView** (`Gui/AnalyzeView.py`) does the same for a pasted copy, with `Gui/analyze.html`. Overview shows the output now and after the changes, what holds the copy back (`holding`, biggest loss first) and its supply. A product's tab puts parcels that are the same in one row (`gather`), and an edit there goes to all of them. The page sends each edit to `/analyze/data` and draws the new answer.

## Core/Data: the game facts

| File | Key players |
|---|---|
| `recipes.py` | `BASE_RECIPES`, `INFINITE_RECIPES`, `Production_Chain` (the recipes of one mode), `ingredients_of`, `RECIPE_TAGS` (recipe keys that aren't ingredients: `output`, `Yield`, `Energy`, `Byproduct`, and `Build`, what the building that makes it costs) |
| `modes.py` | `MODES`, `find_mode`. Factory Empire (`macro` in the game) and Infinite (`infinite`). |
| `parcels.py` | `PARCELS` for each mode, `ParcelType` (with its cost), link and warehouse limits, `EXTENDER_COST` |
| `power.py` | `POWER_SOURCES`, `COAL_PLANT`, `SOLAR_ARRAY` (each with what one generator costs), `Reactor` (the nuclear loop) |
| `research.py` | `RESEARCH`: what each research unlocks and needs. `unlocked_by` |
| `supply.py` | `SUPPLY`: what each hub or Source level brings in. `HUB_PORTS` |
| `beacons.py` | `BeaconInfo`: bonus and power use of every beacon tier. `BEACON_COST` |
| `upgrades.py` | `TechUpgrades`, `energy_share`. Upgrade tiers into link limits and power savings |
| `names.py` | `shown_name`, `find_icon`, `steam_libraries` (Steam's own list of game folders), `GAME_FOLDERS` (where Steam can have put the game) |
| `game.py` | Reads facts straight from the installed game: `research_names` (game research ids to names), `progress` (a save's research to the calculator's), `mode_from_game`, `game_folder` |

## Core/Logic: choosing and calculating

| File | Key players |
|---|---|
| `Selector.py` | `Selector`, `Weights` (how much parcels, power and raw count), `Part` |
| `Optimizer.py` | `Optimizer`, `GOALS` (what each plan saves on), `RATE_BAND` (how far from the goal a plan may land: 5% for Least build cost), `best_rate` |
| `Production.py` | `Producer`: what a parcel makes with any mix of makers and beacons. `fill_pace` |
| `ProdEng.py` | `ProdEng`: every production parcel worth building for an item |
| `ExtEng.py` | `ExtEng`: every way to fill an extraction parcel |
| `SupEng.py` | `SupEng`: the hub or Source level that brings in enough raw material |
| `Options.py` | `ParcelOption`: one way to fill a parcel, with what it makes, takes and uses |
| `Plan.py` | `Plan`, `Step`, `Power` |
| `RecipeBreakDown.py` | `BreakdownEngine`: a product broken into everything it takes. `BreakdownManager` for tables |
| `Layout.py` | `Layout`, `Star` (a middle node with the others around it) |
| `Nodes.py` | `Node`, `NodeLimits`, `Link`, `Problem` |
| `Tick.py` | `make` (one parcel, one tick), `Work` (with `takes` and `gives` at full speed), `power`, `share`, `Network` |
| `Works.py` | `recipe_work`, `coal_work`: what a parcel's makers or coal plants do, for every simulator |
| `Engine.py` | `Engine`: the tick by tick run every whole-factory simulator shares. `waiting_on` |
| `Alike.py` | `alike`: which parcels and nodes do exactly the same, so the simulator runs one of each kind and counts it for all |
| `FactorySim.py` | `FactorySim`, `FactoryRun`: the engine on a planned layout |
| `Analyzer.py` | `CopySim`: the engine on a pasted copy. `FactoryPlan`, `improve`, `edit` |
| `Tree.py` | `FactoryTree`: a finished plan from the product down to raw materials |
| `Factory.py` | `Factory`, `Blueprint`. The whole calculator in one place. A factory over 576 parcels is planned as equal blocks (`Copies`, `Block`), and `Within` lowers a rate the Sources can't reach. |
| `Unlocks.py` | `Unlocks`: what research the player doesn't have yet would do for a plan |
| `BuildCost.py` | `BuildCost`, `Bill`: what a finished plan costs to build. `raw_worth`, `setup_cost` |

## Core/Gui: what people see

| File | Key players |
|---|---|
| `Page.py` + `shared.html` | `fill` puts a page's data in it, with the colours and helpers every page shares |
| `TreeView.py` + `tree.html` | The plan page. Works in a browser on its own and inside the game. Follows a light or dark `data-theme`. |
| `Bridge.py` | `install` / `remove` (patch and unpatch the game), `Bridge` (the local server the game talks to), `serve` |
| `Updater.py` | `VERSION`, and `Updater`: finds a newer release, checks the download, and hands the server over to it (`HandOver`) |
| `mod.js` | The in-game panel. Copied into the game as `mods/production-calculator.js`. |

## The mod

The game is Electron. It has no mod loader, so `install` adds one line to the game's `index.html`:

```html
<script src="/mods/production-calculator.js"></script>
```

It keeps the original as `index.html.before-mod`. A Steam update or a file check removes the patch. Run `mod.py` again after one, or start it from the Launch Options, which puts it back every time. When Steam hands `mod.py` the game's command, `play` starts the calculator in the background (unless one is already listening), runs the game and returns when it closes.

**`mod.js`, in the game:**
- A Calculator button, and **Alt+C** to open and close (Esc closes).
- Reads the save being played from the game's IndexedDB (`gameStatesDB`): the active save or the newest autosave, whichever was written last. It takes the mode and the finished research from it. **Sync** reads the save again.
- Four tools as tabs: Production Planner, Supply Check, Item Uses and Factory Analyzer (`TOOLS`). Each keeps its own result, and starts with what it does and the last 6 things asked from it (`start`).
- While a plan is worked out, `follow` shows which steps are done, and Stop ends it at the next step.
- Item pickers you can type in (`picker`), listed in the order of `ITEM_GROUPS` with the game's icons. A locked item shows the research it needs.
- Settings, kept in the game's localStorage:
  - mode: follow the game, Factory Empire, Infinite or Custom
  - use my save's research
  - theme
  - default rate and headroom %
  - which beacons, parcels and links may be used
  - hotkey letter
  - button on or off, and its corner
- Shows its version beside the title (`#badge`), which opens the Updates settings. `install` fills it in.
- Updates without reloading the game: `lookForUpdate` asks the server, `update` installs and shows `/update/status`, and `swap` loads the new panel, which removes the old one (`leave`).
- Follows the game's light or dark theme live. Each mode has its colour from the game's mode picker: amber Empire, blue Infinite, purple Custom.

**`Bridge.py`, on the computer (port 8765, only reachable from this computer):**

| Address | Answer |
|---|---|
| `/choices?mode=&research=` | Modes, products (with what research each still needs), power, switches, tiers, how much research was synced |
| `/plan?mode=&product=&rate=&power=&off=&headroom=&research=` | The tree page with the 4 plans, Most output and the research that helps. A product that isn't researched yet is planned as if it were. `job=` names it for the two below |
| `/progress?job=` | The plan's steps, and the ones that are done |
| `/stop?job=` | The same, and ends the plan at its next step |
| `/version` | The version that is running |
| `/update/status` | How far an update is: its phase, bytes downloaded, when GitHub was last asked, what's new. Never waits for GitHub |
| `/update` | The version, the newest release if it is newer, and whether it can be installed. `now=1` asks GitHub again, at most every 10 seconds |
| `POST /update/download`, `POST /update/install` | Downloads the release, or stops this server so the new version takes over |
| Custom adds `base=macro\|infinite&tiers=beacon:2,...` | Every research, with a dial for each tier |

**Updates** only install in the packaged program; from the code the panel just says a version is out. The program renames itself to `.old`, gives its name to the new one and starts it with `take-over`. It then only waits for the game, because Steam started it. The new version stops when the old one does (`follow_parent`). If the new one doesn't answer, the old one takes its name back. Every release needs its `VERSION` raised, a tag `v<version>` and a zip holding `Production Calculator.exe`. The first list in the release notes is what the panel and the window show as new.

**The window** gets a line for each thing the server does, written with `logging` in one format (`Line` in `Core/errors.py`): plans and how long each step took, the game opening the panel, asking GitHub, and every step of an update.

**Custom** is the game's third mode, still "Coming soon" in 9.0.1. Until it has rules of its own, the calculator plans it on Factory Empire or Infinite rules and lets you set each tier.

## Notes in the code

There are no docstrings. Each key player has one plain sentence above it, starting with a tag that VS Code highlights:

| Tag | Means |
|---|---|
| `INFO:` | what it does |
| `CALC_MATH:` | a formula |
| `SPECIAL_CASE:` | a game oddity |
| `RESOURCE_LIMIT:` | a game limit |
| `EFFICIENCY_TUNING:` | how plans are chosen |
| `CODE_INTERACT:` | something players or the game touch |
| `COMPLEXITY_0` to `COMPLEXITY_6`, `COMPLEXITY_SPECIAL` | recipe groups |

## Tests

`tests/` has one file per part. The parts that matter most:
- `test_bridge.py`: installing and removing the mod gives back the exact bytes, and the game's research ids map to the calculator's.
- `test_factory.py`: plans checked against runs of the game's own code (`game_runs.json`).
- `test_tick.py`: the tick rules one by one.

Tests that need the game installed are skipped when it isn't.

## Not covered yet

- Edge Throughput Tiers 4 and 5, and Input/Output Parcels Limit Tier 10, are in the game but not in the calculator.
- Recipes, parcels and buildings are still copied by hand into `Core/Data`. Research names are already read from the game (`Core/Data/game.py`).
- The save sync reads the last autosave, so it can be a few minutes behind the game.
