"""Rooms: the tile legend, the room file format and its checks.

A room is 40 x 22 tiles of 8 x 8 pixels (a 320 x 176 playfield). The rooms
live in ``data/rooms.txt`` (format described at the top of that file). The
map holds the scenery and markers; markers (start, enemies, blades, books
and treasures) become air once read, and their positions are kept on the
:class:`Room`. Crates and barrels are props: solid tiles until Mei Lee
smashes a crate or sends a barrel rolling.
"""

from __future__ import annotations

import sys
from dataclasses import dataclass, field
from enum import Enum
from importlib import resources
from pathlib import Path

COLUMNS, ROWS = 40, 22
TILE = 8
FIELD_W, FIELD_H = COLUMNS * TILE, ROWS * TILE
SIDES = ("left", "right", "up", "down")
STEP = {"left": (-1, 0), "right": (1, 0), "up": (0, -1), "down": (0, 1)}
OPPOSITE = {"left": "right", "right": "left", "up": "down", "down": "up"}
THEMES = ("outdoor", "dusk", "snow", "cave", "ice", "temple", "night")
GATE_GROUPS = "ABCDEFGIJKLMN"    # H is the ladder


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


PROPS = frozenset({Tile.CRATE, Tile.BARREL})
SOLID = frozenset({Tile.STONE, Tile.VENT, Tile.GATE}) | PROPS
FIXED = SOLID - PROPS                     # solid for good: stone, vents and gates
FLOOR = SOLID | {Tile.PLATFORM}           # what a figure, a lectern or a prop can stand on
FIGURE_MARKERS = frozenset({Marker.START, Marker.CROW, Marker.GOLEM, Marker.WARDEN, Marker.ARCHER,
                            Marker.CHARIOT})
MARKER_CHARS = frozenset(m.value for m in Marker)
#: Climbing aids that look different but climb like a ladder.
NET, VINE = "%", "~"
CLIMB_LOOKS = {"H": "ladder", NET: "net", VINE: "vine"}
#: Optional per-room looks: brickwork and grass (the first of each is the default).
BRICKS = ("ashlar", "rubble", "blocks", "herringbone")
GRASSES = ("tufts", "flowers", "reeds", "clover")
BACKDROPS = ("mountains", "temple", "great-temple",       # temple: far off on a peak; the rest stand close behind
             "bamboo", "waterfall", "rice-terraces", "river", "city-wall", "lake-pavilion")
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


@dataclass(frozen=True, slots=True)
class Room:
    """One screen of the monastery."""

    key: str
    name: str
    theme: str
    rows: tuple[str, ...]                      # 22 strings of 40 map characters
    exits: dict[str, str] = field(default_factory=dict)       # side -> room key
    unlocks: frozenset[str] = frozenset()
    markers: tuple[tuple[Marker, int, int], ...] = ()          # (marker, column, row)
    style: dict[str, str] = field(default_factory=dict)         # optional looks: bricks, grass, backdrop
    persist: str = ""            # rooms sharing this name keep their foes, who follow Mei Lee between them

    def look(self, key: str) -> str:
        """A style setting, or its default."""
        return self.style.get(key, STYLE_KEYS[key][0])

    def char(self, column: int, row: int) -> str:
        return self.rows[row][column]

    def tile(self, column: int, row: int) -> Tile:
        return tile_of(self.rows[row][column])

    def positions(self, kind: Tile | Marker) -> list[tuple[int, int]]:
        """Columns and rows of every tile or marker of ``kind``."""
        if isinstance(kind, Marker):
            return [(c, r) for m, c, r in self.markers if m is kind]
        return [(c, r) for r in range(ROWS) for c in range(COLUMNS) if self.tile(c, r) is kind]

    def gates(self) -> dict[tuple[int, int], str]:
        """Gate tiles and their group letters."""
        return {(c, r): ch for r, line in enumerate(self.rows) for c, ch in enumerate(line)
                if ch in GATE_GROUPS}


class LevelError(ValueError):
    """The room file is malformed; the message names the line."""


