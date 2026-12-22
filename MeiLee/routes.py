"""Routes: how a foe gets to Mei Lee across the room, with the moves its kind has.

Pure rules with no pygame. A :class:`Planner` works on the room as foes see it
(the sealed :class:`~MeiLee.world.RoomView`) and on the :class:`Moves` of one
kind of foe. Places to stand are tile columns and floor rows (:data:`Node`);
the ways between them are :class:`Step` s:

* walk along a floor (a standing barrel in the way may be kicked aside);
* drop off a ledge (Golems from any height, the rest no further than they hop down);
* hop or leap, played out with the game's own physics so a planned hop lands
  exactly where the real one will (over crates, barrels, steps, gaps and
  spikes without grazing them, up onto a platform overhead, down off a ledge);
* climb a ladder, net or vine to where it ends at a floor (Crows).

The search weighs each step by the time it takes and returns the quickest way
to any place on Mei Lee's floor. Flames and blades come and go, so they are
not part of a route: the foe waits for a flame to go out when it gets there.
Ways are worked out only for the places a search reaches, and kept until the
room changes (a crate smashed, a gate opened): the caller makes a new planner
then. A planner works out the ways on from at most ``work`` new places before
the caller gives it more (the game does every tick), so a long first search is
spread over several ticks instead of stalling one; :attr:`Planner.unfinished`
says a search stopped for that reason.
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from enum import Enum

from .level import COLUMNS, FLOOR, ROWS, TILE, Tile
from .physics import EPS, Body, TileView, climb, fits, move, overlaps, supports

Node = tuple[int, int]          # column, floor row (feet on the top edge of that row)

STEP_TIME = 1 / 50              # time step of a played-out hop or drop (s): the game's own
FLIGHT_LIMIT = 1.5              # a hop or leap that has not landed by then is no way (s)
DROP_LIMIT = 3.0                # nor a drop that has not landed by then (s)
LEDGE_REACH = 1.5               # a drop must leave the floor within this many tiles of walking
RUN_UP = 3                      # a hop is weighed where walking on is barred within this many tiles
CLIMB_STEP = 4.0                # length of one played-out climbing step (px)
SPIKE_INSET = 3                 # spikes hurt only in the lower part of their tile (px)
NUDGES = (0.0, -1.0, 1.0, -2.0, 2.0, -3.0, 3.0, -4.0, 3.5)   # sideways shifts tried to fit a body in a column (px)


def spiked(view: TileView, body: Body) -> bool:
    """Whether spikes touch the body (they hurt only in the lower part of their tile)."""
    box = body.box()
    return any(view.kind(col, row) is Tile.SPIKES
               and overlaps(box, (col * TILE + 1, row * TILE + SPIKE_INSET, col * TILE + 7, row * TILE + TILE))
               for row in range(body.rows().start - 1, body.rows().stop + 1) for col in body.columns())


class _OutOfWork(Exception):
    """The planner has used up the work it may do for now."""


class How(Enum):
    """The kind of a step."""

    WALK = "walk"
    DROP = "drop"
    HOP = "hop"           # Crows, archers and the Warden
    LEAP = "leap"         # Golems
    CLIMB = "climb"


@dataclass(frozen=True, slots=True)
class Step:
    """One leg of a route: from ``start`` to ``end``.

    ``vx`` is the sideways speed of a hop, leap or drop (px/s); for a climb its
    sign is the way along the ladder (-1 up, +1 down). ``cost`` is the time the
    leg takes (s); ``kick`` marks a walk through a standing barrel.
    """

    how: How
    start: Node
    end: Node
    vx: float = 0.0
    cost: float = 0.0
    kick: bool = False


@dataclass(frozen=True, slots=True)
class Moves:
    """What one kind of foe can do on its way to Mei Lee, and how fast."""

    half_width: float
    height: float
    speed: float                                       # walking (px/s)
    gravity: float                                     # px/s^2
    max_fall: float                                    # px/s
    hops: tuple[tuple[float, float], ...] = ()         # (sideways, upward) take-off speeds of hops or leaps (px/s)
    leap: bool = False                                 # its hops are a Golem's leaps
    hop_pause: float = 0.0                             # time added for each hop or leap: the wait between (s)
    hop_drop: int | None = None                        # a hop lands at most this far below its start (tiles)
    climb_speed: float = 0.0                           # ladders, nets and vines (px/s); 0 for none
    climb_width: float = 6.0                           # body width on a ladder (px)
    drop: int = 0                                      # walks off ledges at most this high (tiles); 0 for never
    kick: float = 0.0                                  # time to send a standing barrel out of the way (s); 0: none


class _Kickable:
    """The room with every barrel standing on a floor taken away (a foe that kicks walks through them)."""

    def __init__(self, view: TileView) -> None:
        self.base = view
        self.gone = {(c, r) for r in range(ROWS) for c in range(COLUMNS)
                     if view.kind(c, r) is Tile.BARREL and view.kind(c, r + 1) in FLOOR - {Tile.BARREL, Tile.CRATE}
                     and view.kind(c, r - 1) not in (Tile.BARREL, Tile.CRATE)}

    def kind(self, column: int, row: int) -> Tile:
        return Tile.AIR if (column, row) in self.gone else self.base.kind(column, row)


@dataclass(slots=True)
class Planner:
    """Ways between the places one kind of foe can stand in one room, worked out as they are needed."""

    room: TileView
    moves: Moves
    flame_rows: int = 3                                # height of a vent's flame (tiles)
    work: int = 1 << 30                                # new places it may still work out the ways on from
    unfinished: bool = field(init=False, default=False)   # the last search ran out of work before it was done
    view: TileView = field(init=False)
    _x: dict[Node, float | None] = field(init=False, default_factory=dict)
    _steps: dict[Node, list[Step]] = field(init=False, default_factory=dict)
    _walks: dict[Node, list[Step]] = field(init=False, default_factory=dict)
    _segment: dict[Node, frozenset[Node]] = field(init=False, default_factory=dict)
    vents: tuple[Node, ...] = field(init=False, default=())
    spikes: frozenset[Node] = field(init=False, default=frozenset())
    fastest: float = field(init=False, default=1.0)     # the fastest it goes sideways (px/s), for the search
    _failed: set[tuple[frozenset[Node], frozenset[Node]]] = field(init=False, default_factory=set)

    def __post_init__(self) -> None:
        self.view = _Kickable(self.room) if self.moves.kick > 0 else self.room
        tiles = [(c, r, self.room.kind(c, r)) for r in range(ROWS) for c in range(COLUMNS)]
        self.vents = tuple((c, r) for c, r, t in tiles if t is Tile.VENT)
        self.spikes = frozenset((c, r) for c, r, t in tiles if t is Tile.SPIKES)
        self.fastest = max([self.moves.speed, *(abs(vx) for vx, _ in self.moves.hops)])

    def _spiked(self, b: Body) -> bool:
        """:func:`spiked`, quickly: most places have no spikes near."""
        if not self.spikes:
            return False
        rows, cols = b.rows(), b.columns()
        if not any((c, r) in self.spikes for r in range(rows.start - 1, rows.stop + 1) for c in cols):
            return False
        return spiked(self.room, b)

    # ----------------------------------------------------------- places
    def body(self, x: float, row: int, half_width: float | None = None) -> Body:
        m = self.moves
        return Body(x, float(row * TILE), m.half_width if half_width is None else half_width, m.height,
                    grounded=True)

    def x(self, node: Node) -> float | None:
        """Where the foe stands in this place (near the column's middle), or None if it cannot stand there."""
        if node not in self._x:
            self._x[node] = self._place(*node)
        return self._x[node]

    def _place(self, col: int, row: int) -> float | None:
        if not (0 <= col < COLUMNS and 0 < row <= ROWS):
            return None
        for nudge in NUDGES:
            x = col * TILE + TILE / 2 + nudge
            b = self.body(x, row)
            if self._stands(b):
                return x
        return None

    def _stands(self, b: Body) -> bool:
        if b.left < 0 or b.right > COLUMNS * TILE or not fits(b, self.view):
            return False
        row = round(b.y / TILE)
        return any(supports(self.view, c, row) for c in b.columns()) and not self._spiked(b)

    def foothold(self, x: float, y: float) -> Node | None:
        """The place under a body at (x, y): its column or one beside it, on the first floor at or below its feet."""
        col = math.floor(x / TILE)
        for row in range(max(1, math.ceil(y / TILE - EPS)), ROWS + 1):
            for c in (col, col - 1, col + 1, col - 2, col + 2):
                if self.x((c, row)) is not None:
                    return c, row
            if any(supports(self.view, c, row) for c in (col - 1, col, col + 1)):
                return None                            # a floor it cannot stand on
        return None

    def flames(self, x: float, row: int) -> list[Node]:
        """The vents whose flame would touch the foe standing at ``x`` on this floor."""
        box = self.body(x, row).box()
        return [(c, r) for c, r in self.vents
                if box[0] < c * TILE + 7 and c * TILE + 1 < box[2] and box[1] < r * TILE
                and (r - self.flame_rows) * TILE < box[3]]

    # ------------------------------------------------------------ steps
    def steps(self, node: Node) -> list[Step]:
        """Every way on from this place."""
        if node not in self._steps:
            if self.work <= 0:
                raise _OutOfWork
            self.work -= 1
            self._steps[node] = self._ways(node) if self.x(node) is not None else []
        return self._steps[node]

    def walks(self, node: Node) -> list[Step]:
        """The walks on from this place, to the column on either side."""
        if node not in self._walks:
            self._walks[node] = [w for w in (self._walk(node, -1), self._walk(node, 1)) if w]
        return self._walks[node]

    def _ways(self, node: Node) -> list[Step]:
        m, out = self.moves, list(self.walks(node))
        for direction in (-1, 1):
            walk = next((w for w in out if w.end[0] - node[0] == direction), None)
            if m.drop and not walk:
                drop = self._drop(node, direction)
                if drop:
                    out.append(drop)
            if self._worth_a_hop(node, direction):
                for vx, vy in m.hops:
                    hop = self.hop(node, direction * vx, vy)
                    if hop and hop.end not in {s.end for s in out}:
                        out.append(hop)
        if m.climb_speed > 0:
            out += self._climbs(node)
        return out

    def _walk(self, node: Node, direction: int) -> Step | None:
        col, row = node
        nxt = (col + direction, row)
        x0, x1 = self.x(node), self.x(nxt)
        if x0 is None or x1 is None:
            return None
        middle = self.body((x0 + x1) / 2, row)
        if not self._stands(middle):
            return None
        kick = self.view is not self.room and not fits(self.body(x1, row), self.room)
        cost = abs(x1 - x0) / self.moves.speed + (self.moves.kick if kick else 0.0)
        return Step(How.WALK, node, nxt, cost=cost, kick=kick)

    def _drop(self, node: Node, direction: int) -> Step | None:
        """Walk off the ledge and fall: on the ground it walks, in the air it drops straight down."""
        m, x = self.moves, self.x(node)
        assert x is not None
        b = self.body(x, node[1])
        t, left = 0.0, False
        while t < DROP_LIMIT:
            b.vx = direction * m.speed if b.grounded else 0.0
            result = move(b, self.view, STEP_TIME, m.gravity, m.max_fall)
            t += STEP_TIME
            if self._spiked(b):
                return None
            if not b.grounded:
                left = True
            elif left or result.landed:
                break
            elif abs(b.x - x) > LEDGE_REACH * TILE or result.hit_wall:
                return None                            # no ledge here
        else:
            return None
        end = self._landing(b)
        if end is None or not node[1] < end[1] <= node[1] + m.drop:
            return None
        return Step(How.DROP, node, end, vx=direction * m.speed, cost=t)

    def _worth_a_hop(self, node: Node, direction: int) -> bool:
        """A hop is weighed where walking on is barred a few tiles ahead, or where there is something to land
        on up ahead."""
        m = self.moves
        if not m.hops:
            return False
        ahead = node
        for _ in range(RUN_UP):
            ahead = next((w.end for w in self.walks(ahead) if w.end[0] - ahead[0] == direction), None)
            if ahead is None:
                return True
        vx = max(abs(h[0]) for h in m.hops)
        vy = max(h[1] for h in m.hops)
        rise = math.ceil(vy * vy / (2 * m.gravity) / TILE)
        across = math.ceil(2 * vy / m.gravity * vx / TILE) + 1
        col, row = node
        return any(supports(self.view, col + direction * k, r) and not supports(self.view, col + direction * k, r - 1)
                   for k in range(0, across + 1) for r in range(row - rise, row))

    def hop(self, node: Node, vx: float, vy: float) -> Step | None:
        """A hop or leap played out with the game's physics: where it comes down, if it lands safely."""
        m, x = self.moves, self.x(node)
        assert x is not None
        b = self.body(x, node[1])
        b.vy, b.grounded, b.apex = -vy, False, b.y
        t = 0.0
        while t < FLIGHT_LIMIT:
            b.vx = vx
            landed = move(b, self.view, STEP_TIME, m.gravity, m.max_fall).landed
            t += STEP_TIME
            if self._spiked(b):
                return None                            # it would graze the spikes on the way
            if landed:
                break
        else:
            return None
        end = self._landing(b)
        if end is None or end == node:
            return None
        if m.hop_drop is not None and end[1] - node[1] > m.hop_drop:
            return None
        return Step(How.LEAP if m.leap else How.HOP, node, end, vx=vx, cost=t + m.hop_pause)

    def _landing(self, b: Body) -> Node | None:
        """The place a body that has just come down stands on, if it is safe."""
        if not self._stands(b):
            return None
        node = (b.column, round(b.y / TILE))
        return node if self.x(node) is not None else None

    def _climbs(self, node: Node) -> list[Step]:
        """Up or down the ladder in this column, to where it ends at a floor."""
        m, (col, row) = self.moves, node
        out = []
        for way in (-1, 1):
            b = self.body(col * TILE + TILE / 2, row, m.climb_width / 2)
            if way < 0 and not any(self.view.kind(col, r) is Tile.LADDER for r in b.rows()):
                continue
            if way > 0 and self.view.kind(col, row) is not Tile.LADDER:
                continue
            moved = 0.0
            for _ in range(ROWS * TILE // round(CLIMB_STEP) + 2):
                result = climb(b, self.view, way * CLIMB_STEP)
                moved += CLIMB_STEP
                if result.blocked or result.fell:
                    break
                if result.stepped_off:
                    end = (col, round(b.y / TILE))
                    if end != node and self.x(end) is not None:
                        out.append(Step(How.CLIMB, node, end, vx=float(way), cost=moved / m.climb_speed))
                    break
        return out

    # ----------------------------------------------------------- search
    def segment(self, node: Node) -> frozenset[Node]:
        """The places joined to this one by walking (through barrels too, for a foe that kicks them)."""
        if node not in self._segment:
            seen, todo = {node}, [node]
            while todo:
                for step in self.walks(todo.pop()):
                    if step.end not in seen:
                        seen.add(step.end)
                        todo.append(step.end)
            group = frozenset(seen)
            for member in group:
                self._segment[member] = group
        return self._segment[node]

    def route(self, start: Node, goals: frozenset[Node], limit: int = 3000) -> list[Step] | None:
        """The quickest way from ``start`` to any of ``goals`` (weighing at most ``limit`` places), or None.

        None with :attr:`unfinished` set means it ran out of work: ask again later.
        """
        self.unfinished = False
        if start in goals:
            return []
        key = (self.segment(start), frozenset(goals))
        if key in self._failed:
            return None
        try:
            path = self._search(start, goals, limit)
        except _OutOfWork:
            self.unfinished = True
            return None
        if path is None:
            self._failed.add(key)                      # nor will there be one until the room changes
        return path

    def _search(self, start: Node, goals: frozenset[Node], limit: int) -> list[Step] | None:
        columns = sorted({c for c, _ in goals})

        def ahead(node: Node) -> float:          # the least time left: running flat out sideways to the goal
            col = node[0]
            gap = 0 if columns[0] <= col <= columns[-1] else min(abs(col - columns[0]), abs(col - columns[-1]))
            return max(0, gap - 1) * TILE / self.fastest

        best: dict[Node, float] = {start: 0.0}
        came: dict[Node, Step] = {}
        queue: list[tuple[float, int, Node]] = [(ahead(start), 0, start)]
        order, done = 0, set()
        while queue and len(best) <= limit:
            _, _, node = heapq.heappop(queue)
            if node in done:
                continue
            done.add(node)
            cost = best[node]
            if node in goals:
                path = []
                while node != start:
                    path.append(came[node])
                    node = came[node].start
                return path[::-1]
            for step in self.steps(node):
                total = cost + step.cost
                if total < best.get(step.end, math.inf):
                    best[step.end], came[step.end] = total, step
                    order += 1
                    heapq.heappush(queue, (total + ahead(step.end), order, step.end))
        return None
