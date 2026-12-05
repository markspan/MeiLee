"""Rooms: the tile legend, the room file format and its checks.

A room is 40 x 22 tiles of 8 x 8 pixels (a 320 x 176 playfield). The rooms
live in ``data/rooms.txt`` (format described at the top of that file). The
map holds the scenery and markers; markers (start, enemies, blades) become
air once read, and their positions are kept on the :class:`Room`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum
from importlib import resources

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
    GATE = "|"           # any of GATE_GROUPS in the map


class Marker(Enum):
    """Map letters that place something and leave air behind."""

    START = "P"
    CROW = "c"
    GOLEM = "g"
    WARDEN = "W"
    BLADE = "b"


SOLID = frozenset({Tile.STONE, Tile.VENT, Tile.GATE})
MARKER_CHARS = frozenset(m.value for m in Marker)
_TILES = {**{t.value: t for t in Tile if t is not Tile.GATE}, **dict.fromkeys(GATE_GROUPS, Tile.GATE),
          **dict.fromkeys(MARKER_CHARS, Tile.AIR)}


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
        markers = tuple((Marker(ch), c, r) for r, line in enumerate(current["rows"])
                        for c, ch in enumerate(line) if ch in MARKER_CHARS)
        rooms[current["key"]] = Room(current["key"], current["settings"].pop("name", current["key"]),
                                     current["settings"].pop("theme", "outdoor"), tuple(current["rows"]),
                                     {s: current["settings"].pop(s) for s in SIDES if s in current["settings"]},
                                     frozenset(current["settings"].pop("unlocks", "").replace(",", " ").split()),
                                     markers)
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


def load_rooms() -> dict[str, Room]:
    """The game's rooms, from the package data."""
    return parse_rooms(resources.files("jade_ascent").joinpath("data/rooms.txt").read_text(encoding="utf-8"))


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
    return tile in SOLID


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
        for marker, col, row in room.markers:
            if marker is Marker.START or marker in (Marker.CROW, Marker.GOLEM, Marker.WARDEN):
                below = room.tile(col, row + 1) if row + 1 < ROWS else Tile.STONE
                if below not in SOLID | {Tile.PLATFORM}:
                    problems.append(f"{room.key}: {marker.name.lower()} at {col},{row} is not on a floor")
                tall = 5 if marker is Marker.WARDEN else 4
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
