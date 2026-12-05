"""Game data decoded from the memory image: character sets, rooms, sprites.

Nothing here is game logic; these are the original's *data formats*, which is
why the constants are addresses. Every format is checked against the running
original (see ``tools/re`` and ``docs/reverse-engineering.md``).

Character sets
    Four packed sets of 128 characters, 8 bytes each (``$9000``, ``$9400``,
    ``$9800``, ``$9C00``). Each packed character holds two half-cells of four
    pixel rows; every row is shown twice. Unpacked, character ``n`` is the top
    half of a double-height cell and ``n | $80`` the bottom half.

Rooms
    40 columns by 11 double-height rows, starting at text row 3. Stream
    pointers are split low/high tables. The stream is run-length coded:

    * ``$80`` ends the room;
    * ``$81-$FF``: ``n & $7F`` literal cells follow;
    * ``$00-$7F``: one cell follows, repeated ``n`` times (``0`` means 256).

    A cell value's bit 7 selects the second colour (colour RAM ``$F8``
    instead of the default ``$0E``); the low 7 bits are the character.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum

from .image import MemoryImage
from .sprites import SpriteImage, decode_images

CHARSET_SOURCES = (0x9000, 0x9400, 0x9800, 0x9C00)
PACKED_CHARS = 128
PACKED_CHAR_SIZE = 8
HALF_ROWS = 4

ROOM_COUNT = 20                       # the 21st table entry repeats room 19
ROOM_PTR_LOW, ROOM_PTR_HIGH = 0x4B41, 0x4B56
ROOM_COLUMNS = 40
ROOM_ROWS = 11                        # double-height rows
ROOM_TOP_TEXT_ROW = 3
ROOM_END = 0x80
LITERAL_FLAG = 0x80
SECOND_COLOUR_FLAG = 0x80
RUN_OF_ZERO_MEANS = 256

#: Colour RAM values written by the original for the two cell kinds. Both
#: have bit 3 set (multicolour); the low three bits are the cell's own colour.
COLOUR_RAM_DEFAULT = 0x0E
COLOUR_RAM_SECOND = 0x08

#: Per-room raster colour bands (four records of five bytes), via a table of
#: pointers. Their exact meaning is still open; see the docs.
ROOM_BANDS_POINTERS = 0x4AB5
ROOM_BANDS_SIZE = 20


class CharsetId(IntEnum):
    """The four character sets, in tape order."""

    OUTDOOR = 0
    INDOOR = 1
    FINAL = 2
    TITLE = 3


#: Which set each room uses (the original picks it from the room number).
_FIRST_INDOOR_ROOM = 10
_FINAL_SET_ROOM = 18


def charset_for_room(room: int) -> CharsetId:
    if room < _FIRST_INDOOR_ROOM:
        return CharsetId.OUTDOOR
    return CharsetId.FINAL if room == _FINAL_SET_ROOM else CharsetId.INDOOR


@dataclass(frozen=True, slots=True)
class Charset:
    """256 characters of 8 bytes, multicolour (2 bits per pixel, 4 pixels wide)."""

    data: bytes

    def glyph(self, code: int) -> bytes:
        return self.data[code * PACKED_CHAR_SIZE:(code + 1) * PACKED_CHAR_SIZE]


def unpack_charset(packed: bytes) -> Charset:
    """Expand a packed set: each half-cell row is shown twice."""
    top, bottom = bytearray(), bytearray()
    for code in range(PACKED_CHARS):
        rows = packed[code * PACKED_CHAR_SIZE:(code + 1) * PACKED_CHAR_SIZE]
        top += bytes(row for row in rows[:HALF_ROWS] for _ in range(2))
        bottom += bytes(row for row in rows[HALF_ROWS:] for _ in range(2))
    return Charset(bytes(top + bottom))


@dataclass(frozen=True, slots=True)
class Cell:
    """One double-height room cell."""

    char: int              # 0-127; the bottom half is char | $80
    second_colour: bool

    @property
    def colour_ram(self) -> int:
        return COLOUR_RAM_SECOND if self.second_colour else COLOUR_RAM_DEFAULT


#: Exit characters: a room's edge cells hold one of these where the player
#: may leave. Per exit character, three 20-entry tables give the destination
#: room and entry position (x in 2-pixel units, y in screen lines).
EXIT_CHARS = (2, 3, 4, 5)
EXIT_ROOM_TABLES = (0x4B6B, 0x4B7F, 0x4B93, 0x4BA7)
EXIT_X_TABLES = (0x4C0B, 0x4C33, 0x4C5B, 0x4C83)
EXIT_Y_TABLES = (0x4C1F, 0x4C47, 0x4C6F, 0x4C97)

#: Lanterns: a pointer per room to 4-byte entries (lit flag, replacement
#: character, column, row + 2), ended by a byte with bit 7 set.
LANTERN_POINTERS = 0x4CEF
LANTERN_ENTRY_SIZE = 4
LANTERN_ROW_OFFSET = 2
LANTERN_CHARS = frozenset({19, 20, 49})

#: Characters that knock the player down (dispatcher at $2E76). 102 only
#: hurts from room 10 on; room 18 is exempt from all of them.
HAZARD_CHARS = frozenset({15, 64} | set(range(0x54, 0x5B)) | {0x57} | set(range(0x71, 0x7D)))
HAZARD_CHAR_INDOOR = 0x66
HAZARD_INDOOR_FROM_ROOM = 10
HAZARD_FREE_ROOM = 18


@dataclass(frozen=True, slots=True)
class Exit:
    """Where an exit character leads."""

    room: int
    x: int                  # entry x, 2-pixel units (16 = left edge, 160 = right)
    y: int                  # entry y, screen lines


@dataclass(frozen=True, slots=True)
class Lantern:
    column: int
    row: int                # double-height row in the room
    replacement: int        # character left behind once collected


@dataclass(frozen=True, slots=True)
class Room:
    """A decoded room: cells, colour bands, exits and lanterns."""

    number: int
    cells: tuple[tuple[Cell, ...], ...]       # [row][column]
    charset: CharsetId
    bands: bytes
    exits: dict[int, Exit] = field(default_factory=dict)       # by exit character
    lanterns: tuple[Lantern, ...] = ()

    def is_hazard(self, char: int) -> bool:
        if self.number == HAZARD_FREE_ROOM:
            return False
        return char in HAZARD_CHARS or (char == HAZARD_CHAR_INDOOR and self.number >= HAZARD_INDOOR_FROM_ROOM)

    def cell(self, column: int, row: int) -> Cell:
        return self.cells[row][column]


def decode_room_stream(image: MemoryImage, address: int) -> list[Cell]:
    """Decode one run-length coded room stream into cells (row-major)."""
    cells: list[Cell] = []
    capacity = ROOM_COLUMNS * ROOM_ROWS
    while len(cells) < capacity:
        control = image.byte(address)
        address += 1
        if control == ROOM_END:
            break
        if control & LITERAL_FLAG:
            count = control & ~LITERAL_FLAG
            values = image.block(address, count)
            address += count
        else:
            values = bytes([image.byte(address)]) * (control or RUN_OF_ZERO_MEANS)
            address += 1
        cells.extend(Cell(v & ~SECOND_COLOUR_FLAG & 0xFF, bool(v & SECOND_COLOUR_FLAG))
                     for v in values)
    blank = Cell(0, False)
    cells.extend([blank] * (capacity - len(cells)))
    return cells[:capacity]


def decode_room(image: MemoryImage, number: int) -> Room:
    flat = decode_room_stream(image, image.split_word(ROOM_PTR_LOW, ROOM_PTR_HIGH, number))
    rows = tuple(tuple(flat[r * ROOM_COLUMNS:(r + 1) * ROOM_COLUMNS]) for r in range(ROOM_ROWS))
    bands = image.block(image.word(ROOM_BANDS_POINTERS + 2 * number), ROOM_BANDS_SIZE)
    return Room(number, rows, charset_for_room(number), bands,
                decode_exits(image, number), decode_lanterns(image, number))


def decode_exits(image: MemoryImage, number: int) -> dict[int, Exit]:
    exits = {}
    for char, rooms, xs, ys in zip(EXIT_CHARS, EXIT_ROOM_TABLES, EXIT_X_TABLES, EXIT_Y_TABLES, strict=True):
        x, y = image.byte(xs + number), image.byte(ys + number)
        if x or y:
            exits[char] = Exit(image.byte(rooms + number), x, y)
    return exits


def decode_lanterns(image: MemoryImage, number: int) -> tuple[Lantern, ...]:
    address = image.word(LANTERN_POINTERS + 2 * number)
    lanterns = []
    while not image.byte(address) & 0x80:
        flag, replacement, column, row = image.block(address, LANTERN_ENTRY_SIZE)
        if flag and row >= LANTERN_ROW_OFFSET:
            lanterns.append(Lantern(column, row - LANTERN_ROW_OFFSET, replacement & 0x7F))
        address += LANTERN_ENTRY_SIZE
    return tuple(lanterns)


@dataclass(frozen=True, slots=True)
class GameAssets:
    """Everything the port takes from the tape."""

    charsets: tuple[Charset, ...]
    rooms: tuple[Room, ...]
    images: tuple[SpriteImage, ...] = ()

    def charset(self, room: Room) -> Charset:
        return self.charsets[room.charset]


def decode_assets(image: MemoryImage) -> GameAssets:
    charsets = tuple(unpack_charset(image.block(src, PACKED_CHARS * PACKED_CHAR_SIZE))
                     for src in CHARSET_SOURCES)
    rooms = tuple(decode_room(image, n) for n in range(ROOM_COUNT))
    return GameAssets(charsets, rooms, decode_images(image))
