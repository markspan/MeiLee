"""Can the game be finished? A reachability check over the rooms.

Works at tile level with conservative movement limits (well inside what
Mei Lee can actually do): walk, drop down a ledge (no further than a fall that
hurts), hop up to two tiles or across a gap of up to four, climb ladders and
use exits. Crates and barrels count as cleared away, since Mei Lee can
always smash or roll them. Starting with every gate shut, it collects the seals it can reach,
opens the gate groups whose rooms are cleared, and repeats. The game can be
finished when every seal is reachable and Mei Lee can reach the Warden.

It also plays a jump over every spike pit up to :data:`JUMPABLE` tiles wide,
from each side with room to run up, with the game's own rules: a ceiling too
low to jump under makes a pit that cannot be crossed (:func:`unjumpable`).
Spikes and sliding blades where a ceiling is too low for a full jump are
listed too (:func:`cramped`): they do not belong there::

    python -m MeiLee.levelcheck
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field

from .config import load_config
from .level import COLUMNS, FLOOR, PROPS, ROWS, SOLID, TILE, Marker, Room, Tile, load_rooms, start_room
from .physics import headroom, supports
from .world import Controls, Game, Mode, RoomView, jump_rows

BODY_ROWS = 4            # tiles a standing body occupies above its feet
MAX_DROP = 11            # rows; a longer fall hurts
HOP_UP = 2               # rows
HOP_ACROSS = 4           # columns
ARC_ROWS = 6             # head room a jump needs above the lower floor
JUMPABLE = 4             # spike pits up to this many tiles wide must be jumpable from both sides
RUN_UP = 3               # tiles from the pit where a test jump starts its run
TAKE_OFF = (0, 2, 4, 6, 8, 10, 12)       # pixels before the pit's edge to try jumping from
CALM = ("enemies.crow_entry=999", "enemies.golem_wake_range=-1", "enemies.archer_entry=999",
        "enemies.chariot_entry=999", "enemies.warden_throw_every=999")

Node = tuple[str, int, int]          # room, column, floor row (feet on top of that row)


@dataclass(slots=True)
class Report:
    reachable: set[Node] = field(default_factory=set)
    seals_reached: dict[str, set[tuple[int, int]]] = field(default_factory=dict)
    seals_missed: dict[str, set[tuple[int, int]]] = field(default_factory=dict)
    opened: list[str] = field(default_factory=list)
    warden_reached: bool = False

    @property
    def finishable(self) -> bool:
        return self.warden_reached and not any(self.seals_missed.values())


def _props(room: Room) -> set[tuple[int, int]]:
    return {(c, r) for r in range(ROWS) for c in range(COLUMNS) if room.tile(c, r) in PROPS}


def _free(view: RoomView, col: int, row: int) -> bool:
    return view.kind(col, row) not in SOLID


def _standable(view: RoomView, col: int, row: int) -> bool:
    if not (0 <= col < COLUMNS and 0 < row < ROWS + 1) or not supports(view, col, row):
        return False
    if view.kind(col, row - 1) is Tile.SPIKES:
        return False
    body = range(row - BODY_ROWS, row)
    if not all(_free(view, col, r) for r in body):
        return False
    # Mei Lee is wider than a tile: one neighbouring column must be clear as well.
    return any(all(_free(view, side, r) for r in body) for side in (col - 1, col + 1))


def _segments(view: RoomView) -> list[tuple[int, int, int]]:
    """Ladder runs inside the room: column, top row, bottom row."""
    runs = []
    for col in range(COLUMNS):
        row = 0
        while row < ROWS:
            if view.kind(col, row) is Tile.LADDER:
                top = row
                while row + 1 < ROWS and view.kind(col, row + 1) is Tile.LADDER:
                    row += 1
                runs.append((col, top, row))
            row += 1
    return runs


def _moves(key: str, view: RoomView, col: int, row: int) -> list[Node]:
    out: list[Node] = []
    for step in (-1, 1):
        side = col + step
        if _standable(view, side, row):
            out.append((key, side, row))
        elif 0 <= side < COLUMNS and all(_free(view, side, r) for r in range(row - BODY_ROWS, row)):
            for below in range(row + 1, min(ROWS, row + MAX_DROP) + 1):
                if not _free(view, side, below - 1):
                    break
                if _standable(view, side, below):
                    out.append((key, side, below))
                    break
        for reach in range(2, HOP_ACROSS + 1):
            target = col + step * reach
            for target_row in range(row - HOP_UP, row + 4):
                if not _standable(view, target, target_row):
                    continue
                if target_row < row and reach > HOP_ACROSS - 1:
                    continue
                low = min(row, target_row)
                span = range(min(col, target), max(col, target) + 1)
                if all(_free(view, c, r) for c in span for r in range(low - ARC_ROWS, low)) and all(
                        _free(view, target, r) for r in range(low, target_row)):
                    out.append((key, target, target_row))
    return out


def _ladder_nodes(key: str, view: RoomView, col: int, top: int, bottom: int) -> list[Node]:
    nodes = []
    if _standable(view, col, top) and view.kind(col, top - 1) is not Tile.LADDER:
        nodes.append((key, col, top))
    if _standable(view, col, bottom + 1):
        nodes.append((key, col, bottom + 1))
    for row in range(top, bottom + 2):
        for side in (col - 1, col + 1):
            if _standable(view, side, row):
                nodes.append((key, side, row))
    return nodes


def check(rooms: dict[str, Room]) -> Report:
    seals = {k: set(r.positions(Tile.SEAL)) for k, r in rooms.items()}
    report = Report()
    open_groups: set[str] = set()
    while True:
        report.reachable, reached, warden = _explore(rooms, open_groups)
        cleared = {k for k in rooms if seals[k] and reached[k] >= seals[k]}
        newly = sorted(g for g in {g for r in rooms.values() for g in r.unlocks} - open_groups
                       if all(k in cleared for k, r in rooms.items() if g in r.unlocks))
        if not newly:
            break
        open_groups |= set(newly)
        report.opened += newly
    report.seals_reached = {k: reached[k] & seals[k] for k in rooms}
    report.seals_missed = {k: seals[k] - reached[k] for k in rooms}
    report.warden_reached = warden
    return report


def _explore(rooms: dict[str, Room], open_groups: set[str]) -> tuple[set[Node], dict[str, set], bool]:
    views = {k: RoomView(r, set(), open_groups, cleared=_props(r)) for k, r in rooms.items()}
    graph: dict[Node, set[Node]] = defaultdict(set)
    climbable: dict[str, list[tuple[int, int, int, list[Node]]]] = {}
    for key, view in views.items():
        climbable[key] = []
        for col, top, bottom in _segments(view):
            nodes = _ladder_nodes(key, view, col, top, bottom)
            climbable[key].append((col, top, bottom, nodes))
            for a in nodes:
                graph[a].update(n for n in nodes if n != a)
    # ladders that continue through the top or bottom edge into the next room
    for key, room in rooms.items():
        for col, top, _bottom, nodes in climbable[key]:
            if top == 0 and "up" in room.exits:
                for c2, _t2, b2, others in climbable[room.exits["up"]]:
                    if c2 == col and b2 == ROWS - 1:
                        for a in nodes:
                            graph[a].update(others)
                        for b in others:
                            graph[b].update(nodes)
    start_key, col, row = start_room(rooms)
    start: Node = (start_key, col, row + 1)
    seen, todo = {start}, [start]
    while todo:
        node = todo.pop()
        key, col, row = node
        view, room = views[key], rooms[key]
        nexts = set(graph[node]) | set(_moves(key, view, col, row))
        if col == COLUMNS - 1 and "right" in room.exits:
            nexts.add((room.exits["right"], 0, row))
        if col == 0 and "left" in room.exits:
            nexts.add((room.exits["left"], COLUMNS - 1, row))
        for nxt in nexts:
            if nxt not in seen and _standable(views[nxt[0]], nxt[1], nxt[2]):
                seen.add(nxt)
                todo.append(nxt)
    reached: dict[str, set[tuple[int, int]]] = defaultdict(set)
    for key, col, row in seen:
        for c in (col - 1, col, col + 1):
            for r in range(row - ARC_ROWS, row):
                reached[key].add((c, r))
    for key in rooms:
        for col, top, bottom, nodes in climbable[key]:
            if any(n in seen for n in nodes):
                for c in (col - 1, col, col + 1):
                    for r in range(top - BODY_ROWS, bottom + 1):
                        reached[key].add((c, r))
    warden = any((k, c, r + 1) in seen or (k, c - 1, r + 1) in seen or (k, c + 1, r + 1) in seen
                 for k, room in rooms.items() for c, r in room.positions(Marker.WARDEN))
    return seen, reached, warden


def spike_pits(room: Room) -> list[tuple[int, int, int]]:
    """Runs of spikes: row, first and last column."""
    pits = []
    for row in range(ROWS):
        col = 0
        while col < COLUMNS:
            if room.tile(col, row) is Tile.SPIKES:
                first = col
                while col + 1 < COLUMNS and room.tile(col + 1, row) is Tile.SPIKES:
                    col += 1
                pits.append((row, first, col))
            col += 1
    return pits


def _jump(rooms: dict[str, Room], key: str, row: int, first: int, last: int, direction: int,
          take_off: int) -> bool:
    """Run up to the pit and jump it; True when Mei Lee lands safely on the far side."""
    start = first - RUN_UP if direction > 0 else last + RUN_UP
    g = Game(load_config(overrides=list(CALM)), rooms, start=(key, start, row))
    s, b = g.state, g.state.player.body
    blows = s.blows
    edge = first * TILE - take_off if direction > 0 else (last + 1) * TILE + take_off
    run = Controls(left=direction < 0, right=direction > 0)

    def tick(controls: Controls) -> bool:
        g.update(controls, 1 / 50)
        s.reading = None                                  # no stopping to read on the way
        return s.blows == blows and s.room == key

    for _ in range(150):
        if (b.right >= edge) if direction > 0 else (b.left <= edge):
            break
        if not tick(run):
            return False
    if not tick(Controls(left=direction < 0, right=direction > 0, up=True)):
        return False
    for _ in range(100):
        if not tick(run):
            return False
        if b.grounded and s.player.mode in (Mode.STAND, Mode.RUN):
            break
    for _ in range(15):                                   # and walk on a little
        if not tick(run):
            return False
    return b.left >= (last + 1) * TILE if direction > 0 else b.right <= first * TILE


def _run_up(room: Room, col: int, row: int) -> bool:
    """Whether Mei Lee can stand at this place to start a run at a pit."""
    return (0 < col < COLUMNS - 1 and row + 1 < ROWS and room.tile(col, row) not in SOLID
            and room.tile(col, row + 1) in FLOOR)


def unjumpable(rooms: dict[str, Room]) -> list[str]:
    """Spike pits up to :data:`JUMPABLE` tiles wide that Mei Lee cannot jump from a side she can run up on."""
    problems = []
    for key, room in rooms.items():
        for row, first, last in spike_pits(room):
            if last - first + 1 > JUMPABLE:
                continue                                  # wider pits are bridged, not jumped
            for direction, side in ((1, "left"), (-1, "right")):
                if not _run_up(room, first - RUN_UP if direction > 0 else last + RUN_UP, row):
                    continue                              # no run-up on this side
                if not any(_jump(rooms, key, row, first, last, direction, t) for t in TAKE_OFF):
                    problems.append(f"{key}: spikes at {first}-{last} on row {row} cannot be jumped "
                                    f"from the {side}")
    return problems


def cramped(rooms: dict[str, Room]) -> list[str]:
    """Spikes and blades in places where a ceiling cuts Mei Lee's jump short.

    A pit needs full headroom over its spikes and over the tile to either side (unless that is a
    step up); a blade needs it where it starts (it turns back before low ceilings by itself).
    """
    cfg = load_config()
    rows, clearance = jump_rows(cfg), cfg.hazards.blade_clearance
    problems = []
    for key, room in rooms.items():
        view = RoomView(room, set(), set(), cleared=_props(room))
        for row, first, last in spike_pits(room):
            if any(_free(view, c, row) and not headroom(view, c, row, rows)
                   for c in range(max(0, first - 1), min(COLUMNS - 1, last + 1) + 1)):
                problems.append(f"{key}: the ceiling over the spikes at {first}-{last} on row {row} is too low to jump")
        for col, row in room.positions(Marker.BLADE):
            if not all(headroom(view, c, row, rows) for c in _blade_reach(view, col, row, clearance)):
                problems.append(f"{key}: the ceiling over the blade at {col},{row} is too low to jump")
    return problems


def _blade_reach(view: RoomView, col: int, row: int, reach: int) -> list[int]:
    """The columns of a blade's floor up to ``reach`` tiles from where it starts."""
    out = [col]
    for step in (-1, 1):
        c = col + step
        while 0 <= c < COLUMNS and abs(c - col) <= reach and _free(view, c, row) and supports(view, c, row + 1):
            out.append(c)
            c += step
    return out


def main() -> int:
    rooms = load_rooms()
    report = check(rooms)
    print("gates opened in order:", " ".join(report.opened) or "none")
    for key, missed in report.seals_missed.items():
        if missed:
            print(f"{key}: unreachable seals at {sorted(missed)}")
    print("Warden reachable:", report.warden_reached)
    pits = unjumpable(rooms)
    print("\n".join(pits) if pits else "every spike pit can be jumped")
    low = cramped(rooms)
    print("\n".join(low) if low else "no spikes or blades under a low ceiling")
    print("finishable" if report.finishable else "NOT finishable")
    return 0 if report.finishable and not pits and not low else 1


if __name__ == "__main__":
    raise SystemExit(main())
