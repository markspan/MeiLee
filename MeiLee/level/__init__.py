"""Rooms: the tile legend, the room file format and its checks.

A room is 40 x 22 tiles of 8 x 8 pixels (a 320 x 176 playfield). The rooms
live in ``data/rooms.txt`` (format described at the top of that file). The
map holds the scenery and markers; markers (start, enemies, blades, books
and treasures) become air once read, and their positions are kept on the
:class:`Room`. Rooms with water are on the river: the punt waits at the
mooring marker, and jade lies in some of the hiding places. Crates and
barrels are props: solid tiles until Mei Lee smashes a crate or sends a
barrel rolling.
"""

from .checks import layout, realm, start_room, validate
from .files import load_rooms, own_rooms_file, program_folder, rooms_file
from .rooms import LevelError, Room, file_header, format_rooms, make_room, parse_rooms
from .tiles import (
    BACKDROPS,
    BRICKS,
    CAVE_BACKDROPS,
    CLIMB_LOOKS,
    COLUMNS,
    FIELD_H,
    FIELD_W,
    FIGURE_MARKERS,
    FIXED,
    FLOOR,
    GATE_GROUPS,
    GRASSES,
    HALL_BACKDROPS,
    MARKER_CHARS,
    OPPOSITE,
    PROPS,
    ROWS,
    SIDES,
    SOLID,
    STEP,
    STYLE_KEYS,
    THEMES,
    TILE,
    Cell,
    Marker,
    Tile,
    backdrops_for,
    tile_of,
)

__all__ = [
    "BACKDROPS",
    "BRICKS",
    "CAVE_BACKDROPS",
    "CLIMB_LOOKS",
    "COLUMNS",
    "Cell",
    "FIELD_H",
    "FIELD_W",
    "FIGURE_MARKERS",
    "FIXED",
    "FLOOR",
    "GATE_GROUPS",
    "GRASSES",
    "HALL_BACKDROPS",
    "LevelError",
    "MARKER_CHARS",
    "Marker",
    "OPPOSITE",
    "PROPS",
    "ROWS",
    "Room",
    "SIDES",
    "SOLID",
    "STEP",
    "STYLE_KEYS",
    "THEMES",
    "TILE",
    "Tile",
    "backdrops_for",
    "file_header",
    "format_rooms",
    "layout",
    "load_rooms",
    "make_room",
    "own_rooms_file",
    "parse_rooms",
    "program_folder",
    "realm",
    "rooms_file",
    "start_room",
    "tile_of",
    "validate",
]
