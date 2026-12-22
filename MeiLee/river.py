"""The journey down the river: the punt and the hiding places (the rules' side).

Pure Python with no pygame. :class:`MeiLee.world.Game` keeps the
:class:`Punt` in its state and moves it each tick.

* The **punt** carries Mei Lee downstream, to the left: hold left to pole it.
  The current is too strong to pole back. It is always in the room she is in:
  it came with her, or it lies at the room's mooring when she came on foot.
  She jumps ashore from it, lands back in it, and swims to it when she falls
  in the water. The river never hurts.
* **Hiding places** (jars, baskets, hay, reeds, hollow stumps) stand along the
  banks. There are no foes here and no fighting: fire makes Mei Lee kneel and
  search the spot where she is. Some places hold a piece of jade, which glints
  now and then; the others look just the same.
"""

from __future__ import annotations

import random
from dataclasses import dataclass

from .level import COLUMNS, ROWS, SOLID, TILE, Marker, Room, Tile

PUNT_HALF = 23.0                       # half the punt's length (px)
STERN = 11.0                           # Mei Lee stands this far behind the punt's middle (px)
DECK = 2.0                             # the punt's deck lies this far above the water (px)
SWIM_DEPTH = 15.0                      # a swimmer's feet hang this far below the water's surface (px)
HULL_ROWS = 3                          # rows above the water the punt needs free to pass
HIDE_HALF, HIDE_HEIGHT = 7.0, 12.0     # a hiding place's half width and height (px)
HIDE_LOOKS = ("jar", "basket", "hay", "reeds", "stump")

Place = tuple[int, int]                # column, row


@dataclass(slots=True)
class Punt:
    """The punt, its middle at ``x``."""

    x: float
    vx: float = 0.0
    stroke: float = 0.0                # clock of the pole's stroke; runs while Mei Lee poles (s)


def surface_row(room: Room) -> int | None:
    """The row whose top edge is the river's surface, or None in a room without water."""
    return next((r for r in range(ROWS) if any(room.tile(c, r) is Tile.WATER for c in range(COLUMNS))), None)


def punt_reach(room: Room, row: int, x: float) -> float:
    """How far left the punt's middle can go from ``x``: to a bank, or out of the room."""
    limit = -float("inf") if "left" in room.exits else PUNT_HALF
    for col in range(min(COLUMNS - 1, int(x // TILE)), -1, -1):
        if any(room.tile(col, r) in SOLID for r in range(row - HULL_ROWS, row + 1)):
            return max(limit, (col + 1) * TILE + PUNT_HALF)
    return limit


def mooring(room: Room) -> float | None:
    """Where the punt waits when Mei Lee comes on foot (its middle)."""
    places = room.positions(Marker.MOORING)
    return places[0][0] * TILE + TILE / 2 if places else None


def hide_box(col: int, row: int) -> tuple[float, float, float, float]:
    """The box of the hiding place that stands on the floor under this tile."""
    x, foot = col * TILE + TILE / 2, float((row + 1) * TILE)
    return x - HIDE_HALF, foot - HIDE_HEIGHT, x + HIDE_HALF, foot


def hide_look(room: str, col: int, row: int) -> str:
    """What a hiding place looks like: always the same, and no clue to what is in it."""
    return random.Random(f"hide {room}:{col}:{row}").choice(HIDE_LOOKS)
