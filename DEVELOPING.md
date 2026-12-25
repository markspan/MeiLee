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

Run from the source, the editor saves the game's own rooms. A built program
unpacks itself into a temporary folder that is deleted when it stops, so it
keeps the player's map in `rooms.txt` next to itself instead: `--edit` makes
that file as a copy of the built-in rooms, and the game plays it whenever it
is there. `--rooms` comes before both. A file that does not parse or fails
`level.validate` is reported in a window, left as it is, and the built-in
rooms are played. `level.program_folder` tells the two cases apart.

## How the game is drawn

The rules work in world units: the picture is 320 x 200 units, a room is
40 x 22 tiles of 8 units, and logic runs at a fixed 50 Hz. Pixels only
appear when drawing: `screen.detail` (default 4) is pixels per unit, so the
game draws at 1280 x 800 and fits its window to the screen.

* **Backdrops** are painted per room theme (day, dusk, snow, night, caves,
  ice caves, temple halls, rainy mist) with layered mountains, haze, clouds, stars,
  crystal light and lit paper windows. Soft layers are painted at quarter
  size and smoothed up; crisp shapes are drawn at full size. Some open-air
  rooms get a smoking volcano among the far mountains
  (`backdrop.volcano_chance`).
* **Backdrops move** (`ambience/`). A room is kept in layers: the sky, the
  land in front of it (mountains and haze) and the tiles. Clouds and
  volcano smoke drift between the sky and the land; birds (bats at night),
  falling snow, cave spores, temple dust, pulsing crystals and flickering
  windows sit between the land and the tiles, so nothing ever covers the
  playfield. Everything that moves is a pure function of the time and the
  room's seed, so any moment can be drawn again. The `[backdrop]` settings
  tune it all, and `backdrop.animate = false` keeps the backdrops still.
* **Tiles** are drawn per theme with bevelled bricks, grass, snow, moss or
  frost on exposed tops, and bamboo, rope or lacquered ladders. Rooms can
  choose their brickwork (`bricks`: ashlar, rubble, large blocks,
  herringbone) and grass (`grass`: tufts, flowers, reeds, clover); climbing
  nets (`%`) and vines (`~`) climb exactly like ladders (`H`). `backdrop`
  sets what stands behind an open-air room: `mountains` (the default),
  `temple` far off on a peak, or a scene close behind the room (a vista,
  `vistas/`): `great-temple` (the summit: a hall with lanterns and two
  pagodas), `bamboo` (a grove in three depths with shafts of light),
  `waterfall` (cliffs, a fall into a misty pool and a stream), `rice-terraces`
  (a hill of flooded paddies and a farmhouse), `river` (a junk under sail,
  a ferry, willows and a pagoda), `city-wall` (a wall over the hills and a
  gate tower) and `lake-pavilion` (a moon bridge, a zigzag walk to a
  pavilion, lotus). Waterfalls run and water glints (`backdrop.waterfall_speed`,
  `backdrop.glints`). A new vista is a painter in `vistas.VISTAS` and its name
  in `level.BACKDROPS`; a test paints every one in every open-air theme. In
  the editor F8 shows them all as pictures of the room.
* **The river** has painters of its own (`riverside.py`: `village`, `marsh`,
  `willows`, `meadow`), and water that is drawn afresh every frame over all
  that stands in it (`waterside.Water`): a mirror of the picture above it cut
  into strips that sway, a tint that deepens, glints, rain rings and the
  punt's wake. The theme `mist` is grey and rains.
* **Interiors** (`interiors/`) are the inside counterpart of the vistas:
  every cave and hall has a scene of its own, chosen with the same `backdrop`
  setting. Caves and ice caves: `crystal-cave`, `sunken-lake`, `hot-springs`,
  `quarry-works`, `smelter`, `frozen-fall`. Temple halls: `scroll-library`,
  `sealed-archive`, `kitchen`, `founders-shrine`, `great-bell`, `granary`,
  `sleeping-quarters`, `bath-hall`, `moon-windows`, `quiet-cells`,
  `audience-hall`, `incense-hall`, `weapon-hall`. A painter draws with a
  `Brush` that measures in units, pushes the scene back with `Brush.veil`, and
  returns an `Interior` saying where lamps flicker, steam and sparks rise and
  water or metal runs; `ambience` moves them. Do not paint ladders, bright
  flames near the floor or anything else a player could take for the real
  thing. A new scene is a painter in `CAVES` or `HALLS` and its name in
  `level.CAVE_BACKDROPS` or `level.HALL_BACKDROPS`. `mountains`, the default,
  gives a plain cave or hall.
