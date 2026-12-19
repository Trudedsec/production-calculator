# How the calculator came about

The project began as a spreadsheet in September 2024 and grew alongside learning Python. This page is built from the project's dated work notes and the snapshots the Git commits were made from.

Phases 1 to 3 are in the Git log as 19 commits, dated when the work was done. Each one holds the files as they were saved that day, rebuilt from the notes. A file only shows up once it was written down in full, so some files are missing, and a file in an early phase may be partly finished. Each commit lists its functions with how long they take to write, and the hours actually worked since the commit before.

## At a glance

| Phase | When | What came out of it | Hours |
|---|---|---|---:|
| 1. Spreadsheet and first script | 2024-09-16 to 2024-10-02 | Recipe table, item complexity chart, a single-file Tkinter script | 18.6 |
| 2. PyQt5 app | 2024-10-10 to 2024-10-22 | Main window, beacon and extractor settings, results table, debug mode, styling | 36.2 |
| (break) | 2024-10-23 to 2025-10-30 | | |
| 3. Core package | 2025-10-31 to 2025-11-26 | `Core.Data` / `Core.Logic`, beacon and upgrade rewrite, extractor maths, connection counting | 21.8 |
| 4. V1 saved | 2026-11-03 | The original calculator, first Git commit | |
| 5. Rebuild and game 9.0.1 | 2026-12-12 to now | Planner, tick simulation, tree page, in-game mod | see the commits |

**How the hours are counted:** from the timestamps in the work notes. A break shorter than 45 minutes counts as work, and every sitting adds 10 minutes. Time spent playing the game to check numbers isn't counted, so the real total is higher.

| Phase | Working days | Topics worked on |
|---|---:|---:|
| 1 | 6 | 3 |
| 2 | 12 | 28 |
| 3 | 11 | 16 |

## 1. Spreadsheet and first script (Sep to Oct 2024)

- Started from layout maths done by hand and a stone to bricks example, with each parcel's room and connections as the limits.
- A spreadsheet of every item and how complex it is. Then the plan: a dropdown of all recipes, an amount to enter, and one day an .exe.
- First code: Tkinter with ttkthemes, numpy, pandas and Pillow, and the recipes as a mapping of output to inputs.
- The working script, `Incremental Factory Calc.py`, was lost; `Improved Incremental Factory Calc.py` carried on.

## 2. PyQt5 app (Oct 2024)

- The design was split into parts: recipe graph, extractors, producers and nodes, each with its own role.
- Decided then, and still true:
  - minimum yield and extraction tech apply to everything
  - beacons have a type and a tier and take up slots
  - extractors of the same resource are set up the same way
  - work out what one extractor can make before counting parcels
- The roadmap of 2024-10-14:
  1. basic rules first, without making up mechanics
  2. production chains
  3. nodes
  4. power and how busy things are
  5. links
  6. checking against the game
  7. a better interface
- A PyQt5 `MainWindow` with:
  - product and amount
  - minimum yield
  - extractor tier
  - beacon pickers
  - a progress bar
  - a results table
  - an image library
- It was built into `ProductionCalc.exe`.
- Problems along the way:
  - module paths on Windows
  - the progress bar being updated from two places
  - styling that set off its own update signals
- Python itself was being learned here: variables, functions, parameters against class attributes.

## 3. Core package (Oct to Nov 2025)

- The code moved into `Core.Data` and `Core.Logic`, the split this project still uses. Inside them were `BeaconInfo`, `TechUpgrades`, `Production_Chain`, `Extraction`, `Nodes`, `Optimizer`, `Production` and `RecipeBreakDown`.
- Beacons and upgrades rewritten:
  - type and tier read the same way everywhere
  - fixed `Unknown beacon type: Tier 3`
  - fixed `int('Tier 3')`
- Beacon effects stay out of the stored recipes and are applied when calculating.
- Extractor rate: R = U × (1 + eB) × ((1 + T) × Y), with U = slots minus beacons.
  - Check case: 16 slots, two 8% beacons, 450% tier, 50% yield gives 44.66.
  - The same formula is in today's `ExtEng.Rate`.
- Recipes got connection counts. Links were kept apart from parcel planning: first fill a parcel with makers and beacons, then plan the links, then the whole chain.
- Other things tried: YAML recipes, a Kivy visual builder, and lazy loading of the package.

## 4. V1 (saved 2026-11-03)

V1 keeps the order the project has always had: inputs, then upgrades and beacons, then extractors, producers, nodes, and a combined result. Producers and nodes were still unfinished. V1's ideas are the base of the rebuild:
- plan connections first: links needed = max(3, inputs + 1)
- trade makers against beacons inside that
- keep a shortlist of good options rather than one answer
- split node flow and add sub-nodes when a node is full

## 5. Rebuild and game 9.0.1 (Dec 2026)

V1 and the four commits after it were made afterwards from dated snapshots; every commit since lists its functions with how long each takes to write.

| Date | Commit |
|---|---|
| 2026-11-03 | V1: the original calculator |
| 2026-12-12 | Rebuild: Core/Data, Core/Logic and Core/Gui with tests |
| 2026-12-13 | Port to game 9.0.1: both modes, tree page, planner and tick simulation |
| 2026-12-15 | First cleanup and the in-game mod |
| 2026-12-15 | Second cleanup, save sync, settings panel, Custom mode, documents.md |
| 2026-12-15 | Add README |
| 2026-12-18 | Tree page: Items tab and a cleaner tree list |

## What carried through all of it

| Idea | First seen | Where it is now |
|---|---|---|
| Game facts apart from the logic | Oct 2024 (separate parts), Nov 2025 (`Core.Data` / `Core.Logic`) | `Core/Data`, `Core/Logic` |
| Beacons applied when calculating, not stored in recipes | Nov 2025 | `Core/Data/beacons.py`, the engines |
| Extractor formula | Nov 2025 | `ExtEng.Rate` |
| Plan connections first, then makers against beacons | V1 | `Optimizer`, `Options` |
| Links planned apart from parcels | Nov 2025 | `Layout`, `Tick` |
| Taking a product apart down to raw materials | Oct 2024 | `RecipeBreakDown`, `Tree` |
| Check against the game | Roadmap, Oct 2024 | tick simulation, tests against game runs |
