"""How rooms hang together, and what is wrong with them if they do not."""

from __future__ import annotations

from collections.abc import Iterator
from functools import partial

from .rooms import LevelError, Room
from .tiles import (
    COLUMNS,
    FIGURE_MARKERS,
    FIXED,
    FLOOR,
    HANGING,
    OPPOSITE,
    ROWS,
    SOLID,
    STANDING,
    STEP,
    THEMES,
    Cell,
    Marker,
    Tile,
)

#: Rows a figure stands in, where it is not four.
ROWS_TALL = {Marker.WARDEN: 5, Marker.GOLEM: 6}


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
    problems = list(_start(rooms))
    for room in rooms.values():
        for check in (_settings, _river, partial(_exits, rooms), _props, _things):
            problems += [f"{room.key}: {what}" for what in check(room)]
    return [*problems, *_dead_gates(rooms), *_map(rooms)]


def _start(rooms: dict[str, Room]) -> Iterator[str]:
    starts = [room.key for room in rooms.values() for _ in room.positions(Marker.START)]
    if len(starts) != 1:
        yield f"exactly one start marker expected, found in {starts}"


def _settings(room: Room) -> Iterator[str]:
    if room.theme not in THEMES:
        yield f"unknown theme {room.theme!r}"
    if room.unlocks and not room.positions(Tile.SEAL) and not room.positions(Marker.GEM):
        yield "unlocks gates but has no seals or hidden jade"


def _river(room: Room) -> Iterator[str]:
    moorings = room.positions(Marker.MOORING)
    if len(moorings) != (1 if room.positions(Tile.WATER) else 0):
        yield "a room with water needs one mooring for the punt, and only there"
    for col, row in moorings:
        if _below(room, col, row) is not Tile.WATER:
            yield f"the mooring at {col},{row} is not on the water"


def _exits(rooms: dict[str, Room], room: Room) -> Iterator[str]:
    """Every exit leads somewhere, back again, and through edges that fit together."""
    for side, target in room.exits.items():
        other = rooms.get(target)
        if other is None:
            yield f"{side} exit to unknown room {target!r}"
            continue
        if other.exits.get(OPPOSITE[side]) != room.key:
            yield f"{side} exit to {target}, but not back"
        mine, theirs = _edge(room, side), _edge(other, OPPOSITE[side])
        if side in ("left", "right"):
            if any(_blocks(a) != _blocks(b) for a, b in zip(mine, theirs, strict=True)):
                yield f"{side} edge does not line up with {target}"
            continue
        ladders = [i for i, tile in enumerate(mine) if tile is Tile.LADDER]
        if not ladders:
            yield f"{side} exit has no ladder"
        if ladders != [i for i, tile in enumerate(theirs) if tile is Tile.LADDER]:
            yield f"{side} ladders do not line up with {target}"
    if "down" not in room.exits and any(not _blocks(tile) for tile in _edge(room, "down")):
        yield "open floor with no room below"


def _props(room: Room) -> Iterator[str]:
    for col, row in room.positions(Tile.CRATE) + room.positions(Tile.BARREL):
        name = room.tile(col, row).name.lower()
        if _below(room, col, row) not in FLOOR:
            yield f"{name} at {col},{row} is not on a floor"
        if any(room.tile(c, row) is Tile.LADDER for c in (col - 1, col + 1) if 0 <= c < COLUMNS):
            yield f"{name} at {col},{row} crowds a ladder"


def _things(room: Room) -> Iterator[str]:
    """Things stand on a floor or hang from something, and figures have room to stand."""
    for marker, col, row in room.markers:
        name = STANDING.get(marker) or (marker.name.lower() if marker in FIGURE_MARKERS else "")
        if name and _below(room, col, row) not in FLOOR:
            yield f"{name} at {col},{row} is not on a floor"
        if marker in HANGING and row > 0 and room.tile(col, row - 1) not in FLOOR:
            yield f"{HANGING[marker]} at {col},{row} hangs from nothing"
        if marker in FIGURE_MARKERS and not _fits(room, col, row, ROWS_TALL.get(marker, 4)):
            yield f"{marker.name.lower()} at {col},{row} has no room to stand"


def _below(room: Room, col: int, row: int) -> Tile:
    return room.tile(col, row + 1) if row + 1 < ROWS else Tile.STONE


def _fits(room: Room, col: int, row: int, tall: int) -> bool:
    """Nothing solid where a figure ``tall`` rows high would stand."""
    return not any(room.tile(c, r) in SOLID for c in (col - 1, col, col + 1) for r in range(row - tall + 1, row + 1)
                   if 0 <= c < COLUMNS and 0 <= r < ROWS)


def _dead_gates(rooms: dict[str, Room]) -> Iterator[str]:
    opened = {group for room in rooms.values() for group in room.unlocks}
    for room in rooms.values():
        for (col, row), group in room.gates().items():
            if group not in opened:
                yield f"{room.key}: gate {group} at {col},{row} never opens"


def _map(rooms: dict[str, Room]) -> Iterator[str]:
    """The rooms lie on a grid, each on a place of its own."""
    places = layout(rooms)
    for key in rooms:
        if key not in places:
            yield f"{key}: cannot be reached from the start"
    for key, (x, y) in places.items():
        for side, target in rooms[key].exits.items():
            dx, dy = STEP[side]
            if target in places and places[target] != (x + dx, y + dy):
                yield f"{key}: {side} exit to {target} does not fit the map"
    seen: dict[Cell, str] = {}
    for key, place in places.items():
        if place in seen:
            yield f"{key} and {seen[place]} share a place on the map"
        seen[place] = key