* **The ending** (`ending/`, `village.py`): 42 shards of jade, one for every
  hall, lock into the great seal, the day breaks, and the seal's light brings
  Mei Lee's village back to life; the evening ends in fireworks and the final
  score. `Cues` holds the timing (the `[ending]` settings) and names the
  sounds that are due; every picture is a pure function of the time. The
  villagers are ordinary rigged figures with a `FigureDrawer` of their own.
  Fire skips to the next part.
* **Figures** are rigged skeletons (`poses.py`) dressed in lit capsules,
  ellipses and polygons (`figures/`) and rendered to pixel art
  (`raster.py`): rasterised above the final resolution, shaded, reduced to
  four tones per material, with contact shadows where limbs overlap and a
  coloured outline. Runs and walks are eight-frame cycles; punches, kicks,
  wind-ups and knock-downs have their own frames; hair, sashes, cloaks,
  capes and plumes trail and sag with the movement. Golems are drawn 1.45
  times bigger through `figures.Scaled`, a canvas that scales every shape
  about the feet, so their drawing code keeps its own measurements.
* **The title scroll** (`scroll.py`) drops its roller, unrolls and lets the
  story from `data/story.txt` drift up the paper in a broad-pen script
  drawn by code, letter by letter (`script.py`). In the story file `#`
  starts a heading, `!` a line in red ink, `;` a comment; paragraphs are
  wrapped to fit.

Pictures without transparency are made with `raster.opaque`, never with a plain
`pygame.Surface(size)`. A plain one takes the window's format, which on a Mac
has an alpha channel; blending a layer onto it leaves that channel at nought,
and every figure drawn on top then shows as a filled box. Windows and Linux do
not show this, so `tests/test_opaque.py` imitates a Mac's window.

Check changes to figures and scenery by rendering them and looking at the
picture, not only by running the tests.

## Configuration

Every tunable value is in `MeiLee/config.py`: typed sections, each field
with a description and unit. Values are layered: defaults, a TOML file,
then `--set` overrides. `python -m MeiLee --write-config all.toml` writes
every setting with comments.

## Rooms

The fifty rooms are in `MeiLee/data/rooms.txt`, one block per room: a
`[key]` line, settings (name, theme, exits, which gate groups it unlocks)
and a 40 x 22 tile map between bars. The legend is at the top of the file;
besides the scenery and the figures it places crates (`x`), barrels (`k`),
books on lecterns (`s`), peaches (`f`) and paper charms (`a`).
Rooms sit on an 8 x 7 grid that the game works out from the exits. Edit the
file by hand or with `python -m MeiLee --edit`; the editor writes it back
exactly as it reads it.

Gates come in fourteen groups, `A` to `O` without `H` (which is the
ladder). A group opens when every room listing it in `unlocks` has given up
all its seals and hidden jade.

The bottom row of the map is the river. A room with water (`w`) has one
mooring (`m`), where the punt waits when Mei Lee comes on foot; hiding places
hold jade (`h`) or nothing (`n`) and look alike. The punt only goes left
(`river.punt_reach`), falling in costs nothing, and in these rooms fire
searches and never fights (`Game.peaceful`). A piece of jade is held up
(`Mode.TROPHY`) before the gates are looked at.

A waypoint (`p`) takes over from the start marker as soon as Mei Lee enters its
room (`Passage.enter`); the last one she came to counts. There is one in the
Mountain Gate and one in the Temple Approach, the only way up to the summit, so
a life lost to the Warden does not cost the whole climb.

Four blocks do something of their own (`blocks.py`, the `[blocks]` settings):
drums (`d`) throw Mei Lee up when she lands on them, crumbling ledges (`-`)
drop away under any figure and come back, ice (`i`) lets her gather and lose
speed only slowly, and icicles (`j`) fall when she comes under them. The view
of the room (`RoomView`) turns a crumbling ledge into a platform or air, so
the physics never hears of it. Lanterns (`l`) only give light.

