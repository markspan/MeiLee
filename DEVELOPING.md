# Developing The Adventures of Mei Lee

How the game is put together, for anyone changing it. The player's guide is
the [README](README.md).

Everything in the game is its own: the rooms and the story are text files
in the package, and the figures, tiles, backdrops, the scroll's script,
sounds and jingles are drawn and synthesised by code. No data files from
anywhere else are needed.

## Setting up

```bash
pip install -e .[dev]                 # Python 3.11+, numpy, pygame-ce, pytest, ruff
python -m MeiLee
```

With Miniconda on Windows:

```bat
conda create -n meilee python=3.12 numpy
conda activate meilee
pip install -e .[dev]
python -m MeiLee
```

Options: `--scale X` (window size; the default fits your screen),
`--room NAME` (start in another room), `--rooms FILE` (play or edit another
room file), `--config FILE`, `--set section.key=value`,
`--write-config FILE`, `--screenshots DIR` (F12 saves a screenshot),
`--edit [ROOM]` (the level editor).

## How the game is drawn

The rules work in world units: the picture is 320 x 200 units, a room is
40 x 22 tiles of 8 units, and logic runs at a fixed 50 Hz. Pixels only
appear when drawing: `screen.detail` (default 4) is pixels per unit, so the
game draws at 1280 x 800 and fits its window to the screen.

* **Backdrops** are painted per room theme (day, dusk, snow, night, caves,
  ice caves, temple halls) with layered mountains, haze, clouds, stars,
  crystal light and lit paper windows. Soft layers are painted at quarter
  size and smoothed up; crisp shapes are drawn at full size.
* **Tiles** are drawn per theme with bevelled bricks, grass, snow, moss or
  frost on exposed tops, and bamboo, rope or lacquered ladders.
* **Figures** are rigged skeletons (`poses.py`) dressed in lit capsules,
  ellipses and polygons (`figures.py`) and rendered to pixel art
  (`raster.py`): rasterised above the final resolution, shaded, reduced to
  four tones per material, with contact shadows where limbs overlap and a
  coloured outline. Runs and walks are eight-frame cycles; punches, kicks,
  wind-ups and knock-downs have their own frames; hair, sashes, cloaks,
  capes and plumes trail and sag with the movement.
* **The title scroll** (`scroll.py`) drops its roller, unrolls and lets the
  story from `data/story.txt` drift up the paper in a broad-pen script
  drawn by code, letter by letter (`script.py`). In the story file `#`
  starts a heading, `!` a line in red ink, `;` a comment; paragraphs are
  wrapped to fit.

Check changes to figures and scenery by rendering them and looking at the
picture, not only by running the tests.

## Configuration

Every tunable value is in `MeiLee/config.py`: typed sections, each field
with a description and unit. Values are layered: defaults, a TOML file,
then `--set` overrides. `python -m MeiLee --write-config all.toml` writes
every setting with comments.

## Rooms

The forty rooms are in `MeiLee/data/rooms.txt`, one block per room: a
`[key]` line, settings (name, theme, exits, which gate groups it unlocks)
and a 40 x 22 tile map between bars. The legend is at the top of the file.
Rooms sit on an 8 x 6 grid that the game works out from the exits. Edit the
file by hand or with `python -m MeiLee --edit`; the editor writes it back
exactly as it reads it.

Gates come in thirteen groups, `A` to `N` without `H` (which is the
ladder). A group opens when every room listing it in `unlocks` has given up
all its seals.

```
python -m MeiLee.levelcheck
```

checks that the game can be finished: starting with every gate shut, it
collects the seals Mei Lee can reach, opens the gates that earns, and
repeats until every seal is gathered and the Warden is in reach. The tests
run the same check, plus `level.validate` (exits that line up, rooms that
fit the grid, gates that can open, figures with room to stand).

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
  data/story.txt  the backstory on the title scroll
tools/
  readme_shots.py  stages and saves the README's screenshots
```

The rules (`world.py`, `physics.py`, `level.py`, `animation.py`) never
import pygame, so they are tested headless.

## Tests

```bash
ruff check .
pytest -q
```

The tests run headless. Besides unit tests of the rules, they play through
real rooms with the real physics (clearing the first room by hand, jumping
the spike pits, climbing a shaft into the room above) and soak every room
with random input to check nobody ends up inside a wall.

## Screenshots

The README's pictures in `docs/images` are staged from the real game:

```bash
python tools/readme_shots.py
```

Each scene starts a game in a room, places Mei Lee and her foes, plays a
few moments and saves the frame. The cast banner and the portraits draw the
figures at 10 pixels per unit on the game's own backdrops and tiles, with
the title in the scroll's hand. Name scenes to make only those, for example
`python tools/readme_shots.py cast portraits`. Run it again after changing
how the game looks.
