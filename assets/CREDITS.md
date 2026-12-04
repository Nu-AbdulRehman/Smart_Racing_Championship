# Credits

## Fonts

| File | Font | Licence |
| --- | --- | --- |
| `assets/fonts/BarlowCondensed-Bold.ttf` | Barlow Condensed Bold, The Barlow Project Authors | SIL Open Font License 1.1 (`assets/fonts/OFL-BarlowCondensed.txt`) |
| `assets/fonts/BarlowCondensed-SemiBold.ttf` | Barlow Condensed SemiBold, The Barlow Project Authors | SIL Open Font License 1.1 (`assets/fonts/OFL-BarlowCondensed.txt`) |
| `assets/fonts/Inter.ttf` | Inter, The Inter Project Authors | SIL Open Font License 1.1 (`assets/fonts/OFL-Inter.txt`) |

Sources: <https://github.com/jpt/barlow> and <https://github.com/rsms/inter>.

## Sounds and music

Every sound effect in `assets/sfx/` and every music loop in `assets/music/` is made by
`tools/gen_sfx.py` from oscillators, filtered noise and envelopes. No recorded or third-party
audio is used. Run `python -m tools.gen_sfx` to rebuild them; the output is the same every time.

| Folder | Files |
| --- | --- |
| `assets/music/` | `dashboard.wav`, `menu.wav`, `race.wav` |
| `assets/sfx/` race | `champion`, `checkpoint_1`-`3`, `countdown_high`, `countdown_low`, `crowd_cheer`, `engine_0`-`5`, `final_lap`, `fuel_low`, `lap_complete`, `nitro_end`, `nitro_pickup_1`-`3`, `nitro_start`, `oil_spill`, `out_of_fuel`, `race_finish`, `refuel_end`, `refuel_pour`, `refuel_start`, `reroute`, `road_blocked`, `road_cleared`, `shortcut_close`, `shortcut_open`, `speed_restriction`, `turbo_whine` |
| `assets/sfx/` Algorithm Lab | `lab_done`, `lab_relax_1`-`3`, `lab_swap_1`-`3`, `lab_visit_1`-`3` |
| `assets/sfx/` menus | `ui_back_1`-`3`, `ui_click_1`-`3`, `ui_hover_1`-`3` |

All sound files are `.wav`.

## Libraries

| Library | Licence | Used for |
| --- | --- | --- |
| pygame-ce | LGPL 2.1 | Window, rendering, input and audio mixer |
| numpy | BSD 3-Clause | Sound synthesis in `tools/gen_sfx.py` |
| matplotlib | Matplotlib License (BSD-style) | Experiment charts |
| pytest | MIT | Tests |
| hypothesis | MPL 2.0 | Property tests |
| ruff | MIT | Lint and format |