Rooms with the same `persist` name keep their foes: leaving one stores its
foes where they are, with the damage they have taken and those still to
appear, and coming back finds them there. When Mei Lee goes sideways into
another room of the same name, every awake foe follows her in through the
edge she used, after the time it needs to walk to that edge
(`enemies.follow_delay` at the least). Statues stay put. The summit is
three such rooms (`summit-west`, `summit`, `summit-east`): the Warden
starts in the middle and the battle music plays in all three.

The Warden (`world/warden.py`) fights in acts. `enemies.warden_acts` holds one
string per act, its figures separated by spaces, and each figure is a word of
beats: `h` and `l` (fireball high, low), `p` (pounce) and `r` (rain of fire).
Changing the choreography is changing those strings; a new kind of beat needs
its wind-up in `Warden._next_beat`, what it does in `Warden.release`, and
poses in `animation.enemy_pose`. A figure goes on whatever happens to him
(`Dance.dancing`) and ends in `Mode.DAZED`, when blows count
`enemies.warden_open_damage` times. His strength is shared out over the acts
(`act_top`): no blow reaches past the end of an act, and he never mends past
the beginning of one. A fireball that meets Mei Lee's fist (`Foes.return_fire`)
becomes a danger to her foes and ends the figure he is dancing. When he faces
the other way, `Dance.turning` runs from 1 to 0 in `enemies.warden_turn`
seconds; he waits for it, and the picture follows it: the front is narrowed
and flipped (`animation.turned_front`), then his long body, drawn as the
figure `warden_turn`, comes round with the tail last.

When the Warden has less than a quarter of its strength left
(`enemies.chariot_call`), the war chariot is called in from whichever of the
three it is in, even if Mei Lee has never been there.

Every `game.blows_per_life` blows cost Mei Lee one of her `game.lives` and put
her back at the last waypoint, or the start marker (in a play-test, where the test began). The
world stays as she left it: seals, gates, crates, score, and the summit's
foes with their damage.

Crates and barrels are props: solid tiles (Mei Lee can stand on them) until
a blow smashes a crate or sends a barrel rolling, which the room remembers.
They must stand on a floor and not right beside a ladder, and the
completability check counts them as cleared away, since Mei Lee can always
remove them. What a crate holds is drawn by lot from its room and place, so
it is always the same (the chances are in the `[items]` settings). Books
show the pages of `MeiLee/data/chronicle.txt` in the order they are found;
the tests check that there is a page for every book. The first is the
ferryman's, in the bothy where the game begins.

```
python -m MeiLee.levelcheck
```

checks that the game can be finished: starting with every gate shut, it
collects the seals Mei Lee can reach, opens the gates that earns, and
repeats until every seal is gathered and the Warden is in reach. The tests
run the same check, plus `level.validate` (exits that line up, rooms that
fit the grid, gates that can open, figures with room to stand).

The level check also plays a jump over every spike pit up to four tiles
wide, from each side with room to run up, with the game's own rules, and
lists the pits that cannot be crossed: a ceiling too low to jump under, or a
net beside the pit that Mei Lee grabs instead of jumping. Spikes and blades
need headroom for a full jump (seven free rows above the floor, shut gates
counted as ceiling); it lists those that lack it, and they should go. Blades
turn back by themselves a few tiles before a low doorway
(`hazards.blade_clearance`). It lists foes walled in where Mei Lee never
comes, and places on the river from which she could not get on. The editor's
F5 runs all these checks.

## Foes

Each kind of foe has its own way of fighting: a `Tactics` of its own
(`world/crow.py`, `golem.py`, `terracotta.py` and `warden.py`). They share one
way of getting about, the `Footwork`. When a Crow, Golem, archer or the
Warden is not on Mei Lee's floor (the floor she stands on, or is above,
that it could walk to from where it stands), it plans a route to that floor
(`Footwork.follow_route`) with `routes.Planner`, on the room as foes see it
(the sealed `RoomView`). The planner knows only the moves the kind has
(`Footwork._moves`):

