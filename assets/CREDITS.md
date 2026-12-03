# Credits

## Sounds and music

Every sound effect in `assets/sfx/` and every music loop in `assets/music/` is made by
`tools/gen_sfx.py` from oscillators, filtered noise and envelopes. No recorded or third-party
audio is used. Run `python -m tools.gen_sfx` to rebuild them; the output is the same every time.

## Libraries

| Library | Licence | Used for |
| --- | --- | --- |
| pygame-ce | LGPL 2.1 | Window, rendering, input and audio mixer |
| numpy | BSD 3-Clause | Sound synthesis in `tools/gen_sfx.py` |
