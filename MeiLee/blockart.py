"""Art of the blocks that do something: drums, ice, crumbling ledges, icicles and paper lanterns.

Painted three times their size and smoothed down, like the props of the river
(:mod:`MeiLee.waterside`). Units are world units; a tile is 8.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable

import pygame

from .blocks import ICICLE_LENGTH
from .level import TILE
from .palette import PALETTES, Colour, Palette, mix, shade
from .raster import soft_light
from .waterside import fine

LACQUER, HIDE, STUD = (178, 38, 34), (236, 214, 176), (238, 190, 84)
FROST, DEEP_ICE = (236, 248, 255), (96, 158, 204)
PAPER_RED, PAPER_GOLD = (212, 48, 40), (248, 186, 84)
LANTERN_SIZE = (14, 22)               # a lantern's picture (units); its string starts at the top


class BlockArt:
    """The pictures of one theme's blocks at one detail, painted once and kept."""

    def __init__(self, theme: str, detail: int) -> None:
        self.p, self.d = PALETTES[theme], detail
        self._cache: dict[tuple, pygame.Surface] = {}

    def _keep(self, key: tuple, width: float, height: float, paint: Callable[[pygame.Surface, float], None],
              ) -> pygame.Surface:
        if key not in self._cache:
            self._cache[key] = fine(width, height, self.d, paint)
        return self._cache[key]

    def drum(self, first: bool, last: bool) -> pygame.Surface:
        """A tile of a drum lying on its foot; ``first`` and ``last`` round its sides off."""
        return self._keep(("drum", first, last), TILE, TILE, lambda s, u: _drum(s, u, first, last))

    def ice(self, variant: int) -> pygame.Surface:
        return self._keep(("ice", variant), TILE, TILE, lambda s, u: _ice(s, u, random.Random(variant)))

    def ledge(self, variant: int) -> pygame.Surface:
        """A tile of rotten planks, half a tile thick."""
        return self._keep(("ledge", variant), TILE, TILE, lambda s, u: _ledge(s, u, self.p, random.Random(variant)))

    def icicle(self, variant: int) -> pygame.Surface:
        return self._keep(("icicle", variant), TILE, ICICLE_LENGTH + 1,
                          lambda s, u: _icicle(s, u, random.Random(variant)))

    def lantern(self) -> pygame.Surface:
        return self._keep(("lantern",), *LANTERN_SIZE, _lantern)

    def glow(self, level: int) -> pygame.Surface:
        """A lantern's light in one of eight strengths, for additive blending."""
        key = ("glow", level)
        if key not in self._cache:
            size = round(64 * self.d)
            self._cache[key] = soft_light(size, size, shade((116, 62, 26), 0.7 + 0.06 * level))
        return self._cache[key]


def _rect(s: pygame.Surface, u: float, colour: Colour, x: float, y: float, w: float, h: float) -> None:
    s.fill(colour, (round(x * u), round(y * u), math.ceil(w * u), math.ceil(h * u)))


def _drum(s: pygame.Surface, u: float, first: bool, last: bool) -> None:
    for k in range(48):                                                    # the lacquered body, bulging outward
        y = 1.6 + 6.4 * k / 48
        light = 0.62 + 0.6 * math.sin(math.pi * (0.12 + 0.76 * k / 48))
        inset = 0.9 * (2 * k / 48 - 1) ** 2
        x0, x1 = (0.2 + inset if first else 0), (7.8 - inset if last else 8)
        _rect(s, u, shade(LACQUER, light), x0, y, x1 - x0, 0.16)
    _rect(s, u, HIDE, 0.6 if first else 0, 0, 8 - 0.6 * (first + last), 1.5)
    _rect(s, u, (255, 246, 222), 0.6 if first else 0, 0, 8 - 0.6 * (first + last), 0.45)
    _rect(s, u, shade(HIDE, 0.66), 0.6 if first else 0, 1.2, 8 - 0.6 * (first + last), 0.4)
    for x in (1.3, 4.0, 6.7):                                              # studs that hold the hide
        for y, r in ((2.5, 0.52), (7.3, 0.42)):
            pygame.draw.circle(s, shade(STUD, 0.55), (x * u, (y + 0.15) * u), r * u)
            pygame.draw.circle(s, STUD, (x * u, y * u), r * u)
            pygame.draw.circle(s, (255, 244, 196), ((x - 0.15) * u, (y - 0.18) * u), r * 0.4 * u)
    pygame.draw.arc(s, STUD, (2.4 * u, 3.6 * u, 3.2 * u, 3.0 * u), 0.3, 5.2, max(1, round(0.35 * u)))


