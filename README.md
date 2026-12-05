# The Adventures of Mei Lee

A martial-arts platformer in Python and pygame. Mei Lee climbs a mountain
monastery of forty screens, from the riverside foothills through caves,
storehouses and temple halls to the snowy peaks, gathering the jade seals
that open its gates and fighting her way up to the Warden on the summit.

Everything in the game is its own: the rooms are a text file in the
package, and the figures, tiles, backdrops, sounds and jingles are drawn and
synthesised by code. No data files from anywhere else are needed.

The game draws at 1280 x 800 (the world is 320 x 200 units, four pixels
each; `screen.detail` changes that) and fits its window to your screen.
Backdrops are painted per room theme (day, dusk, snow, night, caves, ice
caves, temple halls) with layered mountains, haze, clouds, stars, crystal
light and lit paper windows; tiles are drawn per theme with bevelled
bricks, grass, snow, moss or frost on exposed tops, and bamboo, rope or
lacquered ladders.

The characters are rigged skeletons dressed in lit 3D-style shapes and
rendered to pixel art: rasterised above the final resolution, shaded, then
reduced to four tones per material, with contact shadows where limbs
overlap and a coloured outline. Runs and walks are eight-frame cycles;
punches, kicks, wind-ups and knock-downs have their own frames; hair,
sashes, cloaks, capes and plumes trail and sag with the movement.

## The title scroll

The title screen tells the backstory on a hanging scroll: the roller drops,
the scroll unrolls, and the story drifts slowly up the aged paper in a
handwritten broad-pen script (drawn by code, letter by letter, in
`MeiLee/script.py`). The text itself is `MeiLee/data/story.txt`; edit it
freely, it is wrapped to fit.

## How to play

* **Jade seals** lie about every room. When a room has given up all its
  seals, it helps open a set of **gates** somewhere in the monastery (red
  lacquered bars, thirteen groups marked A to N in the room file). A gate
  set opens once every room that unlocks it is cleared, so the way up opens
  step by step; the last gate, to the summit, needs the whole upper
  monastery.
* **The map** (hold M or Tab, or pause) shows the rooms found so far in
  their colours, their unexplored neighbours, seals left, and in red the
  ways still barred by a gate.
* **Crows** are quick, masked fighters with a staff. They follow Mei Lee up and
  down ladders and swing high: duck under the swing.
* **Golems** are slow stone guardians that stay on their own floor and punch
  low: ducking does not help, hit them first or keep away.
* **Hazards**: spikes, flame vents that burn in turn, and sliding blades.
  Enemies that blunder into them are knocked down too.
* **The Warden** waits on the summit and throws discs, high and low in turn:
  duck under the high ones, jump the low ones, then close in.
* A long fall costs a life, as does every blow that lands. Extra lives come
  every 5000 points.

| Key | Action |
|---|---|
| Arrows / WASD | run, jump (up), duck (down), climb ladders and vines |
| Ctrl / Space | punch when standing; **flying kick** when moving or in the air |
| M / Tab | hold to see the map |
| P | pause (with the map) |
| Esc | back to the title / quit |

A punch does 1 damage and keeps Mei Lee in place; a flying kick does 2 and
carries her forward about 45 pixels. Jumps can be steered in the air.

## Running it

```bash
pip install -e .                      # Python 3.11+, numpy, pygame-ce
python -m MeiLee
```

With Miniconda on Windows:

```bat
conda create -n jade python=3.12 numpy
conda activate jade
pip install -e .
python -m MeiLee
```

Options: `--scale X` (window size; the default fits your screen), `--room NAME`
(start in another room, handy for testing), `--config FILE`, `--set section.key=value`, `--write-config FILE`,
`--screenshots DIR` (F12 saves a screenshot).

## Level editor

```bash
python -m MeiLee --edit            # or --edit ROOM to start in that room
```

The room is shown as it looks in the game. Pick a tile or a figure in the
palette, or type its map character, and paint with the mouse:

| Input | Action |
|---|---|
| left drag / right drag | paint / erase |
| middle click (or Alt + click) | pick the tile under the mouse |
| Shift + drag | fill a rectangle |
| `# = H ^ o v b c g W P`, `A-G`, `I-N`, or 1-0 | choose what to paint |
| Ctrl + arrow | go to the room that way |
| Ctrl + Shift + arrow | make a new room that way, or link the room already there |
| F2 / T / U | rename the room, change its theme, set the gates it unlocks |
| F4 / F1 | grid / help |
| F5 | check that the game can still be finished |
| F9 | play-test from the mouse position, unsaved changes included |
| Ctrl+Z / Ctrl+Y / Ctrl+S | undo / redo / save |

Edges that lead to another room are kept in step with it (walls, gaps and
ladders), problems the game's checks find are listed as you work, and the
mini map jumps to any room. `--rooms FILE` edits or plays another room file.

## Configuration

Every tunable value is in `MeiLee/config.py`: typed sections, each
field with a description and unit. Values are layered: defaults, a TOML
file, then `--set` overrides. `python -m MeiLee --write-config all.toml`
writes every setting with comments.

## Rooms

The forty rooms are in `MeiLee/data/rooms.txt`, one block per room: a
`[key]` line, settings (name, theme, exits, which gate groups it unlocks)
and a 40 x 22 tile map between bars. The legend is at the top of the file.
Rooms sit on an 8 x 6 grid that the game works out from the exits.

```
python -m MeiLee.levelcheck
```

checks that the game can be finished: starting with every gate shut, it
collects the seals Mei Lee can reach, opens the gates that earns, and repeats
until every seal is gathered and the Warden is in reach. The tests run the
same check, plus `level.validate` (exits that line up, rooms that fit the
grid, gates that can open, enemies with room to stand).

## Code

```
MeiLee/
  level.py      tile legend, room file format, validation
  physics.py    bodies on tiles: gravity, walls, one-way platforms, ladders
  world.py      the rules: Mei Lee, enemies, hazards, seals, gates, rooms (no pygame)
  animation.py  which pose and frame a figure shows (pure)
  poses.py      skeletons: joint angles to joint positions, run and walk cycles, cloth
  raster.py     lit shapes to pixel art: tones, contact shadows, outlines
  figures.py    Mei Lee, the Crow, the Golem and the Warden: costumes and moves
  scenery.py    backdrops, tiles, seals, flames and blades for every theme, at any detail
  render.py     frames: playfield, status line, map, title and ending
  scroll.py     the title's hanging scroll and its drifting story
  script.py     the handwritten broad-pen script, every letter as pen strokes
  editor.py     the visual level editor
  audio.py      sound effects and jingles synthesised with numpy
  levelcheck.py can the game be finished?
  config.py     every setting, TOML layering, generated documentation
  font.py       the game's 5x7 pixel font
  app.py        window, fixed-timestep loop, scenes
  data/rooms.txt  the forty rooms
  data/story.txt the backstory on the title scroll
```

## Tests

```bash
pip install -e .[dev]
ruff check .
pytest -q
```

The tests run headless. Besides unit tests of the rules, they play through
real rooms with the real physics (clearing the first room by hand, jumping
the spike pits, climbing a shaft into the room above) and soak every room
with random input to check nobody ends up inside a wall.

## History

This repository started as a port of an old commercial game. It has been
turned into this original game; the earlier code is in the git history
(commit `1976a66`).

## License

GNU General Public License v2 or later (see `LICENSE`).
