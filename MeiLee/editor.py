"""A visual level editor for the rooms of the monastery.

    python -m MeiLee --edit [ROOM]

The room is shown as it looks in the game. Choose a tile or a figure in the
palette (or type its map character) and paint with the mouse; the problems
the game's checks find are listed as you go, and F9 plays the room from the
mouse position without saving.

Mouse
    left drag          paint                right drag      erase
    middle click       pick the tile under the mouse (or Alt + left)
    Shift + left drag  fill a rectangle
    mini map           click a room to edit it

Keys
    # = H ^ o v b c g W P x k s f a, A-G, I-N   choose what to paint (the map characters)
    1 2 3 4 5 6 7 8 9 0               air, stone, platform, ladder, spikes, seal, vent, blade, Crow, Golem
    Ctrl + arrow                      go to the room that way
    Ctrl + Shift + arrow              make a new room that way (or link the one already there)
    F2 name, T theme, U unlocks, F4 grid, F5 full check, F9 play-test, F1 help
    F6 bricks, F7 grass, F8 backdrop (each press picks the next look)
    Ctrl+Z / Ctrl+Y undo / redo, Ctrl+S save, Esc leave

Painting a room's edge where it leads to another room keeps the other room's
matching edge in step: walls and gaps on left and right edges, ladders on
top and bottom ones.
"""

from __future__ import annotations

import copy
import math
from dataclasses import dataclass, field
from pathlib import Path

import pygame

from .animation import Pose
from .app import KeyMap
from .config import Config
from .figures import FigureDrawer
from .icon import dress_window
from .items import Loot
from .level import (
    COLUMNS,
    FIXED,
    GATE_GROUPS,
    OPPOSITE,
    ROWS,
    SIDES,
    SOLID,
    STEP,
    STYLE_KEYS,
    THEMES,
    TILE,
    Room,
    backdrops_for,
    file_header,
    format_rooms,
    layout,
    make_room,
    parse_rooms,
    rooms_file,
    tile_of,
    validate,
)
from .levelcheck import check, cramped, unjumpable
from .props import PropArt
from .render import DIM, HUD_BG, HUD_LINE, JADE, RED, TEXT, Renderer
from .scenery import PALETTES, BladeArt, TileArt, draw_seal, mix, render_static, shade
from .world import Game, Phase

PALETTE: tuple[tuple[str, str], ...] = (
    (".", "AIR"), ("#", "STONE"), ("=", "PLATFORM"), ("H", "LADDER"), ("%", "NET"), ("~", "VINE"),
    ("^", "SPIKES"), ("o", "SEAL"),
    ("v", "VENT"), ("b", "BLADE"), ("c", "CROW"), ("g", "GOLEM"), ("W", "WARDEN"), ("t", "ARCHER"), ("R", "CHARIOT"),
    ("P", "START"),
    ("x", "CRATE"), ("k", "BARREL"), ("s", "BOOK"), ("f", "PEACH"), ("a", "CHARM"),
    *((g, f"GATE {g}") for g in GATE_GROUPS),
)
NUMBER_KEYS = ".#=H^ovbcg"                  # 1 2 3 4 5 6 7 8 9 0
FIGURES = {"c": "crow", "g": "golem", "W": "warden", "t": "archer", "R": "chariot", "P": "mei"}
TREASURES = {"f": Loot.PEACH, "a": Loot.CHARM}
ONLY_ONE = {"P": "start", "W": "Warden"}   # placing one elsewhere removes the old one
PANEL_W, TOP_BAR, BOTTOM_BAR = 300, 40, 100
SWATCH = 46
HISTORY = 200
ARROWS = {pygame.K_LEFT: "left", pygame.K_RIGHT: "right", pygame.K_UP: "up", pygame.K_DOWN: "down"}


LOOK_KEYS = {pygame.K_F6: "bricks", pygame.K_F7: "grass", pygame.K_F8: "backdrop"}


@dataclass
class Draft:
    """A room being edited."""

    key: str
    name: str
    theme: str
    rows: list[list[str]]
    exits: dict[str, str]
    unlocks: set[str]
    style: dict[str, str] = field(default_factory=dict)
    persist: str = ""

    @classmethod
    def from_room(cls, room: Room) -> Draft:
        return cls(room.key, room.name, room.theme, [list(r) for r in room.rows], dict(room.exits), set(room.unlocks),
                   dict(room.style), room.persist)

    def room(self) -> Room:
        return make_room(self.key, self.name, self.theme, self.rows, self.exits, self.unlocks, self.style,
                         self.persist)


def editor_detail(default: int = 3) -> int:
    """The largest detail whose editor window fits the desktop (at least 2)."""
    try:
        width, height = pygame.display.get_desktop_sizes()[0]
    except (pygame.error, IndexError):
        return default
    for detail in (4, 3):
        if COLUMNS * TILE * detail + PANEL_W <= width * 0.96 and \
                TOP_BAR + ROWS * TILE * detail + BOTTOM_BAR <= height * 0.9:
            return detail
    return 2


