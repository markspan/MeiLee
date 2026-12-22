"""The legend: every tile, marker and look a room can be made of."""

from __future__ import annotations

from enum import Enum

COLUMNS, ROWS = 40, 22
Cell = tuple[int, int]             # column, row
TILE = 8
FIELD_W, FIELD_H = COLUMNS * TILE, ROWS * TILE
SIDES = ("left", "right", "up", "down")
STEP = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
OPPOSITE = {"left": "right", "right": "left", "up": "down", "down": "up"}
THEMES = ("outdoor", "dusk", "snow", "cave", "ice", "temple", "night", "mist")
GATE_GROUPS = "ABCDEFGIJKLMNO"   # H is the ladder; O opens for the hidden jade of the river


class Tile(Enum):
    """What a tile is, for the rules."""

    AIR = "."
    STONE = "#"
    PLATFORM = "="
    LADDER = "H"
    SPIKES = "^"
    SEAL = "o"
    VENT = "v"
    CRATE = "x"          # solid until smashed
    BARREL = "k"         # a keg: solid until knocked over and rolled away
    DRUM = "d"           # solid; throws Mei Lee up when she lands on it
    ICE = "i"            # solid and slippery
    CRUMBLE = "-"        # a wooden platform that drops away under whoever stands on it, and grows back
    WATER = "w"          # the river: carries the punt, not feet
    GATE = "|"           # any of GATE_GROUPS in the map


class Marker(Enum):
    """Map letters that place something and leave air behind."""

    START = "P"
    CROW = "c"
    GOLEM = "g"
    WARDEN = "W"
    ARCHER = "t"         # a terracotta crossbowman
    CHARIOT = "R"        # a terracotta war chariot with an archer aboard
    BLADE = "b"
    BOOK = "s"           # a book on a lectern: a page of the chronicle
    PEACH = "f"          # a peach of long life: an extra life
    CHARM = "a"          # a paper charm (amulet): takes one blow for Mei Lee
    WAYPOINT = "p"       # once Mei Lee has been here, a new life begins here instead of at the start
    MOORING = "m"        # the punt waits here, on the water below, when Mei Lee comes on foot
    GEM = "h"            # a hiding place with a piece of jade in it
    ICICLE = "j"         # hangs from the ceiling and falls when Mei Lee comes under it
    LANTERN = "l"        # a paper lantern: only light
    HIDE = "n"           # a hiding place with nothing in it (they look alike)


PROPS = frozenset({Tile.CRATE, Tile.BARREL})
SOLID = frozenset({Tile.STONE, Tile.ICE, Tile.DRUM, Tile.VENT, Tile.GATE}) | PROPS
FIXED = SOLID - PROPS                     # solid for good: stone, ice, drums, vents and gates
FLOOR = SOLID | {Tile.PLATFORM}           # what a figure, a lectern or a prop can stand on
FIGURE_MARKERS = frozenset({Marker.START, Marker.CROW, Marker.GOLEM, Marker.WARDEN, Marker.ARCHER,
                            Marker.CHARIOT, Marker.WAYPOINT})

#: Things that have to stand on a floor, and what to call them.
STANDING = {Marker.BOOK: "book", Marker.GEM: "hiding place", Marker.HIDE: "hiding place"}

#: Things that have to hang from something, and what to call them.
HANGING = {Marker.ICICLE: "icicle", Marker.LANTERN: "lantern"}
MARKER_CHARS = frozenset(m.value for m in Marker)

#: Climbing aids that look different but climb like a ladder.
NET, VINE = "%", "~"
CLIMB_LOOKS = {"H": "ladder", NET: "net", VINE: "vine"}

#: Optional per-room looks: brickwork and grass (the first of each is the default).
BRICKS = ("ashlar", "rubble", "blocks", "herringbone")
GRASSES = ("tufts", "flowers", "reeds", "clover")
BACKDROPS = ("mountains", "temple", "great-temple",       # temple: far off on a peak; the rest stand close behind
             "bamboo", "waterfall", "rice-terraces", "river", "city-wall", "lake-pavilion", "village", "marsh",
             "willows", "meadow")

#: Scenes behind the inside rooms; "mountains", the default, is a plain cave or hall there.
CAVE_BACKDROPS = ("crystal-cave", "sunken-lake", "hot-springs", "quarry-works", "smelter", "frozen-fall")
HALL_BACKDROPS = ("scroll-library", "sealed-archive", "kitchen", "founders-shrine", "great-bell", "granary",
                  "sleeping-quarters", "bath-hall", "moon-windows", "quiet-cells", "audience-hall", "incense-hall",
                  "weapon-hall")
STYLE_KEYS = {"bricks": BRICKS, "grass": GRASSES, "backdrop": BACKDROPS + CAVE_BACKDROPS + HALL_BACKDROPS}
_TILES = {**{t.value: t for t in Tile if t is not Tile.GATE}, **dict.fromkeys(GATE_GROUPS, Tile.GATE),
          **dict.fromkeys(MARKER_CHARS, Tile.AIR), NET: Tile.LADDER, VINE: Tile.LADDER}


def backdrops_for(theme: str) -> tuple[str, ...]:
    """The backdrops that suit a theme, the default first (others are not drawn there)."""
    inside = {"cave": CAVE_BACKDROPS, "ice": CAVE_BACKDROPS, "temple": HALL_BACKDROPS}.get(theme)
    return BACKDROPS if inside is None else (BACKDROPS[0], *inside)


def tile_of(char: str) -> Tile:
    """The rules' tile for a map character (markers are air)."""
    try:
        return _TILES[char]
    except KeyError:
        raise ValueError(f"unknown tile {char!r}") from None
