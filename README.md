# Bruce Lee, in Python

A pygame version of *Bruce Lee*, written by Ron J. Fortier and published by
Datasoft for the Commodore 64 in 1984. It is an ordinary Python game (typed
data classes, rules in plain code, a fixed-timestep loop), not an emulator.
Formats and rules come from reverse-engineering the original cassette.

The repository contains **no data from the original**. Rooms and character
sets are decoded at start-up from your own copy of the tape image.

> **Copyright.** The game is a 1984 commercial release and is still under
> copyright. That's why the data stays on your tape.

## Status: early (v0.1)

| Part | State |
|---|---|
| Tape decoding (KERNAL + both turbo files), start-up relocation | done, verified |
| All 20 rooms, 4 character sets | done, verified against the running original |
| Room colours | first room's colours for all rooms (band records not decoded) |
| Player: run, jump, leap, climb, duck, punch, kick, falls | run speed, hop, leap and punch timing measured on the original; rest estimates |
| Ninja and Yamo | simple approach-and-strike behaviour in spirit |
| Terrain (floors, climbable meshes) | **inferred from pixels**, not yet the original's rules |
| Room links | the original's exit tables (destination room and entry point per exit) |
| Lanterns (90) | the original's tables; collected for 125 points, cell replaced |
| Hazards | the original's character set; knock the player down |
| Passages opened by lanterns, traps, the ending | not yet (located, see docs) |
| Sprite images (210) | decoded and verified; player drawn with measured poses (stand, run, jump, leap, punch, duck) |
| Ninja and Yamo | drawn from the tape; entry times, speeds and poses measured in room 0 |
| Kick and knock-down poses | not identified yet (punch / stand used) |
| Sound | not yet |

See `docs/reverse-engineering.md` for what is known and the open questions.

## Quick start

```bash
pip install -e .                      # Python 3.11+, numpy, pygame-ce
python -m brucelee "path/to/Bruce Lee (1984)(Datasoft).tap"
```

With Miniconda on Windows:

```bat
conda create -n brucelee python=3.12 numpy
conda activate brucelee
pip install -e .
python -m brucelee C:\path\to\BruceLee.tap
```

Or set `BRUCELEE_TAP` and run `python -m brucelee`. Options: `--scale N`,
`--config FILE`, `--set section.key=value`, `--write-config FILE`,
`--screenshots DIR` (F12).

| Key | Action |
|---|---|
| Arrows / WASD | run, jump (up), duck (down), climb |
| Ctrl / Space | punch when standing, kick when moving |
| P | pause |
| Esc | back to title / quit |

## Configuration

Every tunable value is in `brucelee/config.py`: typed sections, each field
with a description, unit and origin (`estimate` where the original's value
is not measured yet). Values are layered: defaults, a TOML file, then
`--set` overrides. `python -m brucelee --write-config all.toml` writes every
setting with comments.

## Code

```
brucelee/
  tape.py      .tap decoding: pulses, turbo framing, both files
  image.py     game memory after loading and the start-up relocation
  assets.py    character sets and rooms (the original's data formats)
  sprites.py   sprite images, animation states, actors
  animation.py which pose a figure shows (pure)
  terrain.py   floors and climbable cells (provisional: inferred from pixels)
  world.py     rules: bodies, player, enemies, rooms, scoring (no pygame)
  render.py    rooms via numpy, text, placeholder figures
  font.py      the port's own 5x7 font (the original uses the C64 ROM font)
  config.py    every setting, TOML layering, generated documentation
  app.py       window, loop, title and play scenes
tools/re/      development only (needs `pip install -e .[re]`):
  harness.py   minimal C64 on py65 to run the original as ground truth
  verify.py    checks the decoders against the running original
  disasm.py    6502 disassembly; vicshot.py screen pictures
docs/          reverse-engineering notes
```

## Tests

```bash
pip install -e .[dev]
BRUCELEE_TAP=path/to/BruceLee.tap pytest -q
python tools/re/verify.py path/to/BruceLee.tap     # slow: runs the original
```

## License

GNU General Public License v2 or later (see `LICENSE`), covering this code
only, not the original game or anything decoded from the tape.
