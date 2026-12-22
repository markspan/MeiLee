"""The map being edited: rooms as drafts, everything that can be done to them, undo, checks and saving.

Pure Python with no pygame, so the editor's behaviour is tested without a
window. What the user should know is collected in :attr:`Document.notes`.
"""

from __future__ import annotations

import copy
from collections.abc import Iterator
from dataclasses import dataclass, field
from enum import Enum, auto
from pathlib import Path

from ..level import (
    COLUMNS,
    FIXED,
    FLOOR,
    GATE_GROUPS,
    OPPOSITE,
    ROWS,
    SIDES,
    SOLID,
    STEP,
    STYLE_KEYS,
    THEMES,
    Room,
    Tile,
    backdrops_for,
    file_header,
    format_rooms,
    layout,
    make_room,
    parse_rooms,
    tile_of,
    validate,
)
from ..levelcheck import check, cramped, shut_in, stranded, unjumpable
from ..palette import PALETTES
from .catalogue import BY_CHAR, Block, Only, Place

HISTORY = 200                    # steps that can be undone
NOTES = 3                        # messages kept

Cell = tuple[int, int]           # column, row


class Tone(Enum):
    """What kind of message a note is."""

    PLAIN = auto()
    QUIET = auto()
    GOOD = auto()
    BAD = auto()


@dataclass(slots=True)
class Draft:
    """A room being edited."""

    key: str
    name: str
    theme: str
    rows: list[list[str]]
    exits: dict[str, str]
    unlocks: set[str] = field(default_factory=set)
    style: dict[str, str] = field(default_factory=dict)
    persist: str = ""

    @classmethod
    def from_room(cls, room: Room) -> Draft:
        return cls(room.key, room.name, room.theme, [list(r) for r in room.rows], dict(room.exits), set(room.unlocks),
                   dict(room.style), room.persist)

    def room(self) -> Room:
        return make_room(self.key, self.name, self.theme, self.rows, self.exits, self.unlocks, self.style, self.persist)

    def tile(self, col: int, row: int) -> Tile:
        """The tile at a cell; what lies outside the room counts as stone."""
        return tile_of(self.rows[row][col]) if inside(col, row) else Tile.STONE

    def cells(self, char: str) -> list[Cell]:
        return [(c, r) for r, line in enumerate(self.rows) for c, ch in enumerate(line) if ch == char]

    def look(self, key: str) -> str:
        """A style setting, or its default."""
        return self.style.get(key, STYLE_KEYS[key][0])


def inside(col: int, row: int) -> bool:
    return 0 <= col < COLUMNS and 0 <= row < ROWS