def parse_rooms(text: str) -> dict[str, Room]:
    """Read every room from the text of a room file."""
    rooms: dict[str, Room] = {}
    current: dict | None = None

    def finish(lineno: int) -> None:
        if current is None:
            return
        if len(current["rows"]) != ROWS:
            raise LevelError(f"line {lineno}: room {current['key']!r} has {len(current['rows'])} rows")
        settings = current["settings"]
        rooms[current["key"]] = make_room(current["key"], settings.pop("name", current["key"]),
                                          settings.pop("theme", "outdoor"), current["rows"],
                                          {s: settings.pop(s) for s in SIDES if s in settings},
                                          settings.pop("unlocks", "").replace(",", " ").split(),
                                          {k: settings.pop(k) for k in STYLE_KEYS if k in settings},
                                          settings.pop("persist", ""))
        for k, v in rooms[current["key"]].style.items():
            if v not in STYLE_KEYS[k]:
                raise LevelError(f"room {current['key']!r}: {k} must be one of {', '.join(STYLE_KEYS[k])}")
        if current["settings"]:
            raise LevelError(f"room {current['key']!r}: unknown settings {sorted(current['settings'])}")

    lines = text.splitlines()
    for lineno, raw in enumerate(lines, 1):
        line = raw.rstrip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("["):
            finish(lineno)
            key = line.strip("[]").strip()
            if key in rooms:
                raise LevelError(f"line {lineno}: room {key!r} defined twice")
            current = {"key": key, "settings": {}, "rows": []}
        elif current is None:
            raise LevelError(f"line {lineno}: text before the first room")
        elif line.startswith("|"):
            body = line[1:-1] if line.endswith("|") else None
            if body is None or len(body) != COLUMNS:
                raise LevelError(f"line {lineno}: map rows are {COLUMNS} tiles between bars")
            for ch in body:
                try:
                    tile_of(ch)
                except ValueError:
                    raise LevelError(f"line {lineno}: unknown tile {ch!r}") from None
            current["rows"].append(body)
        else:
            name, sep, value = line.partition("=")
            if not sep:
                raise LevelError(f"line {lineno}: expected key = value")
            current["settings"][name.strip()] = value.strip()
    finish(len(lines))
    return rooms


def make_room(key: str, name: str, theme: str, rows, exits: dict[str, str], unlocks,
              style: dict[str, str] | None = None, persist: str = "") -> Room:
    """A room from its parts; markers are found in the map rows."""
    lines = tuple("".join(row) for row in rows)
    markers = tuple((Marker(ch), c, r) for r, line in enumerate(lines) for c, ch in enumerate(line)
                    if ch in MARKER_CHARS)
    return Room(key, name, theme, lines, dict(exits), frozenset(unlocks), markers, dict(style or {}), persist)


def format_room(room: Room) -> str:
    """One room in the room file's format."""
    lines = [f"[{room.key}]", f"name = {room.name}", f"theme = {room.theme}"]
    lines += [f"{side} = {room.exits[side]}" for side in SIDES if side in room.exits]
    if room.unlocks:
        lines.append(f"unlocks = {' '.join(sorted(room.unlocks))}")
    lines += [f"{k} = {room.style[k]}" for k in STYLE_KEYS if k in room.style]
    if room.persist:
        lines.append(f"persist = {room.persist}")
    return "\n".join(lines + [f"|{row}|" for row in room.rows])


def file_header(text: str) -> str:
    """The comment block at the top of a room file."""
    header = []
    for line in text.splitlines():
        if line.startswith(";") or not line.strip():
            header.append(line)
        else:
            break
    return "\n".join(header).rstrip() + "\n"


def format_rooms(rooms: dict[str, Room], header: str = "") -> str:
    """A whole room file: the header comment, then every room."""
    body = "\n\n".join(format_room(r) for r in rooms.values())
    return (header.rstrip() + "\n\n" if header.strip() else "") + body + "\n"


def rooms_file() -> Path:
    """Where the game's own rooms are kept (run from the source, the level editor saves here)."""
    return Path(str(resources.files(__package__).joinpath("data/rooms.txt")))


def program_folder() -> Path | None:
    """The folder a program built with Nuitka stands in; None when run from the source.

    Such a program unpacks itself into a temporary folder that is gone once it
    stops, so whatever has to stay is kept next to the program instead.
    """
    return folder_around(Path(sys.argv[0]).resolve()) if "__compiled__" in globals() else None


def folder_around(program: Path) -> Path:
    """The folder a player sees ``program`` in: on a Mac the one ``MeiLee.app`` stands in, not a place inside it."""
    bundle = next((parent for parent in program.parents if parent.suffix == ".app"), program)
    return bundle.parent


def own_rooms_file() -> Path | None:
    """The player's own map, ``rooms.txt`` next to the built program (there or not); None from the source."""
    folder = program_folder()
    return folder / "rooms.txt" if folder else None


def load_rooms(path: Path | None = None) -> dict[str, Room]:
    """The game's rooms, from the package data (or another room file)."""
    return parse_rooms((path or rooms_file()).read_text(encoding="utf-8"))


def start_room(rooms: dict[str, Room]) -> tuple[str, int, int]:
    """Room key, column and row of the start marker."""
    for room in rooms.values():
        for col, row in room.positions(Marker.START):
            return room.key, col, row
    raise LevelError("no start marker")


def layout(rooms: dict[str, Room]) -> dict[str, tuple[int, int]]:
    """Each room's place on the world map (column, row), found by following exits from the start.

    Rooms that cannot be reached are left out; :func:`validate` reports them.
    """
    first = start_room(rooms)[0] if any(r.positions(Marker.START) for r in rooms.values()) else next(iter(rooms))
    places = {first: (0, 0)}
    todo = [first]
    while todo:
        key = todo.pop()
        x, y = places[key]
        for side, target in rooms[key].exits.items():
            if target in rooms and target not in places:
                dx, dy = STEP[side]
                places[target] = (x + dx, y + dy)
                todo.append(target)
    left = min(x for x, _ in places.values())
    top = min(y for _, y in places.values())
    return {k: (x - left, y - top) for k, (x, y) in places.items()}


