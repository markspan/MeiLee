"""Painting the river."""

from __future__ import annotations

import math

import pygame

from ..level import TILE
from ..palette import HUD_BG, HUD_LINE, JADE, TEXT
from ..river import DECK, hide_look
from ..scenery import room_seed
from ..waterside import PUNT_DECK, PUNT_SIZE, RiverArt, Water, draw_glint, draw_glory, draw_trophy
from ..world import Game
from .kit import Kit, Painter


class RiverPainter(Painter):
    """The river: its water, the punt, the hiding places, and Mei Lee's find held high."""

    def __init__(self, kit: Kit) -> None:
        super().__init__(kit)
        self.art = RiverArt(kit.d)
        self._waters: dict[str, Water] = {}

    def forget(self) -> None:
        self._waters.clear()

    def water(self, field: pygame.Surface, game: Game, t: float) -> None:
        """The water, in front of everything that is in it."""
        room, punt = game.room, game.state.punt
        if game.rivers[room.key] is None:
            return
        if room.key not in self._waters:
            self._waters[room.key] = Water(room, self.d, room_seed(room))
        self._waters[room.key].draw(field, t, None if punt is None else (punt.x, punt.vx))

    def punt(self, field: pygame.Surface, game: Game, t: float) -> float:
        """The punt rocking on the water with its lantern lit; returns how far the water lifts it (units)."""
        punt, row, d = game.state.punt, game.rivers[game.room.key], self.d
        if punt is None or row is None:
            return 0.0
        bob = 0.45 * math.sin(t * 1.9) + 0.2 * math.sin(t * 3.1 + 1)
        art = self.art.punt()
        x, y = punt.x - PUNT_SIZE[0] / 2, row * TILE - DECK - PUNT_DECK + bob
        field.blit(art, (round(x * d), round(y * d)))
        level = 0.5 + 0.3 * math.sin(t * 6.3) + 0.2 * math.sin(t * 11.7)
        light = self.art.lamplight(max(0, min(7, int(level * 8))))
        field.blit(light, (round((x + 8.9) * d - light.get_width() / 2), round((y + 6.3) * d - light.get_height() / 2)),
                   special_flags=pygame.BLEND_RGB_ADD)
        return bob

    def hides(self, field: pygame.Surface, game: Game, t: float) -> None:
        """The hiding places along the river; the ones with jade in them glint now and then."""
        s, d, key, every = game.state, self.d, game.room.key, game.cfg.river.glint_every
        for col, row in game.hides[key]:
            searched = (col, row) in s.searched[key]
            art = self.art.hide(hide_look(key, col, row), searched)
            x, foot = (col + 0.5) * TILE * d, (row + 1) * TILE * d
            field.blit(art, (round(x - art.get_width() / 2), round(foot - art.get_height())))
            if every > 0 and not searched and (col, row) in game.gems[key]:
                age = (t + col * 1.7 + row) % every
                if age < 0.7:
                    draw_glint(field, x + (col % 5 - 2) * d, foot - (8 + col % 4) * d, math.sin(math.pi * age / 0.7), d)

    @staticmethod
    def _trophy_place(game: Game) -> tuple[float, float]:
        """Between Mei Lee's raised hands (units)."""
        b = game.state.player.body
        return b.x + 2.5 * b.facing, b.y - 36

    def glory(self, field: pygame.Surface, game: Game) -> None:
        """Rays of light behind Mei Lee and her find."""
        draw_glory(field, *self._trophy_place(game), game.state.player.anim, game.cfg.river.trophy_time, self.d)

    def trophy(self, field: pygame.Surface, game: Game) -> None:
        """Mei Lee's find, held up, and how many there are still to find."""
        p, (found, total) = game.state.player, game.gem_count()
        draw_trophy(field, *self._trophy_place(game), p.anim, self.d)
        above = p.body.y - 80                                            # clear of the jade itself: over it if it fits
        top = min(28.0, above) if above >= 6 else p.body.y + 12
        slide = (1 - min(1.0, p.anim / 0.25)) * 14
        self.text.centred(field, "THE LAST OF THE JADE!" if found == total else "HIDDEN JADE!",
                          self.u(top - slide), JADE, self.px(2))
        line = "UPSTREAM A GATE GROANS OPEN" if found == total else f"{found} OF {total} FOUND"
        self.text.centred(field, line, self.u(top + 19), TEXT, self.px(0.75))

    def prompt(self, field: pygame.Surface, words: str, x: float, y: float, t: float) -> None:
        """A few words on a small plate over something Mei Lee can do, nodding gently."""
        px = self.px(0.5)
        w, h = self.text.width(words, px) + self.u(4), self.u(6.5)
        left = max(self.u(1), min(field.get_width() - w - self.u(1), round(x - w / 2)))
        plate = pygame.Rect(left, round(y - h + math.sin(t * 4) * self.d * 0.6), w, h)
        pygame.draw.rect(field, HUD_BG, plate, border_radius=self.u(1.5))
        pygame.draw.rect(field, HUD_LINE, plate, max(1, self.d // 3), border_radius=self.u(1.5))
        self.text.draw(field, words, plate.x + self.u(2), plate.y + self.u(1.5), TEXT, px)