def _ice(s: pygame.Surface, u: float, rng: random.Random) -> None:
    for k in range(40):
        _rect(s, u, mix(mix(FROST, DEEP_ICE, 0.34), shade(DEEP_ICE, 0.72), k / 39), 0, 8 * k / 40, 8, 0.21)
    for _ in range(3):                                                     # light caught deep inside
        x, y, size = rng.uniform(0, 7), rng.uniform(1.5, 6.5), rng.uniform(1.4, 3.4)
        pygame.draw.polygon(s, mix(DEEP_ICE, FROST, rng.uniform(0.25, 0.5)),
                            [(x * u, y * u), ((x + size) * u, (y - size * 0.4) * u),
                             ((x + size * 0.8) * u, (y + size * 0.3) * u), ((x + 0.3) * u, (y + size * 0.6) * u)])
    for _ in range(3):                                                     # cracks and bubbles
        x, y = rng.uniform(0.5, 7.5), rng.uniform(1.2, 7)
        pygame.draw.line(s, FROST, (x * u, y * u), ((x + rng.uniform(-2, 2)) * u, (y + rng.uniform(0.6, 2)) * u),
                         max(1, round(0.18 * u)))
        pygame.draw.circle(s, mix(DEEP_ICE, FROST, 0.75), (rng.uniform(0.5, 7.5) * u, rng.uniform(2, 7) * u), 0.28 * u)
    _rect(s, u, FROST, 0, 0, 8, 0.6)
    _rect(s, u, mix(FROST, DEEP_ICE, 0.25), 0, 0.6, 8, 0.45)


def _ledge(s: pygame.Surface, u: float, p: Palette, rng: random.Random) -> None:
    wood = mix(p.wood, (128, 116, 104), 0.45)                              # grey with age
    x = 0.0
    while x < 8:
        wide, sag = min(8 - x, rng.uniform(1.6, 2.8)), rng.uniform(0, 0.7)
        tone = shade(wood, rng.uniform(0.8, 1.15))
        pygame.draw.polygon(s, tone, [(px * u, py * u) for px, py in (
            (x + 0.1, sag * 0.4), (x + wide - 0.15, sag * 0.3), (x + wide - 0.2, 2.8 + sag),
            (x + wide * 0.6, 3.4 + sag), (x + wide * 0.35, 2.6 + sag), (x + 0.15, 3.1 + sag))])
        _rect(s, u, shade(tone, 1.3), x + 0.2, sag * 0.4, wide - 0.4, 0.4)
        pygame.draw.line(s, shade(tone, 0.6), ((x + wide * 0.4) * u, 0.6 * u), ((x + wide * 0.55) * u, 2.7 * u),
                         max(1, round(0.25 * u)))
        x += wide
    pygame.draw.line(s, (204, 176, 120), (0, 1.5 * u), (8 * u, 1.7 * u), max(1, round(0.4 * u)))     # a frayed rope


def _icicle(s: pygame.Surface, u: float, rng: random.Random) -> None:
    for x, length, half in ((4, ICICLE_LENGTH, 2.3), (1.7, rng.uniform(3, 5.5), 1.2), (6.3, rng.uniform(3, 6), 1.3)):
        for k in range(60):
            t = k / 60
            w = half * (1 - t) ** 0.8 * (1 + 0.1 * math.sin(t * 26))
            y = length * t
            for part, tone in ((0.0, 0.2), (0.45, 0.85), (0.8, 0.55), (1.35, 0.1)):
                _rect(s, u, mix(DEEP_ICE, FROST, tone), x - w + w * part, y, w * (2 - part), length / 60 + 0.05)


def _lantern(s: pygame.Surface, u: float) -> None:
    pygame.draw.line(s, (92, 66, 46), (7 * u, 0), (7 * u, 5 * u), max(1, round(0.5 * u)))
    for k in range(40):                                                    # ribs of paper round a flame
        a = -1 + 2 * (k + 0.5) / 40
        half = 5.4 * math.sqrt(1 - a * a) ** 0.8
        y = 9.8 + a * 4.3
        for j in range(28):
            b = -1 + 2 * (j + 0.5) / 28
            heat = math.exp(-(a * a * 1.6 + b * b * 2.0))
            _rect(s, u, mix(PAPER_RED, PAPER_GOLD, heat * (0.86 if k % 7 else 0.55)), 7 + b * half - half / 28, y,
                  half / 14 + 0.05, 0.24)
    for y in (4.8, 13.8):
        _rect(s, u, STUD, 4.8, y, 4.4, 1.0)
        _rect(s, u, shade(STUD, 0.7), 4.8, y + 0.7, 4.4, 0.3)
    for x in (6.2, 7.0, 7.8):
        pygame.draw.line(s, PAPER_RED, (x * u, 14.8 * u), ((x + 0.1) * u, 20.4 * u), max(1, round(0.4 * u)))
    pygame.draw.circle(s, STUD, (7 * u, 15.6 * u), 0.8 * u)


def draw_lantern(surface: pygame.Surface, art: BlockArt, x: float, y: float, time: float) -> None:
    """A lantern hanging from (x, y) (units), swinging a little, its flame unsteady."""
    d = art.d
    phase = x * 0.13
    turn = 3.2 * math.sin(time * 1.1 + phase)
    picture = pygame.transform.rotate(art.lantern(), turn)
    reach = LANTERN_SIZE[1] / 2                                            # from the nail to the picture's middle
    cx, cy = (x + math.sin(math.radians(turn)) * reach) * d, (y + math.cos(math.radians(turn)) * reach) * d
    level = 0.55 + 0.25 * math.sin(time * 5.7 + phase) + 0.2 * math.sin(time * 13.3 + 2 * phase)
    light = art.glow(max(0, min(7, int(level * 8))))
    surface.blit(light, (cx - light.get_width() / 2, cy - light.get_height() / 2), special_flags=pygame.BLEND_RGB_ADD)
    surface.blit(picture, (cx - picture.get_width() / 2, cy - picture.get_height() / 2))
