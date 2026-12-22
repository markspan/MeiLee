"""The room in the editor's window."""

from __future__ import annotations

from functools import partial

import pygame

from ..level import COLUMNS, ROWS
from ..palette import HUD_LINE, RED, TEXT
from .catalogue import BY_CHAR
from .pictures import IN_THE_STILL
from .view import ARROW_SIGNS, HAND, TOP_BAR, View


class Canvas(View):
    """The room being edited, as it looks in the game, with what a click would do."""

    def draw(self) -> None:
        draft, t = self.doc.draft, self.editor.time
        canvas = self.screen.subsurface(self.editor.canvas_rect)
        room = draft.room()
        still, water = self.stills.room(room, self.doc.versions.get(draft.key, 0))
        canvas.blit(still, (0, 0))
        for r, line in enumerate(draft.rows):
            for c, char in enumerate(line):
                if char not in IN_THE_STILL and (char != "w" or water is None):
                    self.pictures.draw(canvas, char, (c, r), room, t)
        if water is not None:
            water.draw(canvas, t)
        if self.editor.grid:
            self._grid(canvas)
        if not (self.editor.help or self.editor.leaving or self.editor.typing is not None):
            self._ways_out()
            self._cursor(canvas)

    def _grid(self, canvas: pygame.Surface) -> None:
        w, h = canvas.get_size()
        lines = pygame.Surface((w, h), pygame.SRCALPHA)
        for c in range(COLUMNS + 1):
            lines.fill((255, 255, 255, 54 if c % 5 == 0 else 20), (c * self.tile, 0, 1, h))
        for r in range(ROWS + 1):
            lines.fill((255, 255, 255, 54 if r % 5 == 0 else 20), (0, r * self.tile, w, 1))
        canvas.blit(lines, (0, 0))

    def _ways_out(self) -> None:
        """Signs at the edges that lead to the next rooms."""
        area = self.editor.canvas_rect
        for side, target in self.doc.draft.exits.items():
            draft = self.doc.drafts.get(target)
            name = draft.name.upper() if draft else f"{target}?"
            words = f"{name} >" if side == "right" else f"{ARROW_SIGNS[side]} {name}"
            sign = pygame.Rect(0, 0, self.ui.text.width(words, 2) + 14, 24)
            high = area.y + area.h // 5                               # above the figures at the side doors
            sign.center = {"left": (area.left, high), "right": (area.right, high), "up": area.midtop,
                           "down": area.midbottom}[side]
            sign.clamp_ip(area.inflate(-8, -8))
            over = self.ui.zone(sign, partial(self.doc.goto, target), f"Go to {name}")
            plate = pygame.Surface(sign.size, pygame.SRCALPHA)
            plate.fill((0, 0, 0, 220 if over else 150))
            self.screen.blit(plate, sign)
            self.ui.label(words, sign.x + 7, sign.y + 5, HUD_LINE if over else TEXT)

    def _cursor(self, canvas: pygame.Surface) -> None:
        """What a click would do here: the block as a ghost, where it would come to rest."""
        cell, tile = self.editor.cell_at(self.ui.mouse), self.tile
        if cell is None or self.ui.tip or self.editor.stroke is not None:
            return
        if self.editor.corner is not None:
            left, right = sorted((self.editor.corner[0], cell[0]))
            top, bottom = sorted((self.editor.corner[1], cell[1]))
            pygame.draw.rect(canvas, HUD_LINE, (left * tile, top * tile, (right - left + 1) * tile,
                                                (bottom - top + 1) * tile), 2)
            return
        thing = self.doc.thing_at(*cell)
        if self.editor.selected == HAND:
            if thing is not None and self.doc.draft.rows[thing[1]][thing[0]] not in IN_THE_STILL:
                pygame.draw.rect(canvas, HUD_LINE, (thing[0] * tile, thing[1] * tile, tile, tile), 3)
            return
        block = BY_CHAR[self.editor.selected]
        spot = self.doc.landing(block, *cell)
        self.ui.label(f"{cell[0]},{cell[1]}", cell[0] * tile + 4, TOP_BAR + (cell[1] + 1) * tile + 3, TEXT, 1)
        if spot is None:
            box = pygame.Rect(cell[0] * tile, cell[1] * tile, tile, tile)
            pygame.draw.rect(canvas, RED, box, 2)
            pygame.draw.line(canvas, RED, box.topleft, box.bottomright, 2)
            self.ui.label(self.doc.why_not(block), 12, TOP_BAR + self.editor.room_size[1] - 22, RED)
            return
        reach = 7
        ghost = pygame.Surface(((2 * reach + 1) * tile, (2 * reach + 1) * tile), pygame.SRCALPHA)
        self.pictures.draw(ghost, block.char, spot, self.doc.draft.room(), self.editor.time,
                           at=(reach * tile, reach * tile))
        ghost.set_alpha(165)
        canvas.blit(ghost, ((spot[0] - reach) * tile, (spot[1] - reach) * tile))
        pygame.draw.rect(canvas, (255, 255, 255), (spot[0] * tile, spot[1] * tile, tile, tile), 2)
