"""A room, and the text it is written as in the room file."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field
from functools import lru_cache

from .tiles import COLUMNS, GATE_GROUPS, MARKER_CHARS, ROWS, SIDES, STYLE_KEYS, Cell, Marker, Tile, tile_of


@lru_cache(maxsize=256)
def _tiles_by_kind(rows: tuple[str, ...]) -> dict[Tile, list[Cell]]:
    """Where every kind of tile is in a map, row by row."""
    found: dict[Tile, list[Cell]] = {}
    for r, line in enumerate(rows):
        for c, char in enumerate(line):
            found.setdefault(tile_of(char), []).append((c, r))
    return found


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

    def positions(self, kind: Tile | Marker) -> list[Cell]:
        """Columns and rows of every tile or marker of ``kind``."""
        if isinstance(kind, Marker):
            return [(c, r) for m, c, r in self.markers if m is kind]
        return list(_tiles_by_kind(self.rows).get(kind, ()))

    def gates(self) -> dict[Cell, str]:
        """Gate tiles and their group letters."""
        return {(c, r): ch for r, line in enumerate(self.rows) for c, ch in enumerate(line)
                if ch in GATE_GROUPS}


class LevelError(ValueError):
    """The room file is malformed; the message names the line."""


@dataclass(slots=True)
class _Section:
    """One room of a room file while it is being read."""

    key: str
    settings: dict[str, str] = field(default_factory=dict)
    rows: list[str] = field(default_factory=list)

    def finish(self, lineno: int) -> Room:
        if len(self.rows) != ROWS:
            raise LevelError(f"line {lineno}: room {self.key!r} has {len(self.rows)} rows")
        left = dict(self.settings)
        room = make_room(self.key, left.pop("name", self.key), left.pop("theme", "outdoor"), self.rows,
                         {side: left.pop(side) for side in SIDES if side in left},
                         left.pop("unlocks", "").replace(",", " ").split(),
                         {look: left.pop(look) for look in STYLE_KEYS if look in left}, left.pop("persist", ""))
        for look, value in room.style.items():
            if value not in STYLE_KEYS[look]:
                raise LevelError(f"room {self.key!r}: {look} must be one of {', '.join(STYLE_KEYS[look])}")
        if left:
            raise LevelError(f"room {self.key!r}: unknown settings {sorted(left)}")
        return room

    def add(self, line: str, lineno: int) -> None:
        """A row of the map between bars, or a setting."""
        if line.startswith("|"):
            body = line[1:-1]
            if not line.endswith("|") or len(body) != COLUMNS:
                raise LevelError(f"line {lineno}: map rows are {COLUMNS} tiles between bars")
            for char in body:
                try:
                    tile_of(char)
                except ValueError:
                    raise LevelError(f"line {lineno}: unknown tile {char!r}") from None
            self.rows.append(body)
            return
        name, equals, value = line.partition("=")
        if not equals:
            raise LevelError(f"line {lineno}: expected key = value")
        self.settings[name.strip()] = value.strip()


def parse_rooms(text: str) -> dict[str, Room]:
    """Read every room from the text of a room file."""
    rooms: dict[str, Room] = {}
    section: _Section | None = None
    lineno = 0
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.rstrip()
        if not line or line.startswith(";"):
            continue
        if line.startswith("["):
            if section is not None:
                rooms[section.key] = section.finish(lineno)
            section = _Section(line.strip("[]").strip())
            if section.key in rooms:
                raise LevelError(f"line {lineno}: room {section.key!r} defined twice")
        elif section is None:
            raise LevelError(f"line {lineno}: text before the first room")
        else:
            section.add(line, lineno)
    if section is not None:
        rooms[section.key] = section.finish(lineno)
    return rooms


def make_room(key: str, name: str, theme: str, rows: Iterable[Iterable[str]], exits: dict[str, str],
              unlocks: Iterable[str],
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
