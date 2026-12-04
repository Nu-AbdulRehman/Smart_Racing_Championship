# Smart Racing Championship

[![CI](https://github.com/Nu-AbdulRehman/Smart_Racing_Championship/actions/workflows/ci.yml/badge.svg)](https://github.com/Nu-AbdulRehman/Smart_Racing_Championship/actions/workflows/ci.yml)

Smart Racing Championship is a 2D top-down racing game built for a Design and Analysis of
Algorithms course. Four cars (you and three AI opponents) race over a graph of roads with
checkpoints, fuel stations, nitro pickups, shortcuts and road closures. Twelve hand-written
algorithms drive the game: route planning, track generation, resource planning, the race event
queue and the championship standings. The Algorithm Lab steps through the same functions the game
uses.

## Install

Python 3.11 is required.

```
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS / Linux
pip install -r requirements.txt
```

`requirements.txt` installs pygame-ce, numpy, matplotlib, pytest, hypothesis and ruff, and the
game itself in editable mode (`-e .`).

## Play

```
python main.py                     # open the main menu
python main.py --theme light       # start in the Paper theme (default is Night)
python main.py --track city        # preview one circuit: city, harbor, mountain or generated
```

Screens: **Main Menu**, **Quick Race** (pick circuit, laps and cost preset), **Track Explorer**
(route planner, opened from Quick Race), **Racing**, **Championship Dashboard**,
**Algorithm Lab**, **Instructions** and **Settings**.

### Controls

| Screen | Keys |
| --- | --- |
| Menus | Up/Down choose, Left/Right change a value, Enter open, Esc back (quits on the Main Menu) |
| Track Explorer | Left click sets the start, right click the destination; drag or W/A/S/D pan; wheel or +/- zoom; B close or open the road under the cursor; P change preset; C next circuit; X show the rejected generated candidate; T theme; Enter start the race; Esc back |
| Racing | 1-4 or click pick an exit at an intersection; Space nitro; R accept refuel, Left/Right adjust the amount; P cycle route preset; Tab route planner; G pickup planner, F follow its plan; K projected top-k standings; L open the Algorithm Lab; T theme; wheel zoom; Esc pause |
| Championship Dashboard | Up/Down choose, Left/Right change (sort method, top-k), Enter select, Esc back |
| Algorithm Lab | [ and ] change algorithm; C circuit; S data source; Space play or pause; Left/Right step; Home/End jump to start or end; +/- speed; Esc back |

### Headless race

Runs one race with no window and prints the results and a hash of the race log. The hash is the
same on every run.

```
python main.py --headless --track city --seed 7
```

`--track` takes a circuit name or a path to a track JSON file.

## Tests and lint

```
pytest -q
ruff check .
ruff format --check .
```

## Experiments

Each experiment writes raw CSVs to `experiments/results/raw/`, a summary to
`experiments/results/`, and charts to `experiments/results/charts/`. Add `--quick` for small sizes.

```
python -m experiments.exp1_traversal       # BFS and DFS scaling
python -m experiments.exp2_shortest_path   # Dijkstra vs A*
python -m experiments.exp3_dp_greedy       # knapsack DP vs greedy, refuelling DP
python -m experiments.exp4_event_pq        # race event priority queue
python -m experiments.exp5_sorting         # Merge, Quick, Heap Sort and top-k
```

## Submission ZIP

```
pip install -r requirements-build.txt
python tools/build_exe.py
python tools/make_zip.py
```

`build_exe.py` builds the Windows game in `dist/SmartRacingChampionship/`. `make_zip.py` then builds
`dist/<roll numbers>_<section>.zip` from the last commit and adds that folder as
`executable/SmartRacingChampionship/`. Roll numbers and section come from `config/team.json`.

To play from the ZIP, open `executable/SmartRacingChampionship/` and run
`SmartRacingChampionship.exe`. Keep the files next to it; the game reads its data from there.

## Algorithms

All modules are under `src/srace/algorithms/`.

| # | Algorithm | Module | Where the game uses it |
| --- | --- | --- | --- |
| 1 | BFS | `traversal.bfs` | Explorer reachable set; validator checks each checkpoint reaches the next |
| 2 | DFS | `traversal.dfs`, `find_cycle`, `dead_ends`, `bounded_simple_paths` | Explorer alternative routes, cycles and dead ends; validator checks |
| 3 | Dijkstra | `shortest_path.dijkstra` | Route planner, shortest-distance opponent, rerouting after a closure |
| 4 | A\* | `shortest_path.astar` | Player route planner default; compared with Dijkstra in the Explorer |
| 5 | Dynamic programming | `knapsack.dp_knapsack`, `refuel.plan_refuel` | Pickup and refuel recommendations |
| 6 | Greedy | `knapsack.greedy_knapsack` | "Quick pick" shown next to the DP choice |
| 7 | Backtracking | `backtracking.place` | Track generator places checkpoints, stations, nitro and obstacles |
| 8 | Prim (MST) | `mst.prim` | Track generator backbone |
| 9 | Min-heap priority queue | `heap.MinHeap` | Race event scheduler; inside Dijkstra, A\*, Prim, Heap Sort and top-k |
| 10 | Merge Sort | `sorting.merge_sort` | Championship standings after every race |
| 11 | Quick Sort | `sorting.quick_sort` | Dashboard sort switch and ranking check |
| 12 | Heap Sort | `sorting.heap_sort` | Dashboard sort switch and ranking check |
| - | Top-k | `topk.top_k_sized_heap`, `topk.top_k_heapify` | Live projected standings during a race; dashboard top-k |

Every sort and top-k call uses the one comparator in `src/srace/core/comparator.py`.

## Repository layout

```
main.py              entry point
config/              rules, cost presets, themes, UI, effects and team settings (JSON)
data/tracks/         circuit files
src/srace/core/      graph, models, cost, rules, comparator (no pygame)
src/srace/algorithms/ the twelve algorithms (no pygame)
src/srace/engine/    race engine, events, opponents, championship (no pygame)
src/srace/ui/        screens, HUD, widgets, Track Explorer, Algorithm Lab
src/srace/fx/        visual and sound effects
assets/              fonts, sound effects, music
tools/               track authoring, sound synthesis, submission ZIP
experiments/         the five experiments and their results
tests/               tests, mirroring the source tree
report/              report sections
docs/plan/           implementation plan
```

## Team

| Member | GitHub | Area |
| --- | --- | --- |
| Member 1 | Demidoga | Graph, routing, track generation, Track Explorer |
| Member 2 | MTH99910 | Race engine, events, resources, AI opponents, Racing screen |
| Member 3 | Nu-Abdul Rehman | App shell, Algorithm Lab, Dashboard, sorting, effects, packaging |

See `LICENSE` for the licence and `assets/CREDITS.md` for asset credits.
