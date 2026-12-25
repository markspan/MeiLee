"""The editor's window.

The room is shown as it looks in the game. Choose a block on the right and
paint with the mouse. Three tabs on the right: Blocks, Room (name, look,
gates, exits) and World (the map and what is wrong with it).

Mouse
    left drag          paint; figures and other things are put down where they fit, and follow the mouse
    right drag         erase
    middle click       pick the block under the mouse (or Alt + left)
    Shift + left drag  fill a rectangle
    Ctrl + left        fill a whole area
    left on a thing    with the hand: move it

Keys
    a map character    choose that block (the palette shows them)
    Tab                the hand, to move things; again for the block before
    Ctrl + arrow       go to the room that way; with Shift: make or link one
    F2 name, F4 grid, F5 full check, F8 the look of the room, F9 play from the mouse, F1 help
    F6 / F7            the next bricks / grass
    Ctrl+Z / Ctrl+Y    undo / redo, Ctrl+S save, Esc leave
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pygame

from ..app import KeyMap
from ..config import Config
from ..icon import dress_window
from ..level import COLUMNS, GATE_GROUPS, ROWS, TILE, rooms_file
from ..palette import HUD_BG, HUD_LINE
from ..raster import opaque
from ..render import Renderer
from ..world import Game, Phase
from .bars import Bars
from .canvas import Canvas
from .catalogue import BY_CHAR, Block
from .document import Cell, Document, Tone
from .overlays import Overlays
from .panel import SWATCH, Panel
from .pictures import IN_THE_STILL, Pictures, Stills, Swatches
from .view import BOTTOM_BAR, HAND, PANEL_H, PANEL_W, TOP_BAR, Tab
from .widgets import Widgets

ARROWS = {pygame.K_LEFT: "left", pygame.K_RIGHT: "right", pygame.K_UP: "up", pygame.K_DOWN: "down"}
LOOK_KEYS = {pygame.K_F6: "bricks", pygame.K_F7: "grass"}


@dataclass(slots=True)
class Stroke:
    """What a pressed mouse button is doing."""

    block: Block                            # what it paints
    last: Cell                              # the cell the mouse was at
    placed: Cell | None = None              # for a thing: where it stands now ...
    covers: str = "."                       # ... and what was there before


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
    """The window on a :class:`Document`; :meth:`run` until the user leaves."""

    def __init__(self, cfg: Config, path: Path | None = None, start: str | None = None,
                 detail: int | None = None) -> None:
        pygame.init()
        self.cfg = cfg
        self.doc = Document(path or rooms_file(), start)
        self.d = detail or editor_detail()
        self.tile = TILE * self.d
        self.room_size = (COLUMNS * self.tile, ROWS * self.tile)
        dress_window()
        self.window = pygame.display.set_mode((self.room_size[0] + PANEL_W,
                                               max(PANEL_H, TOP_BAR + self.room_size[1] + BOTTOM_BAR)))
        self.screen = opaque(self.window.get_size())         # drawn on, then shown in the window whole
        pygame.display.set_caption("The Adventures of Mei Lee: level editor")
        self.renderer = Renderer(self.d)
        self.ui = Widgets(self.screen, self.renderer.text)
        self.pictures = Pictures(self.d)
        self.stills = Stills(self.d, cfg.backdrop.volcano_chance)
        self.swatches = Swatches(SWATCH)
        self.selected, self._before_hand = "#", "#"
        self.tab = Tab.BLOCKS
        self.choosing_look = self.help = self.leaving = False
        self.grid = True
        self.typing: str | None = None                       # the room's new name while it is being typed
        self.stroke: Stroke | None = None
        self.corner: Cell | None = None                      # where a rectangle was begun
        self.running, self.time = True, 0.0
        self.canvas, self.panel, self.bars, self.overlays = Canvas(self), Panel(self), Bars(self), Overlays(self)
        self.doc.say(f"Editing {len(self.doc.drafts)} rooms. F1 for help", Tone.QUIET)

    # ------------------------------------------------------------------ places
    def cell_at(self, pos: tuple[int, int]) -> Cell | None:
        x, y = pos[0], pos[1] - TOP_BAR
        if 0 <= x < self.room_size[0] and 0 <= y < self.room_size[1]:
            return x // self.tile, y // self.tile
        return None

    @property
    def canvas_rect(self) -> pygame.Rect:
        return pygame.Rect(0, TOP_BAR, *self.room_size)

    # ------------------------------------------------------------------- input
    def handle(self, event: pygame.event.Event) -> None:
        match event.type:
            case pygame.QUIT:
                self.leave()
            case pygame.KEYDOWN:
                self._key(event)
            case pygame.MOUSEBUTTONDOWN:
                self.ui.mouse = event.pos
                self._press(event)
            case pygame.MOUSEMOTION:
                self.ui.mouse = event.pos
                self._drag(event.pos)
            case pygame.MOUSEBUTTONUP:
                self._release(event)

    def leave(self) -> None:
        """Leave at once, or ask first whether to save."""
        if self.doc.dirty:
            self.leaving = True
        else:
            self.running = False

    def _key(self, event: pygame.event.Event) -> None:
        if self.leaving:
            self._answer_leaving(event.key)
        elif self.typing is not None:
            self._type(event)
        elif event.key == pygame.K_ESCAPE:
            if self.help or self.choosing_look:
                self.help = self.choosing_look = False
            else:
                self.leave()
        elif pygame.key.get_mods() & pygame.KMOD_CTRL:
            self._command(event.key, bool(pygame.key.get_mods() & pygame.KMOD_SHIFT))
        elif event.key in LOOK_KEYS:
            self.doc.next_look(LOOK_KEYS[event.key])
        elif event.key == pygame.K_TAB:
            self.toggle_hand()
        elif event.key in (keys := self._function_keys()):
            keys[event.key]()
        elif event.unicode in BY_CHAR:
            self.choose(event.unicode)

    def _function_keys(self) -> dict[int, Callable[[], object]]:
        return {pygame.K_F1: self.toggle_help, pygame.K_F2: self.start_typing, pygame.K_F4: self.toggle_grid,
                pygame.K_F5: self.doc.full_check, pygame.K_F8: self.toggle_look, pygame.K_F9: self.play_from_mouse}

    def _command(self, key: int, shift: bool) -> None:
        """A key pressed with Ctrl."""
        if key in ARROWS:
            (self.doc.extend if shift else self.doc.step)(ARROWS[key])
        elif key == pygame.K_s:
            self.doc.save()
        elif key == pygame.K_y or (key == pygame.K_z and shift):
            self.doc.redo()
        elif key == pygame.K_z:
            self.doc.undo()

    def _answer_leaving(self, key: int) -> None:
        if key == pygame.K_y:
            self.save_and_leave()
        elif key == pygame.K_n:
            self.running = False
        elif key == pygame.K_ESCAPE:
            self.leaving = False

    def _type(self, event: pygame.event.Event) -> None:
        """A key pressed while the room's name is being typed."""
        assert self.typing is not None
        if event.key == pygame.K_RETURN:
            self.doc.rename(self.typing)
            self.typing = None
        elif event.key == pygame.K_ESCAPE:
            self.typing = None
        elif event.key == pygame.K_BACKSPACE:
            self.typing = self.typing[:-1]
        elif event.unicode and event.unicode.isprintable() and len(self.typing) < 24:
            self.typing += event.unicode

    # ------------------------------------------------------- what buttons and keys do
    def choose(self, char: str) -> None:
        self.selected = char

    def toggle_hand(self) -> None:
        if self.selected == HAND:
            self.selected = self._before_hand
        else:
            self._before_hand, self.selected = self.selected, HAND

    def show(self, tab: Tab) -> None:
        self.tab = tab

    def toggle_help(self) -> None:
        self.help = not self.help

    def toggle_grid(self) -> None:
        self.grid = not self.grid

    def toggle_look(self) -> None:
        self.choosing_look = not self.choosing_look
        if self.choosing_look:
            self.tab = Tab.ROOM

    def start_typing(self) -> None:
        self.typing = self.doc.draft.name

    def stay(self) -> None:
        self.leaving = False

    def save_and_leave(self) -> None:
        self.doc.save()
        self.running = False

    def leave_unsaved(self) -> None:
        self.running = False

    # -------------------------------------------------------------- the mouse
    def _press(self, event: pygame.event.Event) -> None:
        cell = self.cell_at(event.pos)
        on_canvas = cell is not None and not (self.help or self.choosing_look or self.leaving)
        if event.button == 1 and self.ui.click(event.pos):
            return
        if cell is None or not on_canvas or self.typing is not None:
            return
        mods = pygame.key.get_mods()
        if event.button == 2 or (event.button == 1 and mods & pygame.KMOD_ALT):
            self.pick(cell)
        elif event.button == 3:
            self._begin_erasing(cell)
        elif event.button == 1:
            if self.selected == HAND:
                self._grab(cell)
            elif mods & pygame.KMOD_SHIFT and not BY_CHAR[self.selected].is_thing:
                self.corner = cell
            elif mods & pygame.KMOD_CTRL and not BY_CHAR[self.selected].is_thing:
                self.doc.remember()
                self.doc.flood(*cell, self.selected)
            else:
                self._begin_painting(cell)

    def pick(self, cell: Cell) -> None:
        """Choose the block under the mouse."""
        col, row = self.doc.thing_at(*cell) or cell
        self.selected = self.doc.draft.rows[row][col]

    def _begin_painting(self, cell: Cell) -> None:
        block = BY_CHAR[self.selected]
        self.doc.remember()
        self.stroke = Stroke(block, cell)
        if block.is_thing:
            self._put(cell)
        else:
            self.doc.paint(*cell, block.char)

    def _begin_erasing(self, cell: Cell) -> None:
        self.doc.remember()
        self.stroke = Stroke(BY_CHAR["."], cell)
        self.doc.paint(*(self.doc.thing_at(*cell) or cell), ".")

    def _grab(self, cell: Cell) -> None:
        """Take hold of a thing to move it."""
        found = self.doc.thing_at(*cell)
        block = BY_CHAR[self.doc.draft.rows[found[1]][found[0]]] if found else None
        if found is None or block is None or block.char in IN_THE_STILL or block.char in GATE_GROUPS + "w":
            self.doc.say("There is nothing here to move", Tone.QUIET)
            return
        self.doc.remember()
        self.stroke = Stroke(block, cell, found)

    def _put(self, cell: Cell) -> None:
        """Let the thing in hand stand near this cell; where it does not fit it stays where it was."""
        stroke, doc = self.stroke, self.doc
        assert stroke is not None
        before = stroke.placed
        if before is not None:
            doc.paint(*before, stroke.covers)                       # out of its own way
        spot = doc.landing(stroke.block, *cell)
        if spot is None:
            if before is None:
                doc.say(doc.why_not(stroke.block), Tone.BAD)
                return
            spot = before
        stroke.covers = doc.draft.rows[spot[1]][spot[0]]
        doc.paint(*spot, stroke.block.char)
        stroke.placed = spot

    def _drag(self, pos: tuple[int, int]) -> None:
        cell, stroke = self.cell_at(pos), self.stroke
        if stroke is None or cell is None or cell == stroke.last:
            return
        if stroke.placed is not None or stroke.block.is_thing:
            self._put(cell)
        else:
            (x0, y0), (x1, y1) = stroke.last, cell
            steps = max(abs(x1 - x0), abs(y1 - y0))
            for k in range(1, steps + 1):
                self.doc.paint(round(x0 + (x1 - x0) * k / steps), round(y0 + (y1 - y0) * k / steps), stroke.block.char)
        stroke.last = cell

    def _release(self, event: pygame.event.Event) -> None:
        if self.corner is not None and event.button == 1:
            if (cell := self.cell_at(event.pos)) is not None:
                self.doc.remember()
                self.doc.fill(self.corner, cell, self.selected)
            self.corner = None
        if self.stroke is not None:
            self.doc.settle()
        self.stroke = None

    # -------------------------------------------------------------------- play
    def play_from_mouse(self) -> None:
        """Play the rooms as they stand, unsaved changes included, from where the mouse is."""
        cell = self.cell_at(self.ui.mouse)
        self.play(self.doc.landing(BY_CHAR["P"], *cell) if cell else None)

    def play(self, cell: Cell | None = None) -> None:
        rooms = self.doc.rooms()
        col, row = cell or Game.entry_point(rooms[self.doc.key])
        game = Game(self.cfg, rooms, start=(self.doc.key, col, row))
        game.state.player.fire_held = True
        keys = KeyMap.from_config(self.cfg)
        self.renderer.forget_rooms()
        frame = opaque(self.renderer.size)
        clock, step, backlog = pygame.time.Clock(), 1 / self.cfg.timing.logic_hz, 0.0
        while not any(event.type == pygame.QUIT or (event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE)
                      for event in pygame.event.get()):
            backlog += min(clock.tick(self.cfg.timing.logic_hz) / 1000, 0.25)
            pressed = pygame.key.get_pressed()
            while backlog >= step:
                backlog -= step
                if game.state.phase is Phase.PLAYING:
                    game.update(keys.controls(pressed), step)
            self.renderer.draw_game(frame, game, show_map=any(pressed[k] for k in keys.map))
            self.screen.fill(HUD_BG)
            self.screen.blit(frame, (0, TOP_BAR))
            self.ui.label("Playing this map  -  Esc: back to the editor", 12, 14, HUD_LINE)
            self._present()
        self.renderer.forget_rooms()
        self.doc.say("Back from playing", Tone.QUIET)

    def run(self) -> None:
        clock = pygame.time.Clock()
        while self.running:
            for event in pygame.event.get():
                self.handle(event)
            self.draw()
            self._present()
            self.stills.work()
            self.time += clock.tick(60) / 1000
        pygame.quit()

    # -------------------------------------------------------------------- draw
    def _present(self) -> None:
        self.window.blit(self.screen, (0, 0))
        pygame.display.flip()

    def draw(self) -> None:
        self.ui.begin()
        self.screen.fill(HUD_BG)
        if self.choosing_look:
            self.overlays.looks()
        else:
            self.canvas.draw()
        self.bars.top()
        self.panel.draw()
        self.bars.bottom()
        if self.help:
            self.overlays.help()
        if self.typing is not None:
            self.overlays.typing()
        if self.leaving:
            self.overlays.leaving()


def run_editor(cfg: Config, path: Path | None = None, start: str | None = None) -> None:
    Editor(cfg, path, start).run()


