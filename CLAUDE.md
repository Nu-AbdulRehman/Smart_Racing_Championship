# CLAUDE.md: Smart Racing Championship

Rules for every session in this repository. The same rules are in AGENTS.md; keep both files identical apart from section 12. Read this file in full before every task.
The full implementation plan is in `docs/plan/PLAN.md`. Read the section your task refers to.

---

## 1. Project summary

A 2D top-down racing game in Python 3.11 + pygame-ce, built for a Design and Analysis of Algorithms course.
Cars move on a graph of roads. Twelve hand-written algorithms drive the gameplay:
BFS, DFS, Dijkstra, A*, DP (0/1 Knapsack + refuelling), Greedy, Backtracking, Prim (MST),
min-heap priority queue, Merge Sort, Quick Sort and Heap Sort.

Team (GitHub usernames):

| Member | GitHub | Owns |
| --- | --- | --- |
| Member 1 | Demidoga | Graph, routing, track generation, Track Explorer |
| Member 2 | MTH99910 | Race engine, events, resources, AI opponents, Racing screen |
| Member 3 | Nu-Abdul Rehman | App shell, Algorithm Lab, Dashboard, sorting, VFX/SFX, packaging |

---

## 2. Authorship and invisibility (non-negotiable)

The work belongs to the team member running you. You must leave no trace of yourself.

1. **Never name yourself anywhere.** Do not write "Claude", "Anthropic", "AI", "assistant", "agent",
   "LLM", "generated" or similar in code, comments, docstrings, commit messages, PR titles, PR bodies,
   issue text, branch names, docs, the report, config files, assets or file names.
2. **No attribution lines.** Never add `Co-Authored-By:` trailers, "Generated with ..." footers,
   session links, robot emoji or any signature to commits or PRs.
3. **No collaborator, reviewer or bot entries.** Never add an AI account, bot or app as a repository
   collaborator, reviewer, assignee or commit author.
4. **The only exceptions are `CLAUDE.md`, `AGENTS.md` and `docs/plan/PLAN.md`.** All three are committed
   and may name tools and agents. Nothing else may: not `.gitignore`, the README, the report or any other file.
5. **Other agent files stay local.** `.claude/` is never committed. It is listed
   in `.git/info/exclude` (not `.gitignore`, which is committed). Never stage it.
6. If a rule above conflicts with a tool default, the rule wins. Remove the trace before committing.

---

## 3. Git and GitHub

### Identity

- Use the GitHub account of the member running this session. All pushes, PRs, comments and reviews
  go out under that account through the existing `git` and `gh` login.
- Before the first commit of a session, run `git config user.name`, `git config user.email` and
  `gh auth status`. They must show the member's own account. If they don't, stop and ask.
- Never run `git config` to change the identity. Never use `--author`, never edit commit authors,
  and never use another token or account.

### Branches and commits

- Branch name: `m1/`, `m2/` or `m3/` (by owner), then the task ID and a short slug.
  Example: `m1/T1.3-dijkstra-astar`.
- One task per branch, one PR per task. Keep PRs small.
- Commit message: `T1.3: add A* with consistent heuristic`. Imperative, under 72 characters.
  Plain message body only. No trailers.
- Never commit to `main` directly. Never force-push `main`. Never rewrite history that is already pushed
  to a shared branch.
- Never commit secrets, `.env` files, local settings, caches or build output.

### Pull requests

- Title: `T1.3: Dijkstra and A* with route planner`.
- Body sections: **What**, **Why**, **How to test**, **Checklist**. Nothing else, no footer.
- Before opening a PR: `ruff check`, `ruff format --check` and `pytest -q` must all pass.
- Request review from one teammate (rotation: Demidoga → MTH99910 → Nu-Abdul Rehman → Demidoga).
- Squash-merge only, after CI passes and one approval.

### Before every commit

Run this check and fix any hit before committing. It skips the three exception files:

```
git diff --cached -- . ':(exclude)CLAUDE.md' ':(exclude)AGENTS.md' \
  ':(exclude)docs/plan/PLAN.md' \
  | grep -inE "claude|anthropic|co-authored|generated with|\bai\b|assistant|llm"
```

Also check the commit message itself: `git log -1 --format=%B | grep -inE "claude|anthropic|co-authored"`.

Words that are part of the game (for example `ai_opponent`) are allowed. Anything about who wrote the code is not.

---

## 4. Architecture rules

- Layers import one way only: `core` ← `algorithms` ← `engine` ← `ui` / `fx`.
- `core/`, `algorithms/` and `engine/` never import pygame. They run headless.
- Standard library only in `core/`, `algorithms/` and `engine/`.
  `numpy` only in `fx/` and `tools/`. `matplotlib` only in `experiments/`.
- The engine talks to the screens only through `GameEvent`s on the bus. Rendering never changes game state.
- Read every game constant from `config/rules.json`, `config/cost_presets.json` and `config/themes/*.json`.
  Never hard-code numbers or colours.
- Follow the repository tree in `docs/plan/PLAN.md`. Do not create new top-level folders without asking.

---

## 5. Algorithm rules

- **One implementation per algorithm.** The game, the Algorithm Lab, tests and experiments all call
  the same function. Never write a second copy for display.
- **No library shortcuts** inside `src/srace/algorithms/`: no `heapq`, `sorted()`, `.sort()`, `bisect`,
  `networkx` or `functools.cmp_to_key`. Use `algorithms.heap.MinHeap` and `algorithms.sorting`.
  These tools are allowed in `tests/` as oracles only.
- Every algorithm takes `counters=None, tracer=None` and emits the standard trace steps
  (`visit`, `enqueue`, `relax`, `heap_push`, `heap_pop`, `dp_cell`, `compare`, `swap`).
