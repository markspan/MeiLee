"""The current room's tiles as the rules see them."""

from __future__ import annotations

import math
from collections.abc import Set

from ..config import Config
from ..level import COLUMNS, PROPS, ROWS, SOLID, TILE, Cell, Room, Tile


def jump_rows(cfg: Config) -> int:
    """Free rows a full standing jump needs above the floor: her own height and the rise."""
    p = cfg.player
    return math.ceil((p.height + p.jump_speed ** 2 / (2 * p.gravity)) / TILE)


class RoomView:
    """The current room's tiles as the rules see them: seals taken, gates open, props cleared away.

    Beyond an edge with an exit the edge tiles continue, so floors and ladders
    lead out of the room; beyond any other edge, and everywhere outside when
    ``sealed`` (enemies never leave a room), is stone. ``cleared`` holds the
    crates smashed and the barrels rolled away, ``fallen`` the crumbling
    ledges that have dropped (the others carry like any platform).
    """

    def __init__(self, room: Room, collected: Set[Cell], open_groups: Set[str],
                 sealed: bool = False, cleared: Set[Cell] = frozenset(),
                 fallen: Set[Cell] = frozenset()) -> None:
        self.room, self.sealed, self.fallen = room, sealed, fallen
        self.grid = [[self._resolve(c, r, collected, open_groups, cleared) for c in range(COLUMNS)]
                     for r in range(ROWS)]

    def _resolve(self, col: int, row: int, collected: Set[Cell], open_groups: Set[str],
                 cleared: Set[Cell]) -> Tile:
        tile = self.room.tile(col, row)
        if (tile is Tile.SEAL and (col, row) in collected) or (tile in PROPS and (col, row) in cleared):
            return Tile.AIR
        if tile is Tile.CRUMBLE:
            return Tile.AIR if (col, row) in self.fallen else Tile.PLATFORM
        if tile is Tile.GATE and self.room.char(col, row) in open_groups:
            near = [self.room.tile(col, r) for r in (row - 1, row + 1) if 0 <= r < ROWS]
            return Tile.LADDER if Tile.LADDER in near else Tile.AIR
        return tile

    def kind(self, column: int, row: int) -> Tile:
        inside_c, inside_r = 0 <= column < COLUMNS, 0 <= row < ROWS
        if inside_c and inside_r:
            return self.grid[row][column]
        if self.sealed or (not inside_c and not inside_r):
            return Tile.STONE
        if not inside_c:
            side, edge = ("left", self.grid[row][0]) if column < 0 else ("right", self.grid[row][COLUMNS - 1])
        else:
            side, edge = ("up", self.grid[0][column]) if row < 0 else ("down", self.grid[ROWS - 1][column])
        if side not in self.room.exits:
            return Tile.STONE
        if edge in SOLID:
            return Tile.STONE
        return edge if edge in (Tile.PLATFORM, Tile.LADDER) else Tile.AIR
