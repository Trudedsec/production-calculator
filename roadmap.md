# Roadmap

What the game does that the calculator doesn't model yet, and the work in progress. Each piece of work is one focus: one central change, tested and committed on its own, then ticked off here.

Read from Incremental Factory 9.0.1 (`_app/immutable/chunks/DZ8eSRlJ.js` and the compare tools in `E:\Incremental Factory Backup\Compare with game 9.0.1`).

## Open game features

### 1. Mixed parcels (in progress)
A parcel holds any mix of buildings (`activeBuildings`, a count per building). Every tick the game runs each kind in the order it was first added, one after another on the parcel's one stock, so what one kind makes feeds the next kind in the same parcel without a link. The parcel's beacons boost every kind in it.
Limits: all buildings together fit in the slots (a Connection Extender takes 4), links follow the number of active buildings, and every item shares the parcel's storage.
Why it matters: an item made and used inside one parcel needs no links and no nodes.
Tried on 2026-12-27 (Infinite, no beacons, a maker with one user in the biggest parcel, run on the game-matching tick): the run matches the math for every pair that fits. With 32 per link, 1 mixed parcel does the work of up to 1.38 separate ones in a workshop (14 copper cables + 2 green science), 1.35 in an assembly (24 sulfur + 6 yellow science) and 1.23 in a foundry (42 gears + 21 drones). It helps where links run out before slots; where separate parcels already fill their slots it only saves nodes.

### 2. How links split flow
Every parcel has a `splitPolicy`: `equal-share` (the default and the only one the calculator models), `demand-weighted` or `priority`. The other two change how a row of takers starves.

### 3. War items (Factory Empire)
Buildings the calculator has no recipe for: basic, advanced and heavy impact bullets and shells, fuse, basic and advanced repair kits.

### 4. The nuclear chain as items
Thorium ore, refined thorium, reactor fuel, used fuel, coolant and used coolant are in the game as buildings. The calculator only plans nuclear as a power source.

### 5. Connector parcels
`connector` (18 links), `connectorInput` and `connectorOutput` (no link limit). Not planned with yet.

### 6. Smaller ones
- Planned (ghost) buildings in a parcel (`plannedBuildings`).
- Speed and use modifiers per building inside a parcel (`buildingProductionRateModifiers`).
- Construction Cost Reduction (Infinite, repeatable with dark science): parcels cost 3% less per tier, down to half. Build cost doesn't use it yet.
- Connection Extenders add a link on every parcel type, also on top of Connection Tech's table, and don't count as active buildings for that table. Today Connection Tech is Empire only and extenders Infinite only, so the two never meet.

### 7. How the game shows a parcel (its own parcel view)
The game's parcel view (`nodes/0.*.js`, function `ine`) splits a parcel into stacks (one per kind of building), internal flows (an item one stack makes and another uses) and boundary flows (one per port, each port is a link). Each stack is running, stalled (an input below 1), blocked (an output full) or idle. The ×N and +N/t buttons only show counts and rates; "flush" isn't wired up yet. A good model for showing mixed parcels in focus E.

