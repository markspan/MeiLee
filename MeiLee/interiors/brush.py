"""The painter's tools: a brush that measures in units, and what a painter hands back."""

from __future__ import annotations

import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import pygame

from ..palette import Colour, Palette, mix
from ..raster import Point, soft_light

WIDTH, HEIGHT, FLOOR = 320.0, 176.0, 128.0          # units
HOLE = 66.0                                          # where daylight falls into the sunken lake
WHITE: Colour = (255, 255, 255)
FLAME, EMBER = (255, 190, 96), (255, 112, 40)
RED, GOLD, BRONZE = (158, 42, 34), (214, 168, 70), (146, 104, 56)
WOOD, DARK_WOOD, PAPER = (122, 78, 48), (70, 42, 30), (236, 218, 176)


@dataclass(frozen=True, slots=True)
class Interior:
    """What moves in an interior (units)."""

    lamps: tuple[tuple[float, float, float], ...] = ()         # flickering lights: x, y, radius
    glows: tuple[tuple[float, float, float], ...] = ()         # slowly breathing lights: x, y, radius
    steam: tuple[tuple[float, float, float], ...] = ()         # rising vapour: x, y, size of its puffs
    sparks: tuple[tuple[float, float, float], ...] = ()        # rising embers: x, y, width they rise from
    falls: tuple[tuple[float, float, float, float], ...] = ()  # running water: left, top, width, height
    water: tuple[tuple[float, float, float, float], ...] = ()  # still water that glints: left, top, width, height
    molten: tuple[tuple[float, float, float, float], ...] = () # pouring metal: left, top, width, height
    glow: Colour = FLAME                                       # colour of ``glows``


class Brush:
    """Draws on a surface in units."""

    def __init__(self, surface: pygame.Surface, d: int) -> None:
        self.s, self.d = surface, d

    def _pts(self, points: Sequence[Point]) -> list[Point]:
        return [(x * self.d, y * self.d) for x, y in points]

    def rect(self, colour: Colour, x: float, y: float, w: float, h: float, radius: float = 0) -> None:
        d = self.d
        box = (round(x * d), round(y * d), max(1, round(w * d)), max(1, round(h * d)))
        pygame.draw.rect(self.s, colour, box, border_radius=round(radius * d))

    def frame(self, colour: Colour, x: float, y: float, w: float, h: float, width: float = 1.0) -> None:
        d = self.d
        pygame.draw.rect(self.s, colour, (round(x * d), round(y * d), round(w * d), round(h * d)),
                         max(1, round(width * d)))

    def poly(self, colour: Colour, points: Sequence[Point]) -> None:
        pygame.draw.polygon(self.s, colour, self._pts(points))

    def line(self, colour: Colour, a: Point, b: Point, width: float = 1.0) -> None:
        pygame.draw.line(self.s, colour, *self._pts((a, b)), max(1, round(width * self.d)))

    def path(self, colour: Colour, points: Sequence[Point], width: float = 1.0) -> None:
        pygame.draw.lines(self.s, colour, False, self._pts(points), max(1, round(width * self.d)))

    def disc(self, colour: Colour, x: float, y: float, r: float, width: float = 0) -> None:
        pygame.draw.circle(self.s, colour, (x * self.d, y * self.d), r * self.d,
                           max(1, round(width * self.d)) if width else 0)

    def oval(self, colour: Colour, x: float, y: float, rx: float, ry: float, width: float = 0) -> None:
        d = self.d
        pygame.draw.ellipse(self.s, colour, ((x - rx) * d, (y - ry) * d, 2 * rx * d, 2 * ry * d),
                            max(1, round(width * d)) if width else 0)

    def wash(self, colour: Colour, alpha: int, x: float = 0, y: float = 0, w: float = WIDTH, h: float = HEIGHT) -> None:
        """See-through colour over a box."""
        layer = pygame.Surface((round(w * self.d), round(h * self.d)), pygame.SRCALPHA)
        layer.fill((*colour, alpha))
        self.s.blit(layer, (round(x * self.d), round(y * self.d)))

    def fade(self, top: Colour, bottom: Colour, x: float = 0, y: float = 0, w: float = WIDTH,
             h: float = HEIGHT) -> None:
        """An opaque vertical gradient."""
        x0, x1, y0, rows = round(x * self.d), round((x + w) * self.d), round(y * self.d), max(1, round(h * self.d))
        for k in range(rows):
            self.s.fill(mix(top, bottom, k / rows), (x0, y0 + k, x1 - x0, 1))

    def veil(self, p: Palette, strength: float = 0.3) -> None:
        """Dusk over everything painted so far, deepest at the foot: it steps back behind the play area."""
        self.wash(mix(p.far, p.top, 0.5), round(255 * strength))
        for k in range(6):
            self.wash(p.near, 12, 0, FLOOR - 34 + 6 * k, WIDTH, HEIGHT)

    def beam(self, colour: Colour, alpha: int, points: Sequence[Point]) -> None:
        """A see-through shape: a shaft of light or a shadow."""
        layer = pygame.Surface(self.s.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(layer, (*colour, alpha), self._pts(points))
        self.s.blit(layer, (0, 0))

    def halo(self, x: float, y: float, r: float, colour: Colour) -> None:
        """A soft light added to what is there."""
        size = round(2 * r * self.d)
        small = soft_light(max(2, size // 4), max(2, size // 4), colour)                # painted small, smoothed up
        self.s.blit(pygame.transform.smoothscale(small, (size, size)), (x * self.d - size / 2, y * self.d - size / 2),
                    special_flags=pygame.BLEND_RGB_ADD)


Painter = Callable[[Brush, Palette, random.Random], Interior]