* everyone walks, and kicks a standing barrel out of its way (Golems roll
  it) when kicking is switched on (`enemies.kick_every`,
  `enemies.golem_barrel_every`);
* Crows climb ladders, nets and vines;
* Crows, archers and the Warden hop (`enemies.hop_jump`, `hop_speed`) and
  step or hop down no more than `enemies.hop_drop` tiles;
* Golems leap, weighing `enemies.golem_leap_choices` sideways speeds, and
  drop off ledges of any height.

Places are tile columns on floor rows where the foe's body fits. Hops,
leaps, drops and climbs are played out with the game's own physics, so a
planned hop lands where the real one will, and one that would graze spikes
on the way is no way at all. The search (A* by time, at most
`enemies.route_search` places) gives the quickest way; the foe follows it
leg by leg, lining up exactly with the place it hops, leaps or climbs from,
and plans again every `enemies.route_every` seconds or as soon as it is off
the route (knocked back, say). On Mei Lee's floor the kind's own ways take
over again, so a foe's blows and its rhythm are as before: hops still keep
`enemies.hop_every` apart and leaps `enemies.golem_leap_every`.

The planner works out the ways on from a place only when a search gets
there, and keeps them until the room changes (a crate smashed, a barrel
rolled, a gate opened); a search that finds no way is remembered for as long.
Each kind may work out at most `enemies.route_work` new places a tick, so a
long first search is spread over a few ticks instead of stalling one (the
foe keeps to its old ways meanwhile).

Flames and blades come and go, so they are not part of a route. Walking
foes wait beside a vent from the moment it is set off until its flame has
burnt out (`Hazards.vent_hot`, `flame_ahead`), do not follow a blade
sliding away from them, and when a blade comes at them
(`enemies.blade_wary`) they hop or leap over it if they land safely, or
back away (`Footwork.dodge_blade`). The Warden and the chariot take no harm
from either. The chariot does not plan: it races wall to wall.

## Code

```
MeiLee/
  the rules (no pygame)
    level/        the tile legend, rooms and their file format, checks that they fit together
    physics.py    bodies on tiles: gravity, walls, one-way platforms, ladders
    world/        the game as it is played: see below
    routes.py     how foes plan their way to Mei Lee with the moves they have
    river.py      the punt, and the jade hidden along the banks
    blocks.py     drums, crumbling ledges, ice and icicles
    items.py      crates, barrels, books and treasures
    animation.py  which pose and frame a figure shows
    levelcheck.py can the game be finished?
    config.py     every setting, TOML layering, generated documentation
  figures
    poses.py      skeletons: joint angles to joint positions, run and walk cycles, cloth
    raster.py     lit shapes to pixel art: tones, contact shadows, outlines
    figures/      a module per figure: costume and moves; the cast; the cached drawer
  scenery
    palette.py    each theme's colours, and helpers to mix and shade them
    scenery/      backdrops, tiles, and the seals, flames and blades, for every theme
    vistas/       scenes standing close behind a room: temple, bamboo, waterfall, ...
    interiors/    scenes behind the caves and halls: crystals, a smelter, the library, ...
    riverside.py  scenes along the river: the village, the marsh, the willows, the meadows
    waterside.py  the water, the stilts and rails, and the hiding places
    ambience/     what moves in the backdrops: clouds, birds, smoke, snow, water, lamps, ...
    props.py      crates, barrels, lecterns and treasures
    blockart.py   drums, crumbling ledges, ice, icicles and lanterns
    bursts.py     splinters, leaves, sparkles, points: what flies about for a moment
  the picture
    render/       frames, from painters: room, river, action, status bar, map, scenes
    ending/       the ending in two acts, its cues, and the great seal
    village.py    Mei Lee's village and its people
    scroll.py     the title's hanging scroll and its drifting story
    script.py     the handwritten broad-pen script, every letter as pen strokes
    font.py, text.py  the 5x7 pixel font, and words drawn in it
    icon.py       the game's icon at every size
  sound
    audio.py      sound effects and jingles synthesised with numpy; plays the music
    music.py      music composed by code, one style per theme and occasion
  the program
    app.py        window, fixed-timestep loop, scenes
    editor/       the visual level editor: see below
  data/
    rooms.txt     the fifty rooms
    story.txt     the backstory on the title scroll
    chronicle.txt the eleven pages found in books
tools/
  readme_shots.py  stages and saves the README's screenshots
packaging/
  build.py      compiles the standalone programs with Nuitka
  launch.py     the script Nuitka compiles (runs MeiLee.__main__)
  check.py      starts a finished program to see that it plays and edits
```