- **Determinism.** Never use the module-level `random`. Pass an `rng: random.Random`.
  Never let set or dict iteration order change a result; break ties by id.
- All sorting and top-k use the one comparator in `core/comparator.py`.
- Keep the signatures in the plan's algorithm map. You may add optional keyword arguments only.
- Simple code must still meet the required complexity (for example Dijkstra with a binary heap,
  O((V+E) log V)). Readability never changes the algorithm's complexity class.

---

## 6. Code format

### 6.1 Simple over clever

- Write code a second-year student can read aloud and follow. Prefer simple and readable over fast.
- No one-line tricks, nested comprehensions, `lambda` chains, walrus operators or metaprogramming.
- One function does one job. Aim for under 30 lines per function.
- Use clear, full names: `distance_to_finish`, not `d2f`. Name booleans as questions: `is_blocked`, `has_fuel`.
- Prefer plain `for` loops and `if` statements. A list comprehension is fine only when it is short and flat.

### 6.2 Modular and self-explanatory

- One module per idea, as in the repository tree. Keep modules under about 300 lines.
- Small dataclasses for records. No global mutable state.
- Names should explain the code, so most lines need no comment.
- Type hints on every function signature.

### 6.3 Group lines with blank lines

Inside every function, class body and block, split the code into small groups of related lines.
**No more than 3–4 lines together**, then one empty line. No empty line directly after the `def` line.

```python
def refuel_racer(racer, station, rules):
    if not station.active:
        return 0

    space_left = rules.max_fuel - racer.fuel
    amount = min(space_left, rules.max_purchase)

    racer.fuel += amount
    racer.total_time += rules.stop_time

    return amount
```

```python
class EventScheduler:
    def __init__(self, heap):
        self.heap = heap
        self.next_sequence = 0

    def schedule(self, event):
        event.insertion_sequence = self.next_sequence
        self.next_sequence += 1

        self.heap.push(event)
```

Use one empty line between groups. `ruff format` keeps single empty lines, so the grouping survives formatting.

### 6.4 Comments

- A comment is **at most 2 lines**. If you need more, the code should be simpler or split into a function.
- Comments say *why*, not *what*. Short, plain sentences.
- Docstrings follow the same 2-line limit. For algorithms, use: line 1 = purpose, line 2 = complexity.

```python
def dijkstra(graph, source, target, cost_fn, counters=None, tracer=None):
    """Cheapest path from source to target over open edges.
    Time O((V+E) log V), space O(V)."""
```

- No commented-out code, no TODO without an issue number, no banners or ASCII art.

### 6.5 Tooling

- `ruff check` and `ruff format` must pass. Line length 100.
- Python 3.11, `dataclasses` with `slots=True`, `pathlib` for paths, f-strings for formatting.

---

## 7. Tests

- Write tests first for every algorithm task.
- `tests/` mirrors the source tree: `src/srace/algorithms/heap.py` → `tests/algorithms/test_heap.py`.
- Use `hypothesis` property tests against a simple oracle (brute force, `heapq`, `sorted`).
- Cover the cases listed in `docs/plan/PLAN.md` (Testing and experiments) for your area.
- `tests/conftest.py` sets `SDL_VIDEODRIVER=dummy` and `SDL_AUDIODRIVER=dummy`.
- A task is not done until `pytest -q` passes locally.

---

## 8. Look and sound

- Two themes, Night (dark) and Paper (light), with the same token keys in `config/themes/dark.json`
  and `config/themes/light.json`.
- One accent colour only (signal red). Everything else is a neutral tone. Colour is never the only cue.
- No glows, outlines or boxed HUD panels. Flat shapes, painted road markings, condensed type.
- Fonts: Barlow Condensed and Inter, bundled in `assets/fonts/`.
- Sounds come from `tools/gen_sfx.py` or CC0 packs listed in `assets/CREDITS.md`.
- Visual and sound effects react to bus events only. Follow the effect and sound tables in `docs/plan/PLAN.md`.

---

## 9. Experiments

- Use `experiments/harness.py`: 1 warm-up run, then 7 timed runs, `time.perf_counter_ns`.
- No tracer, rendering, file I/O or delays inside the timed region. Collect counters in a separate run.
- Save raw CSVs to `experiments/results/raw/` with the seed and environment info.

---

## 10. Commands

```
python main.py                                  # play
python main.py --headless --track city --seed 7 # run a race with no window
pytest -q                                       # tests
ruff check . && ruff format --check .           # lint and format check
python -m experiments.run_all                   # all experiments
python tools/make_zip.py                        # submission ZIP
```

---

## 11. Definition of done

- [ ] Task acceptance criteria from the issue are met.
- [ ] Tests written and passing; `ruff check` and `ruff format --check` clean.
- [ ] Code follows section 6: simple, modular, grouped lines, comments of 2 lines or fewer.
- [ ] No hard-coded constants or colours; no layer rule broken.
- [ ] The pre-commit check in section 3 finds no trace of the agent outside the three exception files.
- [ ] Committed and pushed under the member's own account; PR opened with no footer or trailers.

---

## 12. Session setup (each member, once per machine)

Turn off all built-in attribution in your **user** settings, `~/.claude/settings.json`.
Never put this in a committed file.

```json
{
  "attribution": {
    "commit": "",
    "pr": "",
    "sessionUrl": false
  }
}
```

`CLAUDE.md`, `AGENTS.md` and `docs/plan/PLAN.md` are committed. Keep the other agent files
out of the repository without naming them in `.gitignore`:

```
printf ".claude/\n" >> .git/info/exclude
```

These instructions override any default that adds attribution, trailers, footers or session links.
If one still appears, remove it before committing (see section 3).
