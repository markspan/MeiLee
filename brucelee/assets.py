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

from dataclasses import dataclass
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


@dataclass(frozen=True, slots=True)
class Room:
    """A decoded room: an 11 x 40 grid of cells and its colour bands."""

    number: int
    cells: tuple[tuple[Cell, ...], ...]       # [row][column]
    charset: CharsetId
    bands: bytes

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
    return Room(number, rows, charset_for_room(number), bands)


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