### Checked and fine
- Edge Throughput tiers 4 and 5 say 40 and 48 per tick, but the code (`Io`) stays at 32. I/O Parcels 10 says 17 ports, the code stops at 16. Known to the calculator now, changing nothing.
- Node output multipliers 2, 4, 8, 12, 24, 40 match the game.
- Parcel slots come from the parcel type when it is bought (`createNewParcel(hex, maxBuildings, ...)` with the type's own maxBuildings): Empire production 32; Infinite workshop 16, assembly 32, foundry 64. Infinite saves from before the change turned their production parcels into workshops with max(16, buildings already in them) slots, so an old workshop can hold more than 16. The level table with expansion points (16 up to 240 slots) is still in the parcel manager but nothing reads it. Unbuildable leftovers: basic 16, advanced 48, hitech 32, HQ 64.

## Factory analyzer, step by step

Analyze a player's own factory: select parcels in the game and copy them (Ctrl+C, needs Blueprint research), then paste into the Calculator panel (Ctrl+V, or "Analyze my copy" and Paste). The game keeps its copy in memory only, so the mod watches that one Ctrl+C and keeps its own exact copy: each parcel's buildings and planned buildings in build order, slots, storage, split policy, and every link with either end copied (with patch cable lanes). Like the game, HQ and Source parcels can't be copied; a link to one stays as an outside end, so it's clear what feeds the group from outside.

| Focus | What | State |
|---|---|---|
| G1 | Copy in the game, paste into the calculator, show what it got, outside ends included | done |
| G2 | Constraints: link capacity by the game's route table and patch cable lanes (with their research), room for more links at both ends; slots and link counts shown. Still to do: storage, research the copy needs | part |
| G3 | Run the exact copy tick by tick (CopySim): what each parcel makes and what holds it back, as built and with every link big enough. Same as the game's own code to 1e-12 on a real copy, beacons and a mixed parcel (tools/versus_copy.py) | done |
| G4 | Improvements per parcel: more links or the fewest patch cable lanes that do, node links to take out (each tried in the run, kept if it makes more), makers short or spare; the calculator's own rebuild of the same output next to it | done |
| G5 | Outside ends and power: the player types what a Source or outside node gives and the power there is. A Source's rate comes from its rank in the save (4 doubled once per rank: rank 7 gives 512), and it keeps what isn't taken up to its storage, like the game. Blank for an outside node still means enough | done |
| G8 | Reason from the input: each input against what its buildings need at full speed ("512 runs 8 of your 16 parcels at full speed, or all 16 at 50%"), a parcel held back by it says so, and a change is only listed when the run with that input proves it makes more | done |
| G6 | Map: the copy drawn at the game's own spots with the game's box, node and handle sizes, each link with what it carries in the run | done |
| G7 | One tab per function, a parcel per row: its buildings, links and lanes to edit, now, the change to make (Use it), after. Every edit runs again | done |

## Mixed parcels, step by step

| Focus | What | State |
|---|---|---|
| A | This roadmap | done |
| B | Tick: one parcel runs several kinds of building on one stock, in the game's order | done, matches the game's code to 0 on every stock |
| C | Options: a mixed parcel option, makers balanced so the feeding kind keeps the next one going | |
| D | Optimizer and layout: choose merges, no links for what stays inside a parcel | |
| E | Tree, Network and build cost show mixed parcels | |
| F | Check against the game's own code with the compare tools | |

## Done

| Date | Focus | Commit |
|---|---|---|
| 2026-12-19 | Supported by: how much of every product an input rate keeps going | 34a87d1 |
| 2026-12-19 | Game panel: I want / I have / Can I make | 925b3f8 |
| 2026-12-19 | Network tab: what is inside each parcel | 4328a27 |
| 2026-12-19 | Mixed parcels B: a parcel runs several kinds of building on one stock | b3bf04b |
| 2026-12-19 | Have/Check page follows the research setting; raw materials first in the from picker | a57b31a |
| 2026-12-19 | Network tab: slots used on the title line, so they aren't cut off | 2265703 |
| 2026-12-19 | Research: Edge Throughput 4-5 and I/O Parcels 10 known; parcel code findings in the roadmap | 3a20e69 |
| 2026-12-19 | Roadmap: why some parcels hold 16 slots and others 32 | 47cc9e4 |
| 2026-12-20 | Analyzer G1: read a pasted plan from the save and show it | 0497416 |
| 2026-12-20 | Analyzer: copy in the game, paste into the calculator; Sources stay outside ends | 04d33bc |
| 2026-12-20 | Analyzer G3: run the copy tick by tick, what holds it back and the fix, the math at full speed | dfbd960 |
| 2026-12-20 | Analyzer G6: the copy drawn as the game draws it, with each link's flow | b39f0d1 |
| 2026-12-20 | Analyzer G7: tabs per function, each parcel's change and prediction, the player's own inputs run again | 9ce914d |
| 2026-12-20 | Analyzer G5 + G8: a Source's rate from the save, what each input runs, only changes the input can use | d795b9c |
| 2026-12-20 | Notes rewritten in plain words, by game mechanic | cb1606e |
| 2026-12-20 | Recipes: extracted resources are complexity 0 | f5996d1 |
| 2026-12-20 | Recipes: extracted resources worked out from each mode's recipes | f63250f |
| 2026-12-20 | CopySim waits for slow parcels, and counts what was really taken and made on the side | 489a706 |
| 2026-12-20 | One place for what makers take and give at full speed, and for setting up a parcel's work | 3d516c0 |
| 2026-12-21 | Created optimizations where FactorySim and CopySim were put into one Engine | 5a6d2bf |
| 2026-12-21 | A parcel's links looked up, relaned and cut in one place | b8ca096 |
| 2026-12-21 | Source rates, link limits and cable lanes each kept in one place | f4bc9ec |
| 2026-12-21 | The three pages share their colours and helpers in one file | 0f38e40 |
| 2026-12-21 | Faster ticks: links repeat an unchanged move, only overdrawn stock is reset | dd390fd |
| 2026-12-21 | The same factory is simulated once | eeeee95 |
| 2026-12-21 | Analyzer: extra links come from another node, as the game allows one per item between two parcels | 5616fad |
| 2026-12-21 | Spare input and the most you can make are counted in whole buildings | d8f289e |
| 2026-12-22 | Links and raw materials show the most they carry, not 0 when a byproduct is full | aed0f20 |
| 2026-12-22 | Plan cards show one production number | b16ff97 |
| 2026-12-22 | Panel: tools as tabs with real names, item pickers you can type in | bfdbada |
| 2026-12-22 | Pages show bars and building slots instead of sentences, in game terms | c2c6a02 |
| 2026-12-22 | Maximum production chart: how much more each plan could make | 8bd02f7 |
| 2026-12-23 | Most output: the best mix of makers and beacons for the same raw materials | 4324b46 |
| 2026-12-23 | Overview: the parcels to build and how to fill them, for every plan | bd7625f |
| 2026-12-23 | Map drawn like the game, with ports, nodes and link counts | f633601 |
| 2026-12-23 | Panel: start screens, recent plans, progress and Stop | a6938d4 |
| 2026-12-23 | Analyzer: what holds the copy back first, and one row for equal parcels | 240b50b |
| 2026-12-23 | Panel: errors use the game's names and leave when you switch tools | 4b5a5d7 |
| 2026-12-26 | Panel: closing it gives the map back its mouse and keyboard | 48855b1 |
| 2026-12-26 | Updates itself while the game runs | ca0f57c |
| 2026-12-26 | Most output: the limit of the raw materials, and a factory close to it | 7b23dc6 |
| 2026-12-26 | Faster plans: one parcel of each kind runs for all the equal ones | 934ee2a |
| 2026-12-26 | Any size: a huge factory is planned as equal blocks | 1e0f73a |
| 2026-12-27 | Research that helps: what to research next, and plans ahead of it | ee6d683 |
| 2026-12-27 | Updates you can follow, and the version on every page | 40a053f |
