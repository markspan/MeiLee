"""What the player can stand on and climb, derived from a room's pixels.

The original keeps this knowledge in its code (comparisons against character
codes) and that part is not decoded yet. Until it is, terrain is inferred
from the graphics, with thresholds in :class:`brucelee.config.TerrainConfig`:

* a half cell (8 px) is a **surface** when its top pixel rows are mostly
  ink and the half cell above is mostly open;
* a half cell is **climbable** when the same glyph repeats in a vertical run
  of at least ``min_climb_run`` half cells and it is not a surface.

This is a stand-in and is flagged as such in the README.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Flag, auto
from functools import cache

from .assets import ROOM_COLUMNS, ROOM_ROWS, Charset, GameAssets, Room
from .config import TerrainConfig

PIXELS_PER_BYTE = 4                     # multicolour: 2 bits per pixel
GLYPH_ROWS = 8


class Terrain(Flag):
    NONE = 0
    SURFACE = auto()
    CLIMB = auto()


def _ink(row_byte: int) -> int:
    """Number of non-background multicolour pixels in a glyph row."""
    return sum(1 for shift in (6, 4, 2, 0) if (row_byte >> shift) & 3)


@cache
def _coverage(glyph: bytes, rows: range) -> float:
    pixels = [_ink(glyph[r]) for r in rows]
    return sum(pixels) / (PIXELS_PER_BYTE * len(pixels))


TERRAIN_ROWS = ROOM_ROWS * 2           # terrain works in half cells (8 px)
HALF_CELL_FLAG = 0x80                  # code of a cell's bottom half


@dataclass(frozen=True, slots=True)
class TerrainMap:
    """Terrain flags for one room in half cells, indexed ``[row][column]``."""

    flags: tuple[tuple[Terrain, ...], ...]

    def at(self, column: int, row: int) -> Terrain:
        if 0 <= row < TERRAIN_ROWS and 0 <= column < ROOM_COLUMNS:
            return self.flags[row][column]
        return Terrain.NONE


def _half_glyph(room: Room, charset: Charset, column: int, row: int) -> bytes:
    """Glyph of half-cell ``row`` (0-21) in ``column``."""
    cell_row, bottom = divmod(row, 2)
    code = room.cell(column, cell_row).char | (HALF_CELL_FLAG if bottom else 0)
    return charset.glyph(code)


def build_terrain(room: Room, charset: Charset, cfg: TerrainConfig) -> TerrainMap:
    top_rows, whole = range(cfg.surface_rows), range(GLYPH_ROWS)
    grid = [[Terrain.NONE] * ROOM_COLUMNS for _ in range(TERRAIN_ROWS)]
    for row in range(1, TERRAIN_ROWS):
        for col in range(ROOM_COLUMNS):
            here = _coverage(_half_glyph(room, charset, col, row), top_rows)
            above = _coverage(_half_glyph(room, charset, col, row - 1), whole)
            if here >= cfg.surface_ink and above <= cfg.open_ink:
                grid[row][col] |= Terrain.SURFACE

    for col in range(ROOM_COLUMNS):
        row = 0
        while row < TERRAIN_ROWS:
            glyph = _half_glyph(room, charset, col, row)
            end = row
            while end < TERRAIN_ROWS and _half_glyph(room, charset, col, end) == glyph:
                end += 1
            if any(glyph) and end - row >= cfg.min_climb_run:
                for r in range(row, end):
                    if not grid[r][col] & Terrain.SURFACE:
                        grid[r][col] |= Terrain.CLIMB
            row = end
    if cfg.solid_bottom:
        for col in range(ROOM_COLUMNS):
            grid[TERRAIN_ROWS - 1][col] |= Terrain.SURFACE
    return TerrainMap(tuple(tuple(r) for r in grid))


def build_all(assets: GameAssets, cfg: TerrainConfig) -> tuple[TerrainMap, ...]:
    return tuple(build_terrain(room, assets.charset(room), cfg) for room in assets.rooms)
