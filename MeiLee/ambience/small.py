"""Small life and light: butterflies, motes, and glints on crystal."""

from __future__ import annotations

import math
import random

import numpy as np
import pygame

from ..palette import Colour
from .part import TAU, scaled, soft_spot


class Butterflies:
    """Butterflies tumbling from flower to flower."""

    COLOURS = ((250, 214, 84), (252, 250, 240), (242, 128, 84), (128, 176, 240))

    def __init__(self, size: tuple[int, int], d: int, count: int, seed: int) -> None:
        rng = random.Random(seed)
        self.d, self.w = d, size[0]
        self.flock = [(rng.uniform(0, size[0]), rng.uniform(0.5, 0.8) * size[1], rng.uniform(0.2, 0.45),
                       rng.uniform(0, TAU), rng.choice(self.COLOURS), rng.uniform(1.0, 1.6)) for _ in range(count)]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        d = self.d
        for x0, y0, rate, phase, colour, size in self.flock:
            u = t * rate + phase
            x = x0 + (math.sin(u) * 26 + math.sin(2.7 * u) * 9) * d
            y = y0 + (math.sin(1.6 * u + 1) * 12 + math.sin(6.1 * u) * 2.5) * d
            wing = (0.25 + abs(math.sin(t * 13 + phase))) * 1.8 * size * d
            for side in (-1, 1):
                pygame.draw.polygon(surface, colour, [(x, y), (x + side * wing, y - 1.7 * size * d),
                                                      (x + side * wing * 0.9, y),
                                                      (x + side * wing * 0.6, y + size * d)])
            pygame.draw.line(surface, (50, 40, 40), (x, y - size * d), (x, y + size * d), max(1, d // 3))


class Motes:
    """Specks of light drifting through the air: spores rising in caves, dust turning in temple halls."""

    def __init__(self, size: tuple[int, int], d: int, count: int, colour: Colour, rise: float, seed: int) -> None:
        self.w, self.h = size
        self.d, self.colour = d, colour
        rng = np.random.default_rng(seed)
        self.x0, self.y0 = rng.uniform(0, self.w, count), rng.uniform(0, self.h, count)
        self.vx = rng.uniform(-1.5, 1.5, count) * d
        self.vy = -rng.uniform(0.4, 1.0, count) * rise * d
        self.sway = rng.uniform(2, 6, count) * d
        self.rate = rng.uniform(0.1, 0.35, count) * TAU
        self.pulse = rng.uniform(0.2, 0.6, count) * TAU
        self.phase = rng.uniform(0, TAU, count)
        self.size = np.where(rng.random(count) < 0.25, max(1, d // 2) + 1, max(1, d // 2)).astype(int)

    def draw(self, surface: pygame.Surface, t: float) -> None:
        x = (self.x0 + self.vx * t + self.sway * np.sin(self.rate * t + self.phase)) % self.w
        y = (self.y0 + self.vy * t) % self.h
        glow = 0.55 + 0.45 * np.sin(self.pulse * t + self.phase)
        for xi, yi, g, s in zip(x.astype(int).tolist(), y.astype(int).tolist(), glow.tolist(), self.size.tolist(),
                                strict=True):
            surface.fill(scaled(self.colour, g), (xi, yi, s, s), special_flags=pygame.BLEND_RGB_ADD)


class Glimmer:
    """Lights that breathe: crystals in a cave pulsing slowly, paper windows flickering like lamps."""

    LEVELS = 8

    def __init__(self, rects: list[pygame.Rect], colour: Colour, flicker: bool, seed: int) -> None:
        rng = random.Random(seed)
        self.rects = [(r, rng.uniform(0, TAU), rng.uniform(0.8, 1.25)) for r in rects]
        self.flicker = flicker
        sizes = {(r.w, r.h) for r in rects}
        self.sprites = {(w, h): [soft_spot(w, h, scaled(colour, (k + 1) / self.LEVELS)) for k in range(self.LEVELS)]
                        for w, h in sizes}

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for rect, phase, rate in self.rects:
            if self.flicker:
                level = 0.55 + 0.25 * math.sin(7.3 * rate * t + phase) + 0.2 * math.sin(13.1 * t + 2 * phase)
            else:
                level = 0.5 + 0.5 * math.sin(0.9 * rate * t + phase)
            k = min(self.LEVELS - 1, max(0, int(level * self.LEVELS)))
            surface.blit(self.sprites[(rect.w, rect.h)][k], rect.topleft, special_flags=pygame.BLEND_RGB_ADD)
