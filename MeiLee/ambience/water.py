"""Falling and lying water, steam and sparks."""

from __future__ import annotations

import math
import random

import numpy as np
import pygame

from ..palette import Colour
from ..raster import opaque
from .part import TAU, scaled


class Cascade:
    """Falling water: bright streaks sliding down a waterfall, faster towards the foot."""

    def __init__(self, rects: tuple[pygame.Rect, ...], d: int, colour: Colour, speed: float, seed: int) -> None:
        rng = random.Random(seed)
        self.d, self.speed = d, speed
        self.streaks = [(rect, rng.uniform(rect.left + d, rect.right - d), rng.uniform(0, 1),
                         rng.uniform(4, 12) * d, rng.uniform(0.8, 1.3))
                        for rect in rects for _ in range(max(1, rect.w // (2 * d)))]
        self.colour = colour

    def draw(self, surface: pygame.Surface, t: float) -> None:
        width = max(1, self.d // 2)
        for rect, x, phase, length, rate in self.streaks:
            u = (phase + t * rate * self.speed / rect.h) % 1.0
            y = rect.top + rect.h * u * u ** 0.25                      # gathering speed as it falls
            pygame.draw.line(surface, self.colour, (x, y), (x, min(rect.bottom, y + length)), width)


class Ripples:
    """Glints on still water: short bright dashes that brighten and fade, and drift a little."""

    LEVELS = 6

    def __init__(self, rects: tuple[pygame.Rect, ...], d: int, colour: Colour, seed: int, density: float) -> None:
        rng = random.Random(seed)
        self.glints = [(rng.uniform(rect.left, rect.right), rng.uniform(rect.top, rect.bottom),
                        rng.uniform(0, TAU), rng.uniform(0.6, 1.4))
                       for rect in rects for _ in range(max(1, round(rect.w * rect.h * density / (d * d))))]
        self.sprites = []
        for k in range(self.LEVELS):
            dash = opaque((max(2, 6 * d), max(1, d // 2 + 1)))
            dash.fill(scaled(colour, (k + 1) / self.LEVELS))
            self.sprites.append(dash)
        self.d = d

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, phase, rate in self.glints:
            level = math.sin(rate * t + phase)
            if level <= 0.2:
                continue
            k = min(self.LEVELS - 1, int((level - 0.2) / 0.8 * self.LEVELS))
            drift = math.sin(0.3 * t + phase) * 2 * self.d
            surface.blit(self.sprites[k], (x + drift, y), special_flags=pygame.BLEND_RGB_ADD)


class Steam:
    """Vapour curling up from woks, pools and incense: pale puffs that swell, sway and thin out."""

    PUFFS = 7                         # in the air over each source
    LEVELS = 10

    def __init__(self, sources: tuple[tuple[float, float, float], ...], d: int, colour: Colour, rise: float,
                 seed: int) -> None:
        rng = random.Random(seed)
        self.d, self.rise = d, rise
        self.puffs = [(x, y, size, rng.random() / self.PUFFS + k / self.PUFFS, rng.uniform(0, TAU),
                       rng.uniform(0.85, 1.15))
                      for x, y, size in sources for k in range(self.PUFFS)]
        self.colour = colour
        self.sprites: dict[tuple[float, int], pygame.Surface] = {}

    def _puff(self, size: float, level: int) -> pygame.Surface:
        """A soft round puff, ``level`` steps into its life."""
        if (size, level) not in self.sprites:
            age = (level + 0.5) / self.LEVELS
            radius = max(2, round(size * (0.5 + 1.3 * age) * self.d))
            ys, xs = np.mgrid[0:2 * radius, 0:2 * radius]
            r2 = ((xs - radius + 0.5) ** 2 + (ys - radius + 0.5) ** 2) / radius ** 2
            puff = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
            puff.fill((*self.colour, 0))
            alpha = pygame.surfarray.pixels_alpha(puff)
            density = 92 * math.sin(math.pi * min(1.0, age * 1.1 + 0.08))
            alpha[:, :] = (np.clip(1 - r2, 0, 1) ** 1.5 * density).astype(np.uint8).T
            del alpha
            self.sprites[size, level] = puff
        return self.sprites[size, level]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, size, offset, phase, rate in self.puffs:
            height = 14 + 5 * size                                    # how far it climbs before it is gone (units)
            age = (offset + t * rate * self.rise / height) % 1.0
            puff = self._puff(size, int(age * self.LEVELS))
            sway = math.sin(age * 5 + phase + t * 0.3) * size * 0.7 * age
            half = puff.get_width() / 2
            surface.blit(puff, (round((x + sway) * self.d - half), round((y - age * height) * self.d - half)))


class Sparks:
    """Embers leaping up from a fire, winking out as they go."""

    def __init__(self, sources: tuple[tuple[float, float, float], ...], d: int, count: int, seed: int) -> None:
        rng = random.Random(seed)
        self.d = d
        self.sparks = [(x + rng.uniform(-0.5, 0.5) * width, y, rng.random(), rng.uniform(0.35, 0.8),
                        rng.uniform(22, 64),
                        rng.uniform(0, TAU)) for x, y, width in sources for _ in range(count)]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, offset, rate, height, phase in self.sparks:
            age = (offset + t * rate) % 1.0
            px, py = x + math.sin(age * 7 + phase) * 4 * age, y - height * age * (1.5 - 0.5 * age)
            size = max(1, round(self.d * 0.6 * (1.2 - age)))
            surface.fill(scaled((255, 176, 80), 1 - age), (px * self.d, py * self.d, size, size),
                         special_flags=pygame.BLEND_RGB_ADD)