A package's `__init__.py` names what the rest of the game may use; private
names (`_like_this`) stay inside their module. New subpackages go in the
`packages` list of `pyproject.toml`.

**`world/`** keeps the state apart from the rules. `state.py` holds plain
data (`GameState`, `Player`, `Enemy`, ...), `view.py` the room as bodies meet
it. `Game` ties together one `System` for each part of the rules and runs
them in order, one tick at a time:

| System | Module | Its part |
| --- | --- | --- |
| `game.hero` | `hero.py` | Mei Lee: running, jumping, climbing, fighting, being hurt |
| `game.voyage` | `voyage.py` | the punt, swimming, searching for jade, holding it up |
| `game.foes` | `foes.py` | foes appear, take blows, fall and get up; their bolts and fire |
| `game.footwork` | `footwork.py` | how foes get about: walk, hop, climb, follow a route |
| `game.hazards` | `hazards.py` | spikes, flame vents and blades |
| `game.contraptions` | `contraptions.py` | drums, crumbling ledges, ice and icicles |
| `game.goods` | `goods.py` | crates, barrels, treasures and books |
| `game.locks` | `locks.py` | seals and gates |
| `game.passage` | `passage.py` | from room to room, and who follows |

What a kind of foe does with its turn is a `Tactics`: `think` when it is free
to act, `release` when a wind-up ends, `lands`, `reels` and `falls`. `traits.py`
holds the numbers that differ between kinds. A new foe is a `Kind`, its
`Traits`, a `Tactics`, its `Moves`, and a figure.

**`editor/`** keeps the map apart from the window. `Document` holds the rooms
being edited with undo, painting and the checks, and never draws. `Editor`
(`window.py`) turns keys and mouse into changes to the document; the canvas,
the bars, the side panel and the overlays are a `View` each. `catalogue.py`
says which blocks there are and what they are for: a new block needs an entry
there to appear in the panel (a test insists on it).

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

## Standalone programs

The *Build executables* workflow (`.github/workflows/build.yml`) compiles
the game with [Nuitka](https://nuitka.net) into programs that need no
Python: `MeiLee-windows-x64.exe` (one file) and `MeiLee.app` for macOS on
Apple chips (`arm64`) and Intel (`x64`), zipped. Start it from the Actions
tab with *Run workflow* and download the programs from the run's page. For a
release, set the version in `pyproject.toml` and push a tag with the same
number, such as `v0.3.0`: the workflow attaches the programs to a release for
that tag. The programs are not code-signed (the Mac ones only "ad hoc", which
an Apple chip insists on).

The macOS builds are optional: when one fails, or GitHub has no Mac free for
it, the others and the release go ahead without it (*Re-run failed jobs* on
the run's page tries again). The end of a failed build's log is on the run's
summary page, and the whole log is among its downloads.

`packaging/check.py` tries a finished build the way the workflow does, before
anything is uploaded: it starts the game and the editor for a few seconds
without a window, and checks that the editor puts `rooms.txt` next to the
program (next to `MeiLee.app`, not inside it).

The icon is drawn by `MeiLee/icon.py`: a flying kick before the great seal,
simpler the smaller it is. The game's windows wear it, and `build.py` has it
drawn into an `.ico` (Windows) or `.icns` (macOS) file for the program, so no
icon files are kept in the repository.

`packaging/build.py` holds the Nuitka command, so a local build is the same
as the workflow's. Windows needs Visual Studio's C++ tools, macOS the Xcode
command line tools:

```bash
pip install nuitka zstandard numpy pygame-ce
python packaging/build.py             # dist/MeiLee.exe or dist/MeiLee.app
python packaging/check.py             # does it really start?
```

Nuitka works in a temporary folder outside the project, so OneDrive or a
virus scanner cannot lock its scratch files; only the finished program is
moved into `dist/`. A first Windows build takes five to ten minutes.
