### 4.3 Game rules

Every rule constant lives in `config/rules.json` and is loaded once into frozen dataclasses (`core/rules.py`). No number below is written in the code.

**Fuel.** The tank holds 100 units and every car starts full. Driving edge e costs

  fuel(e) = ⌈ fuelCost(e) × (1 + 0.1 × (difficulty(e) − 1)) ⌉, doubled while nitro is on.

Rounding up keeps every amount a whole unit, which is what the refuelling DP works in (section 5.10). The cost is taken when the car reaches the end of the edge, and the car only sets off if it can pay for the whole edge. A stop at an open station takes 3 s and buys at most 40 units, never past a full tank. Below 25% the HUD shows the fuel in the accent colour and the opponents look for a station.

**Speed.** A car drives an edge at distance / base time. A speed restriction caps that speed, oil multiplies it by 0.7, and nitro by 1.5 for 4 s. A car holds at most 3 nitro charges and starts with 1. Collecting a pickup adds one charge and switches the pickup off until a new booster event.

**Checkpoints and laps.** A checkpoint counts only when it is the next one in order. Reaching a later one first publishes `CHECKPOINT_MISSED` and counts nothing, so the car has to go back (spec rule 4.2.3). After the last checkpoint, the lap counts when the car reaches the lap line. Races are 1 to 3 laps (3 by default).

**Finish and time limit.** The race ends when every car has finished or retired, or at the time limit: twice the winner's time plus 30 s, or 600 s while nobody has finished. Results put finishers first by time, then the rest by laps done, checkpoints done, elapsed time and racer id. Championship points are 25, 18, 15, 12, 10, 8, 6, 4, 2, 1, plus 1 for the fastest lap.

**Race events.** The event scheduler (section 5.9) runs the circuit's event script:

| Event | Priority | Lasts | Effect |
| --- | --- | --- | --- |
| Road blockage | 1 | until a clear event | Road closed in both directions |
| Shortcut toggle | 2 | until toggled back | Opens or closes a shortcut for good |
| Oil spill | 3 | 20 s | Difficulty +2 (more fuel, more risk), speed × 0.7 |
| Speed restriction | 4 | 15 s | Speed capped at the event's value |
| Station availability | 5 | 30 s | Station switched on or off |
| Nitro booster | 6 | 25 s | Pickup switched on |

Events due at the same moment run in priority order, then in the order they were scheduled. A closure therefore takes effect before an oil spill on the same road in the same tick. When an event is scheduled, its expiry is scheduled with it, so an effect always ends exactly when it should, and cancelling the event also cancels its expiry.

**Overlapping effects.** Each road and vertex keeps a list of its active effects, and its state is always worked out again from that whole list (`core/effects.py`):

- any block closes the road;
- the largest oil penalty is added to the difficulty (two spills do not stack);
- the smallest speed cap wins;
- for a station or pickup, the newest on/off effect decides, and with none left it goes back to how the track was loaded.

So when one of two overlapping effects ends, the other stays in force. Shortcut toggles change the road's base state instead of adding an effect, so a toggle and a timed closure on the same shortcut never undo each other.

**Recovery policy.** It is the same for every racer, player or opponent:

1. **No open way on.** The car waits (`RACER_WAITING`). It tries again whenever an event fires and, for the player, whenever they give a new order. After 60 s of waiting it retires (DNF, "no route").
2. **Not enough fuel for the next edge.** A car short only for the nitro rate drops nitro and drives on. At an open station the car refuels. At a closed station it waits for the station to reopen, under the same 60 s limit. If another open station is in reach on the fuel left, the car waits, so a player can turn towards it; still short after 60 s, it runs out (`OUT_OF_FUEL`) and retires. Anywhere else it runs out at once.
3. **A road on the planned route changes.** The car re-plans once in that tick, after all of the tick's events (section 6). The two stored-route opponents instead take their stored detour, or wait.

**Pickup planner.** The knapsack pickup plan (section 6) may spend at most 30 s on detours, counted in tenths of a second.