class Document:
    """The whole map, the room in view, and what can be done to them."""

    def __init__(self, path: Path, start: str | None = None) -> None:
        self.path = path
        text = path.read_text(encoding="utf-8")
        self.header = file_header(text)
        self.drafts = {key: Draft.from_room(room) for key, room in parse_rooms(text).items()}
        self.key = start if start in self.drafts else next(iter(self.drafts))
        self.versions: dict[str, int] = {}               # goes up with every change to a room
        self.dirty = False
        self.notes: list[tuple[str, Tone]] = []
        self._past: list[tuple[dict[str, Draft], str]] = []
        self._future: list[tuple[dict[str, Draft], str]] = []
        self._problems: list[str] | None = None

    # ------------------------------------------------------------- the basics
    @property
    def draft(self) -> Draft:
        """The room in view."""
        return self.drafts[self.key]

    @property
    def problems(self) -> list[str]:
        """What the game's own checks find wrong, worked out again after a change."""
        if self._problems is None:
            self._problems = validate(self.rooms())
        return self._problems

    def rooms(self) -> dict[str, Room]:
        return {key: draft.room() for key, draft in self.drafts.items()}

    def say(self, text: str, tone: Tone = Tone.PLAIN) -> None:
        self.notes = [*self.notes, (text, tone)][-NOTES:]

    def changed(self, key: str) -> None:
        self.versions[key] = self.versions.get(key, 0) + 1
        self.dirty = True
        self._problems = None

    # ------------------------------------------------------------------- undo
    def remember(self) -> None:
        """Keep the map as it is now, for undo."""
        self._past.append((copy.deepcopy(self.drafts), self.key))
        del self._past[:-HISTORY]
        self._future.clear()

    def settle(self) -> None:
        """After a stroke: forget the step if it changed nothing, so undo never seems to do nothing."""
        if self._past and self._past[-1][0] == self.drafts:
            self._past.pop()

    def undo(self) -> None:
        self._travel(self._past, self._future, "Nothing to undo")

    def redo(self) -> None:
        self._travel(self._future, self._past, "Nothing to redo")

    def _travel(self, source: list, other: list, nothing: str) -> None:
        if not source:
            self.say(nothing, Tone.QUIET)
            return
        other.append((copy.deepcopy(self.drafts), self.key))
        self.drafts, self.key = source.pop()
        for key in self.drafts:
            self.changed(key)

    # --------------------------------------------------------------- painting
    def paint(self, col: int, row: int, char: str) -> None:
        """Set one cell (call :meth:`remember` once per stroke before)."""
        draft = self.draft
        if not inside(col, row) or draft.rows[row][col] == char:
            return
        self._move_the_only_one(char, col, row)
        draft.rows[row][col] = char
        self.changed(draft.key)
        self._mirror(draft, col, row)

    def _move_the_only_one(self, char: str, col: int, row: int) -> None:
        """Take away the others of a block there can be only one of."""
        block = BY_CHAR.get(char)
        if block is None or block.only is Only.MANY:
            return
        places = self.drafts.values() if block.only is Only.ONE_IN_WORLD else [self.draft]
        for other in places:
            for c, r in other.cells(char):
                if (other.key, c, r) != (self.key, col, row):
                    other.rows[r][c] = "."
                    self.changed(other.key)
                    if other.key != self.key:
                        self.say(f"{block.name}: moved here from {other.name}", Tone.GOOD)

    def fill(self, a: Cell, b: Cell, char: str) -> None:
        """Fill the rectangle between two cells."""
        for row in range(max(a[1], b[1]), min(a[1], b[1]) - 1, -1):
            for col in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
                self.paint(col, row, char)

    def flood(self, col: int, row: int, char: str) -> None:
        """Fill the whole area of equal cells round this one."""
        old = self.draft.rows[row][col]
        if old == char:
            return
        waiting = [(col, row)]
        while waiting:
            c, r = waiting.pop()
            if inside(c, r) and self.draft.rows[r][c] == old:
                self.paint(c, r, char)
                waiting += [(c - 1, r), (c + 1, r), (c, r - 1), (c, r + 1)]

    def _mirror(self, draft: Draft, col: int, row: int) -> None:
        """Keep the matching edge of a linked room in step with this one."""
        char = draft.rows[row][col]
        if col in (0, COLUMNS - 1):
            other = self.drafts.get(draft.exits.get("left" if col == 0 else "right", ""))
            if other is not None:
                there = COLUMNS - 1 - col
                match = _across(char)
                if _across(other.rows[row][there]) != match:
                    self._match(other, there, row, match)
        if row in (0, ROWS - 1):
            other = self.drafts.get(draft.exits.get("up" if row == 0 else "down", ""))
            if other is not None:
                there = ROWS - 1 - row
                here_climbs, there_climbs = (tile_of(ch) is Tile.LADDER for ch in (char, other.rows[there][col]))
                if here_climbs and not there_climbs:
                    self._match(other, col, there, char)
                elif there_climbs and not here_climbs:
                    walled = any(other.tile(c, there) in FIXED for c in (col - 1, col + 1))
                    self._match(other, col, there, "#" if walled else ".")

    def _match(self, other: Draft, col: int, row: int, char: str) -> None:
        other.rows[row][col] = char
        self.changed(other.key)
        self.say(f"The edge of {other.name} was changed to match", Tone.QUIET)

    # ----------------------------------------------------------------- things
    def landing(self, block: Block, col: int, row: int) -> Cell | None:
        """Where a block comes to rest when it is put down at a cell, or None if it cannot be there."""
        if block.place is Place.CELL:
            return col, row
        if block.place is Place.WATER:
            surface = next((r for r in range(ROWS) if self.draft.tile(col, r) is Tile.WATER), 0)
            return (col, surface - 1) if surface and self.draft.tile(col, surface - 1) not in FLOOR else None
        if block.place is Place.CEILING:
            search: Iterator[int] = iter(range(row, 0, -1))
            rest = next((r for r in search if self.draft.tile(col, r - 1) in FLOOR), None)
        else:
            while row > 0 and self.draft.tile(col, row) in SOLID:           # pointed into the floor: up out of it
                row -= 1
            rest = next((r for r in range(row, ROWS) if self.draft.tile(col, r + 1) in FLOOR), None)
        return (col, rest) if rest is not None and self._fits(block, col, rest) else None

    def _fits(self, block: Block, col: int, row: int) -> bool:
        rows = range(row, row + block.tall) if block.place is Place.CEILING else range(row - block.tall + 1, row + 1)
        reach = block.wide // 2
        return not any(self.draft.tile(c, r) in SOLID for c in range(col - reach, col + reach + 1) if 0 <= c < COLUMNS
                       for r in rows if r >= 0)

    def why_not(self, block: Block) -> str:
        """Why a block could not be put down, in words."""
        if block.place is Place.WATER:
            return f"{block.name}: needs open water under it"
        if block.place is Place.CEILING:
            return f"{block.name}: needs something to hang from"
        return f"{block.name}: needs a floor and {block.tall} free rows above it"

    def put(self, block: Block, col: int, row: int) -> Cell | None:
        """Put a thing down near a cell, where it fits; says why when it does not."""
        cell = self.landing(block, col, row)
        if cell is None:
            self.say(self.why_not(block), Tone.BAD)
        else:
            self.paint(*cell, block.char)
        return cell

    def thing_at(self, col: int, row: int) -> Cell | None:
        """The cell of the thing seen at a cell: figures are taller and wider than the cell they stand on."""
        if not inside(col, row):
            return None
        here = BY_CHAR[self.draft.rows[row][col]]
        if here.char != ".":
            return col, row
        for reach in (0, 1):
            for c in (col, col - 1, col + 1):
                for r in range(row, min(ROWS, row + 6)):
                    block = BY_CHAR[self.draft.rows[r][c]] if inside(c, r) else here
                    if block.is_thing and block.place is not Place.CEILING and r - row < block.tall \
                            and abs(c - col) <= min(reach, block.wide // 2):
                        return c, r
        return None

    # ------------------------------------------------------------------ rooms
    def goto(self, key: str) -> None:
        if key in self.drafts and key != self.key:
            self.key = key
            self.say(f"Now editing {self.draft.name}", Tone.QUIET)

    def step(self, side: str) -> None:
        """Go to the next room on a side, if there is one."""
        if target := self.draft.exits.get(side):
            self.goto(target)
        else:
            self.say(f"No room {side}: make one under Room, or with Ctrl+Shift+arrow", Tone.QUIET)

    def neighbour(self, side: str) -> str | None:
        """The room that lies on a side of this one on the map, linked or not."""
        places = layout(self.rooms())
        x, y = places.get(self.key, (0, 0))
        spot = (x + STEP[side][0], y + STEP[side][1])
        return next((key for key, place in places.items() if place == spot), None)

    def extend(self, side: str) -> None:
        """Make a new room on a side of this one, or link the room already there."""
        draft = self.draft
        if side in draft.exits:
            self.say(f"There is already a room {side}", Tone.QUIET)
            return
        if side in ("up", "down") and not any(
                draft.tile(c, 0 if side == "up" else ROWS - 1) is Tile.LADDER for c in range(COLUMNS)):
            self.say(f"First put a ladder in the {'top' if side == 'up' else 'bottom'} row", Tone.BAD)
            return
        there = self.neighbour(side)
        if there is not None and OPPOSITE[side] in self.drafts[there].exits:
            self.say(f"{self.drafts[there].name} already leads somewhere else that way", Tone.BAD)
            return
        self.remember()
        if there is not None:
            other = self.drafts[there]
            self.say(f"Linked to {other.name}", Tone.GOOD)
        else:
            number = next(n for n in range(len(self.drafts) + 1, 10_000) if f"room{n}" not in self.drafts)
            other = Draft(f"room{number}", "New Room", draft.theme, _blank(draft.theme), {})
            self.drafts[other.key] = other
            self.say("Made a new room. Give it a name and a look under Room", Tone.GOOD)
        draft.exits[side], other.exits[OPPOSITE[side]] = other.key, draft.key
        self._match_edges(draft, side)
        self.changed(draft.key)
        self.changed(other.key)
        if there is None:
            self.key = other.key

    def _match_edges(self, draft: Draft, side: str) -> None:
        """Make the other room's edge fit this room's: open where this is open, ladders through floors."""
        other = self.drafts[draft.exits[side]]
        if side in ("left", "right"):
            col, there = (0, COLUMNS - 1) if side == "left" else (COLUMNS - 1, 0)
            for r in range(ROWS):
                other.rows[r][there] = _across(draft.rows[r][col])
            return
        row, there = (0, ROWS - 1) if side == "up" else (ROWS - 1, 0)
        step = -1 if side == "up" else 1
        for c, char in enumerate(draft.rows[row]):
            if tile_of(char) is not Tile.LADDER:
                continue
            other.rows[there][c] = char
            r = there + step                                    # carry the ladder on to a floor
            while 0 <= r < ROWS and other.rows[r][c] in "#.":
                if other.rows[r][c] == "." and side == "up":
                    break
                other.rows[r][c] = char
                if side == "down" and r + 1 < ROWS and other.tile(c, r + 1) in SOLID:
                    break
                r += step

    def remove(self) -> None:
        """Take the room in view out of the map; its neighbours lose their way to it."""
        gone = self.draft
        if gone.cells("P") or len(self.drafts) == 1:
            self.say("This room holds the start: move the start first", Tone.BAD)
            return
        self.remember()
        for side, key in gone.exits.items():
            other = self.drafts.get(key)
            if other is None:
                continue
            other.exits.pop(OPPOSITE[side], None)
            if side == "up":                                    # no open floor above nothing
                other.rows[-1] = ["#" if tile_of(ch) in (Tile.AIR, Tile.LADDER) else ch for ch in other.rows[-1]]
            self.changed(key)
        del self.drafts[gone.key]
        self.key = next((key for key in gone.exits.values() if key in self.drafts), next(iter(self.drafts)))
        self.changed(self.key)
        self.say(f"Removed {gone.name}. Undo brings it back", Tone.GOOD)

    # ------------------------------------------------------------ the room's look
    def rename(self, name: str) -> None:
        if name.strip():
            self.remember()
            self.draft.name = name.strip()
            self.changed(self.key)

    def toggle_unlock(self, group: str) -> None:
        """Whether clearing this room helps to open a gate group."""
        self.remember()
        self.draft.unlocks ^= {group}
        self.changed(self.key)

    def set_theme(self, theme: str) -> None:
        """Another light and place; a backdrop that does not suit it goes back to the plain one."""
        if theme not in THEMES or theme == self.draft.theme:
            return
        self.remember()
        self.draft.theme = theme
        if self.draft.look("backdrop") not in backdrops_for(theme):
            self.draft.style.pop("backdrop", None)
        self.changed(self.key)

    def looks(self, key: str) -> tuple[str, ...]:
        """The choices for bricks, grass or backdrop that suit this room, the plain one first."""
        return backdrops_for(self.draft.theme) if key == "backdrop" else STYLE_KEYS[key]

    def set_look(self, key: str, look: str) -> None:
        """Choose bricks, grass or backdrop; the default is not written in the file."""
        if look == self.draft.look(key):
            return
        self.remember()
        if look == STYLE_KEYS[key][0]:
            self.draft.style.pop(key, None)
        else:
            self.draft.style[key] = look
        self.changed(self.key)

    def next_look(self, key: str) -> None:
        """The next of the choices, round and round."""
        choices, now = self.looks(key), self.draft.look(key)
        self.set_look(key, choices[(choices.index(now) + 1) % len(choices)] if now in choices else choices[0])
        self.say(f"{key}: {self.draft.look(key)}", Tone.QUIET)

    # -------------------------------------------------------- checking and saving
    def full_check(self) -> bool:
        """Whether the whole game can be finished, by the same checks as ``python -m MeiLee.levelcheck``."""
        rooms = self.rooms()
        if self.problems:
            self.say(f"{len(self.problems)} problems: they are listed under World", Tone.BAD)
            return False
        report = check(rooms)
        if not report.finishable:
            missed = [self.drafts[key].name for key, seals in report.seals_missed.items() if seals]
            reason = f"jade out of reach in {', '.join(missed[:3])}" if missed else "the Warden cannot be reached"
            self.say(f"Not finishable: {reason}", Tone.BAD)
            return False
        self._problems = [*unjumpable(rooms), *cramped(rooms), *shut_in(rooms, report.reachable), *stranded(rooms)]
        if self._problems:
            self.say(f"Finishable, but with {len(self._problems)} unfair places: see World", Tone.BAD)
            return False
        self.say(f"The game can be finished. Gates open in the order {' '.join(report.opened)}", Tone.GOOD)
        return True

    def save(self) -> None:
        """Write the room file, by way of a second file so a failure never leaves half a map."""
        beside = self.path.with_suffix(".new")
        beside.write_text(format_rooms(self.rooms(), self.header), encoding="utf-8")
        beside.replace(self.path)
        self.dirty = False
        if self.problems:
            self.say(f"Saved {len(self.drafts)} rooms, with {len(self.problems)} problems", Tone.BAD)
        else:
            self.say(f"Saved {len(self.drafts)} rooms", Tone.GOOD)


def _across(char: str) -> str:
    """What a cell on a side edge asks of the cell across it: stone, water or a way through."""
    tile = tile_of(char)
    return "#" if tile in FIXED else "w" if tile is Tile.WATER else "."


def _blank(theme: str) -> list[list[str]]:
    """An empty room: a floor under the open sky, or walls all round."""
    if PALETTES[theme].kind == "sky":
        return [["."] * COLUMNS for _ in range(ROWS - 1)] + [["#"] * COLUMNS]
    wall, open_row = ["#"] * COLUMNS, ["#", *["."] * (COLUMNS - 2), "#"]
    return [list(wall), *(list(open_row) for _ in range(1, 16)), *(list(wall) for _ in range(16, ROWS))]


__all__ = ["GATE_GROUPS", "SIDES", "Cell", "Document", "Draft", "Tone", "inside"]