class Editor:
    """The editor's state and window; :meth:`run` until the user leaves."""

    def __init__(self, cfg: Config, path: Path | None = None, start: str | None = None, detail: int | None = None):
        pygame.init()
        self.cfg = cfg
        self.path = path or rooms_file()
        text = self.path.read_text(encoding="utf-8")
        self.header = file_header(text)
        self.drafts = {k: Draft.from_room(r) for k, r in parse_rooms(text).items()}
        self.key = start if start in self.drafts else next(iter(self.drafts))
        self.d = detail or editor_detail()
        self.tile = TILE * self.d
        self.room_size = (COLUMNS * self.tile, ROWS * self.tile)
        size = (self.room_size[0] + PANEL_W, TOP_BAR + self.room_size[1] + BOTTOM_BAR)
        dress_window()
        self.screen = pygame.display.set_mode(size)
        pygame.display.set_caption("The Adventures of Mei Lee: level editor")
        self.renderer = Renderer(self.d)
        self.text = self.renderer.text
        self.icons = FigureDrawer(1)
        self.blade = BladeArt(self.d)
        self.selected = "#"
        self.grid = True
        self.help = False
        self.dirty = False
        self.undo_stack: list[tuple[dict[str, Draft], str]] = []
        self.redo_stack: list[tuple[dict[str, Draft], str]] = []
        self.versions: dict[str, int] = {}
        self._statics: dict[str, tuple[int, pygame.Surface]] = {}
        self._swatch_art: dict[tuple[str, str], pygame.Surface] = {}
        self.messages: list[tuple[str, tuple[int, int, int]]] = []
        self.problems: list[str] = []
        self._validated_at = -1.0
        self.stroke: str | None = None          # what a drag paints ("." when erasing)
        self.last_cell: tuple[int, int] | None = None
        self.rect_from: tuple[int, int] | None = None
        self.prompt: tuple[str, str, str] | None = None   # (what, label, text being typed)
        self.leaving = False
        self.running = True
        self.time = 0.0
        self.revalidate()
        self.say(f"EDITING {len(self.drafts)} ROOMS - F1 FOR HELP", DIM)

    # ------------------------------------------------------------- model
    @property
    def draft(self) -> Draft:
        return self.drafts[self.key]

    def rooms(self) -> dict[str, Room]:
        return {k: d.room() for k, d in self.drafts.items()}

    def say(self, text: str, colour: tuple[int, int, int] = TEXT) -> None:
        self.messages = (self.messages + [(text.upper(), colour)])[-3:]

    def remember(self) -> None:
        """Keep the world as it is now, for undo."""
        self.undo_stack.append((copy.deepcopy(self.drafts), self.key))
        del self.undo_stack[:-HISTORY]
        self.redo_stack.clear()

    def changed(self, key: str) -> None:
        self.versions[key] = self.versions.get(key, 0) + 1
        self.dirty = True
        self._validated_at = -1.0

    def undo(self) -> None:
        if not self.undo_stack:
            self.say("NOTHING TO UNDO", DIM)
            return
        self.redo_stack.append((copy.deepcopy(self.drafts), self.key))
        self.drafts, self.key = self.undo_stack.pop()
        self._all_changed()

    def redo(self) -> None:
        if not self.redo_stack:
            self.say("NOTHING TO REDO", DIM)
            return
        self.undo_stack.append((copy.deepcopy(self.drafts), self.key))
        self.drafts, self.key = self.redo_stack.pop()
        self._all_changed()

    def _all_changed(self) -> None:
        for key in self.drafts:
            self.changed(key)

    def paint(self, col: int, row: int, char: str) -> None:
        """Set one cell (call :meth:`remember` once per stroke before)."""
        draft = self.draft
        if not (0 <= col < COLUMNS and 0 <= row < ROWS) or draft.rows[row][col] == char:
            return
        if char in ONLY_ONE:
            for other in self.drafts.values():
                for r, line in enumerate(other.rows):
                    for c, ch in enumerate(line):
                        if ch == char and (other.key, c, r) != (draft.key, col, row):
                            line[c] = "."
                            self.changed(other.key)
        draft.rows[row][col] = char
        self.changed(draft.key)
        self._mirror(draft, col, row)

    def fill(self, a: tuple[int, int], b: tuple[int, int], char: str) -> None:
        for row in range(min(a[1], b[1]), max(a[1], b[1]) + 1):
            for col in range(min(a[0], b[0]), max(a[0], b[0]) + 1):
                self.paint(col, row, char)

    def _mirror(self, draft: Draft, col: int, row: int) -> None:
        """Keep the matching edge of a linked room in step with this one."""
        char = draft.rows[row][col]
        if col in (0, COLUMNS - 1):
            other = self.drafts.get(draft.exits.get("left" if col == 0 else "right", ""))
            if other is not None:
                cell = other.rows[row][COLUMNS - 1 - col]
                solid = tile_of(char) in FIXED
                if (tile_of(cell) in FIXED) != solid:
                    other.rows[row][COLUMNS - 1 - col] = "#" if solid else "."
                    self.changed(other.key)
                    self.say(f"MATCHED THE EDGE OF {other.name}", DIM)
        if row in (0, ROWS - 1):
            other = self.drafts.get(draft.exits.get("up" if row == 0 else "down", ""))
            if other is not None:
                orow = ROWS - 1 - row
                cell = other.rows[orow][col]
                if (char == "H") != (cell == "H"):
                    beside = [other.rows[orow][c] for c in (col - 1, col + 1) if 0 <= c < COLUMNS]
                    other.rows[orow][col] = "H" if char == "H" else (
                        "#" if any(tile_of(b) in FIXED for b in beside) else ".")
                    self.changed(other.key)
                    self.say(f"MATCHED THE LADDER IN {other.name}", DIM)

    def pick(self, col: int, row: int) -> None:
        self.selected = self.draft.rows[row][col]
        self.say(f"PICKED {dict(PALETTE).get(self.selected, self.selected)}", DIM)

    def goto(self, key: str) -> None:
        if key in self.drafts:
            self.key = key
            self.say(f"NOW EDITING {self.draft.name}", DIM)

    def step(self, side: str) -> None:
        target = self.draft.exits.get(side)
        if target:
            self.goto(target)
        else:
            self.say(f"NO ROOM {side.upper()} - CTRL+SHIFT+ARROW MAKES ONE", DIM)

    def extend(self, side: str) -> None:
        """Make a new room on ``side`` of this one, or link the room already there."""
        draft = self.draft
        if side in draft.exits:
            self.say(f"THERE IS ALREADY A ROOM {side.upper()}", DIM)
            return
        if side in ("up", "down"):
            edge = draft.rows[0 if side == "up" else ROWS - 1]
            ladders = [c for c, ch in enumerate(edge) if ch == "H"]
            if not ladders:
                self.say(f"FIRST PUT A LADDER IN THE {'TOP' if side == 'up' else 'BOTTOM'} ROW", RED)
                return
        places = layout(self.rooms())
        x, y = places.get(draft.key, (0, 0))
        spot = (x + STEP[side][0], y + STEP[side][1])
        neighbour = next((k for k, p in places.items() if p == spot), None)
        self.remember()
        if neighbour is not None:
            other = self.drafts[neighbour]
            if OPPOSITE[side] in other.exits:
                self.undo_stack.pop()
                self.say(f"{other.name} IS ALREADY LINKED THAT WAY", RED)
                return
            draft.exits[side], other.exits[OPPOSITE[side]] = other.key, draft.key
            self._match_edges(draft, side)
            self.changed(draft.key)
            self.changed(other.key)
            self.say(f"LINKED TO {other.name}", JADE)
            return
        number = len(self.drafts) + 1
        while f"room{number}" in self.drafts:
            number += 1
        new = Draft(f"room{number}", "New Room", draft.theme, self._blank(draft.theme),
                    {OPPOSITE[side]: draft.key}, set())
        draft.exits[side] = new.key
        self.drafts[new.key] = new
        self._match_edges(draft, side)
        self.changed(draft.key)
        self.changed(new.key)
        self.key = new.key
        self.say(f"MADE {new.key.upper()} - F2 TO NAME IT", JADE)

    @staticmethod
    def _blank(theme: str) -> list[list[str]]:
        rows = [["."] * COLUMNS for _ in range(ROWS)]
        if PALETTES[theme].kind == "sky":
            rows[-1] = ["#"] * COLUMNS
        else:
            for r in range(ROWS):
                rows[r][0] = rows[r][-1] = "#"
            rows[0] = ["#"] * COLUMNS
            for r in range(16, ROWS):
                rows[r] = ["#"] * COLUMNS
        return rows

    def _match_edges(self, draft: Draft, side: str) -> None:
        """Make the other room's edge fit this room's: open where this is open, ladders through floors."""
        other = self.drafts[draft.exits[side]]
        if side in ("left", "right"):
            col, ocol = (0, COLUMNS - 1) if side == "left" else (COLUMNS - 1, 0)
            for r in range(ROWS):
                other.rows[r][ocol] = "#" if tile_of(draft.rows[r][col]) in FIXED else "."
            return
        row, orow = (0, ROWS - 1) if side == "up" else (ROWS - 1, 0)
        for c, ch in enumerate(draft.rows[row]):
            if ch == "H":
                other.rows[orow][c] = "H"
                step = -1 if side == "up" else 1                    # carry the ladder to a floor
                r = orow + step
                while 0 <= r < ROWS and other.rows[r][c] in "#.":
                    if other.rows[r][c] == "." and side == "up":
                        break
                    other.rows[r][c] = "H"
                    if side == "down" and r + 1 < ROWS and tile_of(other.rows[r + 1][c]) in SOLID:
                        break
                    r += step

    def rename(self, name: str) -> None:
        if name.strip():
            self.remember()
            self.draft.name = name.strip()
            self.changed(self.key)

    def set_unlocks(self, letters: str) -> None:
        groups = {ch for ch in letters.upper() if ch in GATE_GROUPS}
        self.remember()
        self.draft.unlocks = groups
        self.changed(self.key)
        self.say(f"UNLOCKS {' '.join(sorted(groups)) or 'NOTHING'}", DIM)

    def next_theme(self) -> None:
        self.remember()
        self.draft.theme = THEMES[(THEMES.index(self.draft.theme) + 1) % len(THEMES)]
        self.changed(self.key)
        self.say(f"THEME {self.draft.theme}", DIM)

    def next_look(self, key: str) -> None:
        """Cycle a room's look (bricks, grass or backdrop); the first choice is the default and is not stored."""
        self.remember()
        choices = backdrops_for(self.draft.theme) if key == "backdrop" else STYLE_KEYS[key]
        current = self.draft.style.get(key, choices[0])
        chosen = choices[(choices.index(current) + 1) % len(choices)] if current in choices else choices[0]
        if chosen == choices[0]:
            self.draft.style.pop(key, None)
        else:
            self.draft.style[key] = chosen
        self.changed(self.key)
        self.say(f"{key.upper()} {chosen.upper()}", DIM)

    def revalidate(self) -> None:
        self.problems = validate(self.rooms())
        self._validated_at = self.time

    def full_check(self) -> None:
        rooms = self.rooms()
        self.problems = validate(rooms)
        if self.problems:
            self.say(f"{len(self.problems)} PROBLEMS - FIX THEM FIRST", RED)
            return
        report = check(rooms)
        hazards = unjumpable(rooms) + cramped(rooms)
        if report.finishable and hazards:
            self.problems = hazards
            self.say(f"FINISHABLE, BUT {len(hazards)} HAZARDS CANNOT BE JUMPED", RED)
        elif report.finishable:
            self.say(f"FINISHABLE: GATES OPEN {' '.join(report.opened)}", JADE)
        else:
            missed = {k: v for k, v in report.seals_missed.items() if v}
            where = ", ".join(self.drafts[k].name for k in list(missed)[:3])
            reason = f"SEALS OUT OF REACH IN {where}" if missed else "THE WARDEN CANNOT BE REACHED"
            self.say(f"NOT FINISHABLE: {reason}", RED)

    def save(self) -> None:
        rooms = self.rooms()
        self.path.write_text(format_rooms(rooms, self.header), encoding="utf-8")
        self.dirty = False
        self.revalidate()
        note = "" if not self.problems else f" ({len(self.problems)} PROBLEMS)"
        self.say(f"SAVED {len(rooms)} ROOMS{note}", JADE if not self.problems else RED)

    # -------------------------------------------------------------- input
    def cell_at(self, pos: tuple[int, int]) -> tuple[int, int] | None:
        x, y = pos[0], pos[1] - TOP_BAR
        if 0 <= x < self.room_size[0] and 0 <= y < self.room_size[1]:
            return x // self.tile, y // self.tile
        return None

    def handle(self, event: pygame.event.Event) -> None:
        if event.type == pygame.QUIT:
            if self.dirty:
                self.leaving = True               # ask whether to save first
            else:
                self.running = False
        elif event.type == pygame.KEYDOWN:
            self._key(event)
        elif event.type == pygame.MOUSEBUTTONDOWN:
            self._press(event)
        elif event.type == pygame.MOUSEMOTION:
            self._drag(event.pos)
        elif event.type == pygame.MOUSEBUTTONUP:
            self._release(event)

    def _key(self, event: pygame.event.Event) -> None:
        mods = pygame.key.get_mods()
        ctrl, shift = mods & pygame.KMOD_CTRL, mods & pygame.KMOD_SHIFT
        if self.leaving:
            if event.key == pygame.K_y:
                self.save()
                self.running = False
            elif event.key == pygame.K_n:
                self.running = False
            elif event.key == pygame.K_ESCAPE:
                self.leaving = False
            return
        if self.prompt is not None:
            what, label, typed = self.prompt
            if event.key == pygame.K_RETURN:
                self.prompt = None
                (self.rename if what == "name" else self.set_unlocks)(typed)
            elif event.key == pygame.K_ESCAPE:
                self.prompt = None
            elif event.key == pygame.K_BACKSPACE:
                self.prompt = (what, label, typed[:-1])
            elif event.unicode and event.unicode.isprintable() and len(typed) < 28:
                self.prompt = (what, label, typed + event.unicode)
            return
        if ctrl and event.key in ARROWS:
            (self.extend if shift else self.step)(ARROWS[event.key])
        elif ctrl and event.key == pygame.K_s:
            self.save()
        elif ctrl and (event.key == pygame.K_y or (event.key == pygame.K_z and shift)):
            self.redo()
        elif ctrl and event.key == pygame.K_z:
            self.undo()
        elif event.key == pygame.K_ESCAPE:
            if self.help:
                self.help = False
            elif self.dirty:
                self.leaving = True
            else:
                self.running = False
        elif event.key == pygame.K_F1:
            self.help = not self.help
        elif event.key == pygame.K_F2:
            self.prompt = ("name", "ROOM NAME", self.draft.name)
        elif event.key == pygame.K_F4:
            self.grid = not self.grid
        elif event.key in LOOK_KEYS:
            self.next_look(LOOK_KEYS[event.key])
        elif event.key == pygame.K_F5:
            self.full_check()
        elif event.key == pygame.K_F9:
            self.play()
        elif event.unicode in ("t", "T"):
            self.next_theme()
        elif event.unicode in ("u", "U"):
            self.prompt = ("unlocks", "UNLOCKS (GATE LETTERS)", "".join(sorted(self.draft.unlocks)))
        elif event.unicode and event.unicode in dict(PALETTE):
            self.selected = event.unicode
        elif event.unicode and event.unicode.isdigit():
            self.selected = NUMBER_KEYS[(int(event.unicode) - 1) % 10]

    def _press(self, event: pygame.event.Event) -> None:
        if self.prompt or self.leaving:
            return
        cell = self.cell_at(event.pos)
        if cell is None:
            self._click_panel(event.pos)
            return
        alt = pygame.key.get_mods() & pygame.KMOD_ALT
        if event.button == 2 or (event.button == 1 and alt):
            self.pick(*cell)
        elif event.button == 1 and pygame.key.get_mods() & pygame.KMOD_SHIFT:
            self.rect_from = cell
        elif event.button in (1, 3):
            self.remember()
            self.stroke = self.selected if event.button == 1 else "."
            self.last_cell = cell
            self.paint(*cell, self.stroke)

    def _drag(self, pos: tuple[int, int]) -> None:
        cell = self.cell_at(pos)
        if self.stroke is None or cell is None or self.last_cell is None:
            return
        (x0, y0), (x1, y1) = self.last_cell, cell
        steps = max(abs(x1 - x0), abs(y1 - y0), 1)
        for k in range(1, steps + 1):
            self.paint(round(x0 + (x1 - x0) * k / steps), round(y0 + (y1 - y0) * k / steps), self.stroke)
        self.last_cell = cell

    def _release(self, event: pygame.event.Event) -> None:
        if self.rect_from is not None and event.button == 1:
            cell = self.cell_at(event.pos)
            if cell is not None:
                self.remember()
                self.fill(self.rect_from, cell, self.selected)
            self.rect_from = None
        self.stroke = None
        self.last_cell = None

    def _click_panel(self, pos: tuple[int, int]) -> None:
        for char, rect in self._swatch_rects():
            if rect.collidepoint(pos):
                self.selected = char
                return
        for key, rect in self._map_rects().items():
            if rect.collidepoint(pos):
                self.goto(key)
                return

    # --------------------------------------------------------------- play
    def play(self) -> None:
        """Play the rooms as they stand (unsaved changes included) from the mouse position."""
        rooms = self.rooms()
        cell = self.cell_at(pygame.mouse.get_pos())
        if cell is None or tile_of(self.draft.rows[cell[1]][cell[0]]) in SOLID:
            cell = Game._entry_point(rooms[self.key])
        game = Game(self.cfg, rooms, start=(self.key, cell[0], cell[1]))
        game.state.player.fire_held = True
        keys = KeyMap.from_config(self.cfg)
        self.renderer.forget_rooms()
        frame = pygame.Surface(self.renderer.size)
        clock = pygame.time.Clock()
        step = 1 / self.cfg.timing.logic_hz
        backlog = 0.0
        while True:
            for event in pygame.event.get():
                if event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE):
                    self.renderer.forget_rooms()
                    self.say("BACK FROM THE PLAY-TEST", DIM)
                    return
            backlog += min(clock.tick(self.cfg.timing.logic_hz) / 1000, 0.25)
            while backlog >= step:
                backlog -= step
                if game.state.phase is Phase.PLAYING:
                    game.update(keys.controls(pygame.key.get_pressed()), step)
            show_map = any(pygame.key.get_pressed()[k] for k in keys.map)
            self.renderer.draw_game(frame, game, show_map=show_map)
            self.screen.fill(HUD_BG)
            self.screen.blit(frame, (0, TOP_BAR))
            self.text.draw(self.screen, "PLAY-TEST  -  ESC: BACK TO THE EDITOR", 12, 12, HUD_LINE, 2)
            pygame.display.flip()

    # --------------------------------------------------------------- draw
    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                self.handle(event)
            if self._validated_at < 0 and self.stroke is None:
                self.revalidate()
            self.draw()
            pygame.display.flip()
            self.time += clock.tick(60) / 1000
        pygame.quit()

    def static(self, draft: Draft) -> pygame.Surface:
        version = self.versions.get(draft.key, 0)
        kept = self._statics.get(draft.key)
        if kept is None or kept[0] != version:
            kept = (version, render_static(draft.room(), self.d, self.cfg.backdrop.volcano_chance))
            self._statics[draft.key] = kept
        return kept[1]

    def draw(self) -> None:
        screen, t = self.screen, self.time
        screen.fill(HUD_BG)
        draft = self.draft
        canvas = screen.subsurface((0, TOP_BAR, *self.room_size))
        canvas.blit(self.static(draft), (0, 0))
        art = self.renderer.tiles(draft.theme)
        for r, line in enumerate(draft.rows):
            for c, ch in enumerate(line):
                self._draw_thing(canvas, art, ch, c, r, t)
        self._draw_exits(canvas, draft)
        if self.grid:
            self._draw_grid(canvas)
        self._draw_cursor(canvas, art, t)
        self._draw_top_bar(screen, draft)
        self._draw_panel(screen)
        self._draw_bottom_bar(screen)
        if self.help:
            self._draw_help(screen)
        if self.prompt is not None:
            self._draw_prompt(screen)
        if self.leaving:
            self._draw_box(screen, ["SAVE YOUR CHANGES?", "Y: SAVE AND LEAVE   N: LEAVE   ESC: STAY"])

    def _draw_thing(self, canvas: pygame.Surface, art: TileArt, ch: str, c: int, r: int, t: float,
                    ghost: bool = False) -> None:
        """Seals, gates, blades and figures, which the static picture leaves out."""
        x, y, tile = c * self.tile, r * self.tile, self.tile
        if ch == "o":
            draw_seal(canvas, x + tile / 2, y + tile / 2, t, self.d)
        elif ch in GATE_GROUPS:
            canvas.blit(art.gate(), (x, y))
            self.text.draw(canvas, ch, x + tile // 2 - 5, y + tile // 2 - 7, (255, 240, 200), 2, shadow=True)
        elif ch == "b":
            self.blade.blit(canvas, x + tile / 2, y + tile / 2, t)
        elif ch in FIGURES:
            facing = 1 if c < COLUMNS // 2 else -1
            self.renderer.figures.blit(canvas, FIGURES[ch], Pose("stand", 0, facing), x + tile / 2, y + tile)
        elif ch in ("x", "k"):
            props = self.renderer.props
            canvas.blit(props.crate(self.draft.theme, c + r) if ch == "x" else props.barrel(self.draft.theme), (x, y))
        elif ch == "s":
            lectern = self.renderer.props.lectern(False)
            canvas.blit(lectern, (x + tile // 2 - lectern.get_width() // 2, y + tile - lectern.get_height()))
        elif ch in TREASURES:
            art = self.renderer.props.treasure(TREASURES[ch])
            canvas.blit(art, (x + tile // 2 - art.get_width() // 2, y + tile - 1 - art.get_height()))
        elif ghost:
            tile_art = {"#": art.stone(0), "=": art.platform(), "H": art.ladder(), "^": art.spikes(),
                        "v": art.vent()}.get(ch)
            if tile_art is not None:
                canvas.blit(tile_art, (x, y))
            else:
                pygame.draw.line(canvas, RED, (x + 4, y + 4), (x + tile - 4, y + tile - 4), 2)
                pygame.draw.line(canvas, RED, (x + tile - 4, y + 4), (x + 4, y + tile - 4), 2)

    def _draw_exits(self, canvas: pygame.Surface, draft: Draft) -> None:
        w, h = canvas.get_size()
        for side, target in draft.exits.items():
            name = self.drafts[target].name.upper() if target in self.drafts else f"{target.upper()}?"
            label = {"left": f"< {name}", "right": f"{name} >", "up": f"^ {name}", "down": f"v {name}"}[side]
            tw = self.text.width(label, 2)
            x = {"left": 8, "right": w - tw - 8}.get(side, (w - tw) // 2)
            y = {"up": 6, "down": h - 22}.get(side, h // 2 - 40)
            box = pygame.Surface((tw + 12, 22), pygame.SRCALPHA)
            box.fill((0, 0, 0, 150))
            canvas.blit(box, (x - 6, y - 4))
            self.text.draw(canvas, label, x, y, HUD_LINE, 2)

    def _draw_grid(self, canvas: pygame.Surface) -> None:
        w, h = canvas.get_size()
        lines = pygame.Surface((w, h), pygame.SRCALPHA)
        for c in range(COLUMNS + 1):
            lines.fill((255, 255, 255, 60 if c % 5 == 0 else 26), (c * self.tile, 0, 1, h))
        for r in range(ROWS + 1):
            lines.fill((255, 255, 255, 60 if r % 5 == 0 else 26), (0, r * self.tile, w, 1))
        canvas.blit(lines, (0, 0))

    def _draw_cursor(self, canvas: pygame.Surface, art: TileArt, t: float) -> None:
        cell = self.cell_at(pygame.mouse.get_pos())
        if cell is None:
            return
        tile = self.tile
        if self.rect_from is not None:
            (x0, y0), (x1, y1) = self.rect_from, cell
            rect = pygame.Rect(min(x0, x1) * tile, min(y0, y1) * tile, (abs(x1 - x0) + 1) * tile,
                               (abs(y1 - y0) + 1) * tile)
            pygame.draw.rect(canvas, HUD_LINE, rect, 2)
            return
        ghost = pygame.Surface((tile * 3, tile * 6), pygame.SRCALPHA)
        self._draw_thing(ghost, art, self.selected, 1, 4, t, ghost=True)
        ghost.set_alpha(150)
        canvas.blit(ghost, ((cell[0] - 1) * tile, (cell[1] - 4) * tile))
        pygame.draw.rect(canvas, (255, 255, 255), (cell[0] * tile, cell[1] * tile, tile, tile), 2)
        self.text.draw(canvas, f"{cell[0]},{cell[1]}", cell[0] * tile, cell[1] * tile + tile + 2, TEXT, 1, True)

    def _draw_top_bar(self, screen: pygame.Surface, draft: Draft) -> None:
        mark = " *" if self.dirty else ""
        self.text.draw(screen, f"{draft.name.upper()}{mark}", 12, 6, HUD_LINE, 3)
        looks = "  ".join(f"{k.upper()} {draft.style.get(k, v[0]).upper()}" for k, v in STYLE_KEYS.items())
        info = f"[{draft.key}]  THEME {draft.theme.upper()}  {looks}  UNLOCKS {' '.join(sorted(draft.unlocks)) or '-'}"
        self.text.draw(screen, info, 12 + self.text.width(draft.name + mark, 3) + 24, 13, DIM, 2)

    def _swatch_rects(self) -> list[tuple[str, pygame.Rect]]:
        x0, y0 = self.room_size[0] + 12, TOP_BAR + 8
        per_row = (PANEL_W - 24) // SWATCH
        return [(char, pygame.Rect(x0 + (i % per_row) * SWATCH, y0 + (i // per_row) * SWATCH, SWATCH - 4,
                                   SWATCH - 4)) for i, (char, _label) in enumerate(PALETTE)]

    def _swatch(self, char: str) -> pygame.Surface:
        theme = self.draft.theme
        key = (char, theme)
        if key not in self._swatch_art:
            size = SWATCH - 4
            s = pygame.Surface((size, size), pygame.SRCALPHA)
            art = TileArt(theme, 5)
            p = PALETTES[theme]
            s.fill(mix(p.top, p.bottom, 0.5))
            tiles = {"#": art.stone(0), "=": art.platform(), "H": art.ladder(), "^": art.spikes(), "v": art.vent()}
            if char in tiles:
                s.blit(tiles[char], (1, 1))
            elif char in GATE_GROUPS:
                s.blit(art.gate(), (1, 1))
                self.text.draw(s, char, size // 2 - 5, size // 2 - 7, (255, 240, 200), 2, shadow=True)
            elif char == "o":
                draw_seal(s, size / 2, size / 2, 0.3, 4)
            elif char == "b":
                BladeArt(4).blit(s, size / 2, size / 2, 0.0)
            elif char in FIGURES:
                self.icons.blit(s, FIGURES[char], Pose("stand"), size / 2, size - 3)
            elif char in ("x", "k"):
                props = PropArt(5)
                s.blit(props.crate(theme) if char == "x" else props.barrel(theme), (1, 1))
            elif char in ("s", *TREASURES):
                props = PropArt(3) if char == "s" else PropArt(4)
                art = props.lectern(False) if char == "s" else props.treasure(TREASURES[char])
                s.blit(art, ((size - art.get_width()) // 2, size - 2 - art.get_height()))
            self._swatch_art[key] = s
        return self._swatch_art[key]

    def _map_rects(self) -> dict[str, pygame.Rect]:
        places = layout(self.rooms())
        if not places:
            return {}
        cols = max(x for x, _ in places.values()) + 1
        cw = min(34, (PANEL_W - 24) // cols)
        ch = cw * 2 // 3
        x0, y0 = self.room_size[0] + 12, TOP_BAR + 380
        return {k: pygame.Rect(x0 + x * cw, y0 + y * ch, cw - 3, ch - 3) for k, (x, y) in places.items()}

    def _draw_panel(self, screen: pygame.Surface) -> None:
        x0 = self.room_size[0]
        screen.fill(shade(HUD_BG, 1.4), (x0, TOP_BAR, PANEL_W, screen.get_height() - TOP_BAR))
        for char, rect in self._swatch_rects():
            screen.blit(self._swatch(char), rect)
            if char == ".":
                pygame.draw.line(screen, DIM, rect.topleft, rect.bottomright, 1)
            pygame.draw.rect(screen, HUD_LINE if char == self.selected else (60, 60, 80), rect.inflate(2, 2),
                             3 if char == self.selected else 1)
        label = dict(PALETTE).get(self.selected, self.selected)
        y = TOP_BAR + 8 + SWATCH * math.ceil(len(PALETTE) / ((PANEL_W - 24) // SWATCH)) + 6
        self.text.draw(screen, f"PAINT: {label} ({self.selected})", x0 + 12, y, TEXT, 2)
        draft = self.draft
        lines = [f"{side.upper():6s} {self.drafts[t].name.upper() if t in self.drafts else t}"
                 for side in SIDES if (t := draft.exits.get(side))]
        y += 28
        self.text.draw(screen, "EXITS", x0 + 12, y, DIM, 2)
        for i, line in enumerate(lines or ["NONE"]):
            self.text.draw(screen, line[:23], x0 + 12, y + 18 + i * 16, TEXT, 2)
        rects = self._map_rects()
        top = min(r.top for r in rects.values()) if rects else y
        self.text.draw(screen, "WORLD (CLICK TO GO)", x0 + 12, top - 18, DIM, 2)
        bad = {p.split(":")[0] for p in self.problems}
        for key, rect in rects.items():
            p = PALETTES[self.drafts[key].theme]
            pygame.draw.rect(screen, shade(mix(p.top, p.bottom, 0.45), 0.85), rect)
            if key in bad:
                pygame.draw.rect(screen, RED, rect, 2)
            if key == self.key:
                pygame.draw.rect(screen, HUD_LINE, rect.inflate(4, 4), 2)
        status_y = (max(r.bottom for r in rects.values()) if rects else top) + 12
        if self.problems:
            self.text.draw(screen, f"{len(self.problems)} PROBLEMS", x0 + 12, status_y, RED, 2)
        else:
            self.text.draw(screen, "NO PROBLEMS", x0 + 12, status_y, JADE, 2)
        self.text.draw(screen, "F1 HELP   F5 CHECK", x0 + 12, status_y + 20, DIM, 2)
        self.text.draw(screen, "F9 PLAY   CTRL+S SAVE", x0 + 12, status_y + 38, DIM, 2)

    def _draw_bottom_bar(self, screen: pygame.Surface) -> None:
        y = TOP_BAR + self.room_size[1] + 8
        here = [p for p in self.problems if p.startswith(self.key + ":") or f" {self.key}" in p]
        for i, problem in enumerate(here[:2]):
            self.text.draw(screen, problem.upper()[:150], 12, y + i * 18, RED, 2)
        for i, (text, colour) in enumerate(reversed(self.messages)):
            self.text.draw(screen, text[:150], 12, y + 40 + i * 18, colour, 2)

    def _draw_box(self, screen: pygame.Surface, lines: list[str]) -> None:
        width = max(self.text.width(line, 2) for line in lines) + 40
        box = pygame.Rect(0, 0, width, 30 + 22 * len(lines))
        box.center = (self.room_size[0] // 2, TOP_BAR + self.room_size[1] // 2)
        pygame.draw.rect(screen, HUD_BG, box)
        pygame.draw.rect(screen, HUD_LINE, box, 2)
        for i, line in enumerate(lines):
            self.text.draw(screen, line, box.x + 20, box.y + 16 + i * 22, HUD_LINE if i == 0 else TEXT, 2)

    def _draw_prompt(self, screen: pygame.Surface) -> None:
        _, label, typed = self.prompt  # type: ignore[misc]
        cursor = "_" if int(self.time * 2) % 2 == 0 else " "
        self._draw_box(screen, [label, typed.upper() + cursor, "ENTER: OK   ESC: CANCEL"])

    def _draw_help(self, screen: pygame.Surface) -> None:
        lines = ["LEVEL EDITOR", "",
                 "LEFT DRAG: PAINT    RIGHT DRAG: ERASE",
                 "MIDDLE CLICK OR ALT+CLICK: PICK THE TILE UNDER THE MOUSE",
                 "SHIFT + DRAG: FILL A RECTANGLE",
                 "TYPE A MAP CHARACTER (# = H ^ O V B C G W P X K S F A, GATES SHIFT+A-N) OR 1-0",
                 "CTRL + ARROW: GO TO THE NEXT ROOM THAT WAY",
                 "CTRL + SHIFT + ARROW: MAKE OR LINK A ROOM THAT WAY",
                 "F2: NAME   T: THEME   U: UNLOCKS   F4: GRID",
                 "F6: BRICKS   F7: GRASS   F8: BACKDROP",
                 "F5: CAN THE GAME BE FINISHED?   F9: PLAY FROM THE MOUSE",
                 "CTRL+Z / CTRL+Y: UNDO / REDO   CTRL+S: SAVE   ESC: LEAVE",
                 "", "EDGES TO LINKED ROOMS ARE KEPT IN STEP AUTOMATICALLY"]
        self._draw_box(screen, lines)


def run_editor(cfg: Config, path: Path | None = None, start: str | None = None) -> None:
    Editor(cfg, path, start).run()