def _edge(room: Room, side: str) -> list[Tile]:
    if side == "left":
        return [room.tile(0, r) for r in range(ROWS)]
    if side == "right":
        return [room.tile(COLUMNS - 1, r) for r in range(ROWS)]
    if side == "up":
        return [room.tile(c, 0) for c in range(COLUMNS)]
    return [room.tile(c, ROWS - 1) for c in range(COLUMNS)]


def _blocks(tile: Tile) -> bool:
    return tile in FIXED


def realm(rooms: dict[str, Room], key: str) -> frozenset[str]:
    """The rooms that share ``key``'s ``persist`` name (just ``key`` when it has none)."""
    name = rooms[key].persist
    return frozenset(k for k, r in rooms.items() if r.persist == name) if name else frozenset({key})


def validate(rooms: dict[str, Room]) -> list[str]:
    """Problems with the rooms (an empty list when all is well)."""
    problems = []
    starts = [r.key for r in rooms.values() if r.positions(Marker.START)]
    if len(starts) != 1 or len(rooms[starts[0]].positions(Marker.START)) != 1:
        problems.append(f"exactly one start marker expected, found in {starts}")
    opened = set()
    for room in rooms.values():
        opened |= room.unlocks
        if room.theme not in THEMES:
            problems.append(f"{room.key}: unknown theme {room.theme!r}")
        if room.unlocks and not room.positions(Tile.SEAL):
            problems.append(f"{room.key}: unlocks gates but has no seals")
        for side, target in room.exits.items():
            other = rooms.get(target)
            if other is None:
                problems.append(f"{room.key}: {side} exit to unknown room {target!r}")
                continue
            if other.exits.get(OPPOSITE[side]) != room.key:
                problems.append(f"{room.key}: {side} exit to {target}, but not back")
            mine, theirs = _edge(room, side), _edge(other, OPPOSITE[side])
            if side in ("left", "right"):
                if any(_blocks(a) != _blocks(b) for a, b in zip(mine, theirs, strict=True)):
                    problems.append(f"{room.key}: {side} edge does not line up with {target}")
            else:
                ladders = [i for i, t in enumerate(mine) if t is Tile.LADDER]
                if not ladders:
                    problems.append(f"{room.key}: {side} exit has no ladder")
                if ladders != [i for i, t in enumerate(theirs) if t is Tile.LADDER]:
                    problems.append(f"{room.key}: {side} ladders do not line up with {target}")
        if "down" not in room.exits and any(not _blocks(t) for t in _edge(room, "down")):
            problems.append(f"{room.key}: open floor with no room below")
        for col, row in room.positions(Tile.CRATE) + room.positions(Tile.BARREL):
            name = room.tile(col, row).name.lower()
            below = room.tile(col, row + 1) if row + 1 < ROWS else Tile.STONE
            if below not in FLOOR:
                problems.append(f"{room.key}: {name} at {col},{row} is not on a floor")
            if any(room.tile(c, row) is Tile.LADDER for c in (col - 1, col + 1) if 0 <= c < COLUMNS):
                problems.append(f"{room.key}: {name} at {col},{row} crowds a ladder")
        for marker, col, row in room.markers:
            if marker is Marker.BOOK:
                below = room.tile(col, row + 1) if row + 1 < ROWS else Tile.STONE
                if below not in FLOOR:
                    problems.append(f"{room.key}: book at {col},{row} is not on a floor")
            if marker in FIGURE_MARKERS:
                below = room.tile(col, row + 1) if row + 1 < ROWS else Tile.STONE
                if below not in FLOOR:
                    problems.append(f"{room.key}: {marker.name.lower()} at {col},{row} is not on a floor")
                tall = {Marker.WARDEN: 5, Marker.GOLEM: 6}.get(marker, 4)      # rows the figure stands in
                space = [room.tile(c, r) for c in (col - 1, col, col + 1) for r in range(row - tall + 1, row + 1)
                         if 0 <= c < COLUMNS and 0 <= r < ROWS]
                if any(t in SOLID for t in space):
                    problems.append(f"{room.key}: {marker.name.lower()} at {col},{row} has no room to stand")
    for room in rooms.values():
        for (col, row), group in room.gates().items():
            if group not in opened:
                problems.append(f"{room.key}: gate {group} at {col},{row} never opens")
    places = layout(rooms)
    for key in rooms:
        if key not in places:
            problems.append(f"{key}: cannot be reached from the start")
    for key, (x, y) in places.items():
        for side, target in rooms[key].exits.items():
            dx, dy = STEP[side]
            if target in places and places[target] != (x + dx, y + dy):
                problems.append(f"{key}: {side} exit to {target} does not fit the map")
    seen: dict[tuple[int, int], str] = {}
    for key, place in places.items():
        if place in seen:
            problems.append(f"{key} and {seen[place]} share a place on the map")
        seen[place] = key
    return problems
