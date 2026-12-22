"""Painting the map of the mountain."""

from __future__ import annotations

import math

import pygame

from ..animation import Pose
from ..level import COLUMNS, Room, layout
from ..palette import DIM, HUD_LINE, JADE, PALETTES, RED, mix, shade
from ..world import Game
from .kit import Kit, Painter

VEIL = (6, 6, 14, 236)
UNKNOWN, UNKNOWN_EDGE, UNKNOWN_MARK = (30, 30, 44), (70, 70, 92), (110, 110, 134)      # rooms heard of, not seen


class MapPainter(Painter):
    """The map: rooms found in their colours, their unexplored neighbours as '?'."""

    def __init__(self, kit: Kit) -> None:
        super().__init__(kit)
        self._places: dict[str, tuple[int, int]] | None = None

    def forget(self) -> None:
        self._places = None

    def draw(self, frame: pygame.Surface, game: Game, title: str = "") -> None:
        s = game.state
        if self._places is None:
            self._places = layout(game.rooms)
        places = self._places
        veil = pygame.Surface(frame.get_size(), pygame.SRCALPHA)
        veil.fill(VEIL)
        frame.blit(veil, (0, 0))
        self._heading(frame, game, title)
        cols = max(x for x, _ in places.values()) + 1
        rows = max(y for _, y in places.values()) + 1
        cw, ch = self.u(34), self.u(min(20, 134 / rows))
        ox, oy = (frame.get_width() - cols * cw) // 2, self.u(35)
        seen = {t for k in s.visited for t in game.rooms[k].exits.values()} | s.visited
        cells = {k: pygame.Rect(ox + x * cw, oy + y * ch, cw, ch) for k, (x, y) in places.items() if k in seen}
        self._links(frame, game, cells)
        for key, cell in cells.items():
            inner = cell.inflate(-self.u(5), -self.u(5))
            if key in s.visited:
                self._found(frame, game, key, inner)
            else:
                self._unknown(frame, inner)
        y = oy + rows * ch + self.u(5)
        self.text.centred(frame, game.room.name.upper(), y, HUD_LINE, self.px(0.75))
        legend = "RED: A GATE STILL SHUT    DOTS: JADE LEFT    ?: NOT YET VISITED"
        self.text.centred(frame, legend, y + self.u(10), DIM, self.px(0.5))

    def _heading(self, frame: pygame.Surface, game: Game, title: str) -> None:
        s, hiding = game.state, [k for k in game.rooms if game.seals[k] or game.gems[k]]
        cleared, total = sum(1 for k in hiding if not game.seals_left(k) + game.gems_left(k)), len(hiding)
        summary = (f"ROOMS FOUND {len(s.visited)}/{len(game.rooms)}   CLEARED {cleared}/{total}   "
                   f"PAGES {s.pages_read}/{len(self.kit.pages())}")
        self.text.centred(frame, title or "MAP OF THE JADE PEAK", self.u(9), HUD_LINE, self.px(1))
        self.text.centred(frame, summary, self.u(23), DIM, self.px(0.5))

    def _links(self, frame: pygame.Surface, game: Game, cells: dict[str, pygame.Rect]) -> None:
        """The ways between rooms, red where a gate is still shut."""
        d, visited = self.d, game.state.visited
        for key, cell in cells.items():
            for side, target in game.rooms[key].exits.items():
                if side not in ("right", "down") or target not in cells or not ({key, target} & visited):
                    continue
                colour = RED if _link_shut(game, key, side) else shade(HUD_LINE, 0.85)
                if side == "right":
                    frame.fill(colour, (cell.right - self.u(3), cell.centery - d, self.u(6), 2 * d))
                else:
                    frame.fill(colour, (cell.centerx - d, cell.bottom - self.u(3), 2 * d, self.u(6)))

    def _unknown(self, frame: pygame.Surface, inner: pygame.Rect) -> None:
        big = self.px(0.75)
        pygame.draw.rect(frame, UNKNOWN, inner, border_radius=self.u(2))
        pygame.draw.rect(frame, UNKNOWN_EDGE, inner, max(1, self.d // 2), border_radius=self.u(2))
        self.text.draw(frame, "?", inner.centerx - self.text.width("?", big) // 2, inner.centery - self.u(2.5),
                       UNKNOWN_MARK, big)

    def _found(self, frame: pygame.Surface, game: Game, key: str, inner: pygame.Rect) -> None:
        """A room in its colours: a dot for every piece of jade left, a tick when it has given up all of it."""
        d, p = self.d, PALETTES[game.rooms[key].theme]
        fill = shade(mix(p.top, p.bottom, 0.45), 0.75)
        pygame.draw.rect(frame, fill, inner, border_radius=self.u(2))
        pygame.draw.rect(frame, shade(fill, 1.6), inner, max(1, d // 2), border_radius=self.u(2))
        left = game.seals_left(key) + game.gems_left(key)
        for i in range(left):
            pygame.draw.circle(frame, JADE, (inner.x + self.u(4 + i * 4), inner.bottom - self.u(4)), self.u(1.4))
        if not left and (game.seals[key] or game.gems[key]):
            tick = [(inner.x + self.u(3), inner.bottom - self.u(5)), (inner.x + self.u(5), inner.bottom - self.u(3)),
                    (inner.x + self.u(9), inner.bottom - self.u(8))]
            pygame.draw.lines(frame, JADE, False, tick, max(2, d // 2 + 1))
        if key == game.state.room:
            pulse = 0.5 + 0.5 * math.sin(game.state.time * 6)
            glow = mix(HUD_LINE, (255, 255, 255), pulse * 0.5)
            pygame.draw.rect(frame, glow, inner.inflate(self.u(2), self.u(2)), max(2, d // 2 + 1),
                             border_radius=self.u(3))
            self.icons.blit(frame, "mei", Pose("stand"), inner.centerx + self.u(6), inner.bottom - self.u(2))


def _link_shut(game: Game, key: str, side: str) -> bool:
    """Whether the way right or down out of room ``key`` passes a gate that is still shut, on either side of it."""
    room = game.rooms[key]
    other = game.rooms[room.exits[side]]

    def closed_in(there: Room, columns: set[int]) -> bool:
        return any(col in columns and group not in game.state.open_groups
                   for (col, _), group in game.gates[there.key].items())

    if side == "down":                                   # by a ladder, or a gate over one
        columns = {col for col, char in enumerate(room.rows[-1]) if char.isupper()}
        return closed_in(room, columns) or closed_in(other, columns)
    return closed_in(room, {COLUMNS - 1}) or closed_in(other, {0})
