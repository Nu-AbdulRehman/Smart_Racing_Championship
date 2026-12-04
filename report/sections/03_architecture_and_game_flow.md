## 3. Architecture and game flow

### 3.1 Layers

The code is split into four layers. Imports only go one way:

```
core  <-  algorithms  <-  engine  <-  ui / fx
```

| Layer | Contents | May import |
| --- | --- | --- |
| `core/` | Graph, track loading, cost model, rules, comparator, instrumentation | Standard library |
| `algorithms/` | The twelve algorithms and the min-heap | `core`, standard library |
| `engine/` | Race state, event bus, scheduler, effects, opponents, championship | `core`, `algorithms`, standard library |
| `ui/`, `fx/` | Scenes, widgets, camera, track renderer, visual and sound effects | Everything below, pygame-ce, numpy (`fx/` only) |

The three lower layers never import pygame, so every race can run headless for tests, replays and timing. `tests/test_import_layers.py` parses every source file and fails the build if a lower layer imports a higher one, imports pygame, or uses a banned library shortcut inside `algorithms/`.

Every game constant is read from JSON: `config/rules.json` (race rules), `config/cost_presets.json` (route presets), `config/themes/*.json` (colours), `config/ui.json` (layout and the Lab), `config/vfx.json` and `config/sfx.json` (effects). No number or colour is written into the code.

### 3.2 Runtime loop

`ui/app.py` keeps a stack of scenes. Each scene has the hooks `enter`, `exit`, `handle_event`, `update(dt)`, `step(dt)` and `draw(surface)`. Each frame:

1. Window events go to the top scene.
2. `update(dt)` runs once with real seconds, for animation and input.
3. A fixed-step accumulator calls `step()` at 60 Hz of simulated time, multiplied by the time scale (1×, 2×, 4× or paused). The catch-up is capped, so a long stall never freezes the window.
4. The scene draws, then a short fade covers any scene change.

The fixed step makes a race independent of the frame rate, so the same seed gives the same race on any machine.

### 3.3 Events

The engine never calls the screens. It publishes `GameEvent`s (road blocked, oil spill, checkpoint, lap, refuel, nitro, finish) on an event bus. The HUD, `VFXDirector` and `SFXDirector` subscribe to the bus. Drawing reads the state but never changes it, so effects can be turned down or off without changing a race result.

### 3.4 Instrumentation and the Algorithm Lab

Every algorithm takes two optional arguments, `counters` and `tracer`. With a tracer, each step appends a `TraceStep(kind, payload, counters)`, where `kind` is one of `visit`, `enqueue`, `relax`, `heap_push`, `heap_pop`, `dp_cell`, `compare` or `swap`. When both are absent, a function checks one boolean per step, which costs under 5% (a test checks this).

The Algorithm Lab runs the real function once on the chosen circuit with a tracer. To show step *i*, it rebuilds the view from the first *i* trace steps. Because the view is rebuilt from the trace, stepping backwards is exact, and the Lab can never drift from what the algorithm actually did. The final replay state is tested against the function's real result for every algorithm on every circuit.

### 3.5 Screens and game flow

| Screen | Purpose |
| --- | --- |
| Main Menu, Quick Race, Settings, Instructions | Navigation; circuit, laps, preset and seed; volumes, effects quality, reduced motion, time scale, theme |
| Track Explorer / Route Planner | Inspect the graph, reachability, dead ends and cycles; compare routes across presets |
| Racing | One player and three computer opponents; HUD, route overlay, events, refuel and nitro |
| Algorithm Lab | Step, play or rewind any algorithm on the current circuit or a seeded input |
| Championship Dashboard | Race results, standings, sort-method switch, top-k, champion podium |

A championship plays the circuits in a fixed order. Each round goes Track Explorer → Racing → Dashboard. After the last race the dashboard declares the champion.

The game has two themes, Night and Paper, with the same token names. There is one accent colour (signal red), and colour is never the only cue: vertex states in the Lab, for example, also differ in shape (dot, ring, large dot, tick).
