"""Bodies moving on a tile map: gravity, walls, floors, one-way platforms.

Positions are in playfield pixels: ``x`` is the centre of a body, ``y`` its
feet, ``y = 0`` the top of the room. A tile is 8 pixels square.

Rules:

* stone, vents and closed gates are solid from every side;
* wooden platforms and the top rung of a ladder carry a body that comes
  down onto them from above, and let it pass from below and the sides;
* a falling body lands on the first such surface its feet cross.

Moves are split into steps of at most :data:`MAX_STEP` pixels so nothing
tunnels through a tile.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Protocol

from .level import SOLID, TILE, Tile

FRICTION = 6.0                 # decay rate of knock-back speed (1/s)
EPS = 1e-6
MAX_STEP = 4.0


class TileView(Protocol):
    """What physics needs to know about a room: the tile at a column and row."""

    def kind(self, column: int, row: int) -> Tile: ...


Box = tuple[float, float, float, float]      # left, top, right, bottom


@dataclass(slots=True)
class Body:
    """A box with its feet at (x, y)."""

    x: float
    y: float
    half_width: float = 5.0
    height: float = 30.0
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1
    grounded: bool = False
    apex: float = 0.0            # highest point (lowest y) since leaving the ground

    @property
    def left(self) -> float:
        return self.x - self.half_width

    @property
    def right(self) -> float:
        return self.x + self.half_width

    @property
    def top(self) -> float:
        return self.y - self.height

    def take_off(self, vx: float, vy: float) -> None:
        """Leave the ground."""
        self.vx, self.vy, self.grounded, self.apex = vx, vy, False, self.y

    def columns(self) -> range:
        return range(math.floor(self.left / TILE), math.floor((self.right - EPS) / TILE) + 1)

    def rows(self) -> range:
        return range(math.floor(self.top / TILE), math.floor((self.y - EPS) / TILE) + 1)

    def box(self) -> Box:
        return self.left, self.top, self.right, self.y

    @property
    def column(self) -> int:
        """Column of the body's centre."""
        return math.floor(self.x / TILE)


def overlaps(a: Box, b: Box) -> bool:
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def tile_box(column: int, row: int, inset: float = 0.0) -> Box:
    x, y = column * TILE, row * TILE
    return x + inset, y + inset, x + TILE - inset, y + TILE - inset


def is_solid(view: TileView, column: int, row: int) -> bool:
    return view.kind(column, row) in SOLID


def supports(view: TileView, column: int, row: int) -> bool:
    """Whether feet resting on the top edge of this tile are carried."""
    tile = view.kind(column, row)
    if tile in SOLID or tile is Tile.PLATFORM:
        return True
    return tile is Tile.LADDER and view.kind(column, row - 1) is not Tile.LADDER


def headroom(view: TileView, column: int, row: int, rows: int) -> bool:
    """Whether ``rows`` tiles, counting up from this one, are all free of anything solid."""
    return not any(is_solid(view, column, r) for r in range(row - rows + 1, row + 1))


def at_boundary(y: float) -> bool:
    return abs(y - round(y / TILE) * TILE) < EPS


def on_ground(body: Body, view: TileView) -> bool:
    if not at_boundary(body.y):
        return False
    row = round(body.y / TILE)
    return any(supports(view, c, row) for c in body.columns())


def fits(body: Body, view: TileView, height: float | None = None) -> bool:
    """Whether the body (optionally with another height) overlaps no solid tile."""
    top = body.y - (body.height if height is None else height)
    rows = range(math.floor(top / TILE), math.floor((body.y - EPS) / TILE) + 1)
    return not any(is_solid(view, c, r) for r in rows for c in body.columns())


def widen(body: Body, half_width: float, view: TileView) -> bool:
    """Take back the full width after climbing, if it fits here."""
    narrow, body.half_width = body.half_width, half_width
    if fits(body, view):
        return True
    body.half_width = narrow
    return False


def _step_x(body: Body, view: TileView, dx: float) -> bool:
    """Move sideways; True when a wall stopped the body."""
    body.x += dx
    rows = body.rows()
    if dx > 0:
        col = math.floor((body.right - EPS) / TILE)
        if any(is_solid(view, col, r) for r in rows):
            body.x = col * TILE - body.half_width
            return True
    elif dx < 0:
        col = math.floor(body.left / TILE)
        if any(is_solid(view, col, r) for r in rows):
            body.x = (col + 1) * TILE + body.half_width
            return True
    return False


def _step_down(body: Body, view: TileView, dy: float) -> bool:
    """Move down; True when the feet landed on a surface."""
    end = body.y + dy
    boundary = (math.floor(body.y / TILE + EPS) + 1) * TILE
    while boundary <= end + EPS:
        row = round(boundary / TILE)
        if any(supports(view, c, row) for c in body.columns()):
            body.y = float(boundary)
            return True
        boundary += TILE
    body.y = end
    return False


def _step_up(body: Body, view: TileView, dy: float) -> bool:
    """Move up; True when the head hit the ceiling."""
    new_top = body.top + dy
    row = math.floor((body.top + EPS) / TILE) - 1
    last = math.floor(new_top / TILE)
    while row >= last:
        if any(is_solid(view, c, row) for c in body.columns()):
            body.y = (row + 1) * TILE + body.height
            return True
        row -= 1
    body.y += dy
    return False


@dataclass(frozen=True, slots=True)
class MoveResult:
    """What a body met while it moved."""

    landed: bool = False
    fall: float = 0.0            # height from the apex to the landing point
    hit_wall: bool = False
    hit_ceiling: bool = False


def move(body: Body, view: TileView, dt: float, gravity: float, max_fall: float) -> MoveResult:
    """Advance a body under gravity for ``dt`` seconds."""
    was_grounded = body.grounded and on_ground(body, view)
    if was_grounded and body.vy >= 0:
        body.vy = 0.0
    else:
        if was_grounded or body.grounded:
            body.apex = body.y
        body.vy = min(body.vy + gravity * dt, max_fall)
    dx, dy = body.vx * dt, body.vy * dt
    steps = max(1, math.ceil(max(abs(dx), abs(dy)) / MAX_STEP))
    landed = hit_wall = hit_ceiling = False
    for _ in range(steps):
        if dx and _step_x(body, view, dx / steps):
            hit_wall, dx = True, 0.0
        if dy > 0 and _step_down(body, view, dy / steps):
            landed, dy = True, 0.0
        elif dy < 0 and _step_up(body, view, dy / steps):
            hit_ceiling, dy = True, 0.0
            body.vy = 0.0
        body.apex = min(body.apex, body.y)
    if hit_wall:
        body.vx = 0.0
    body.grounded = on_ground(body, view) and body.vy >= 0
    if landed or (body.grounded and not was_grounded):
        body.vy = 0.0
        fall = body.y - body.apex
        body.apex = body.y
        return MoveResult(True, fall, hit_wall, hit_ceiling)
    if body.grounded:
        body.apex = body.y
    return MoveResult(False, 0.0, hit_wall, hit_ceiling)


# --------------------------------------------------------------------- ladders
def ladder_overlaps(view: TileView, body: Body, column: int | None = None) -> bool:
    """A ladder tile in the body's centre column overlaps the body."""
    col = body.column if column is None else column
    return any(view.kind(col, r) is Tile.LADDER for r in body.rows())


def ladder_below(view: TileView, body: Body) -> bool:
    """The body stands on the top rung of a ladder."""
    return at_boundary(body.y) and view.kind(body.column, round(body.y / TILE)) is Tile.LADDER


def ladder_x(column: int) -> float:
    return column * TILE + TILE / 2


@dataclass(frozen=True, slots=True)
class ClimbResult:
    """Where a climbing step ended."""

    stepped_off: bool = False     # reached a floor at the top or bottom
    fell: bool = False            # the ladder ended in mid-air
    blocked: bool = False         # a ceiling or closed gate is in the way


def climb(body: Body, view: TileView, dy: float) -> ClimbResult:
    """Move along the ladder in the body's column by ``dy`` pixels."""
    col = body.column
    body.x = ladder_x(col)
    if dy < 0:
        if _step_up(body, view, dy):
            return ClimbResult(blocked=True)
        if not ladder_overlaps(view, body, col):
            top = (math.floor((body.y - EPS) / TILE) + 1) * TILE
            if supports(view, col, round(top / TILE)):
                body.y = float(top)
                return ClimbResult(stepped_off=True)
            return ClimbResult(fell=True)
        return ClimbResult()
    if dy > 0:
        if at_boundary(body.y):                  # at the foot of the ladder: the tile under the feet decides
            row = round(body.y / TILE)
            if view.kind(col, row) is not Tile.LADDER:
                body.y = float(row * TILE)
                carried = supports(view, col, row)
                return ClimbResult(stepped_off=carried, fell=not carried)
        end = body.y + dy
        boundary = (math.floor(body.y / TILE + EPS) + 1) * TILE
        while boundary <= end + EPS:
            row = round(boundary / TILE)
            if view.kind(col, row) is not Tile.LADDER:
                body.y = float(boundary)
                return ClimbResult(stepped_off=supports(view, col, row), fell=not supports(view, col, row))
            boundary += TILE
        body.y = end
    return ClimbResult()


def floor_beside(view: TileView, body: Body, direction: int, snap: float) -> float | None:
    """A floor level within ``snap`` pixels that the body can step onto sideways."""
    level = round(body.y / TILE) * TILE
    if abs(level - body.y) > snap:
        return None
    if not supports(view, body.column + direction, round(level / TILE)):
        return None
    return float(level)
