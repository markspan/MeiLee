"""Snow, rain and fog."""

from __future__ import annotations

import numpy as np
import pygame

from ..config import BackdropConfig
from ..palette import Colour, mix
from .part import TAU


class Snowfall:
    """Flakes falling and swaying, the nearer (bigger) ones faster."""

    def __init__(self, size: tuple[int, int], d: int, cfg: BackdropConfig, wind: float, seed: int) -> None:
        self.w, self.h = size
        self.d, self.wind = d, wind
        n = int(self.w * self.h / (700 * d))
        rng = np.random.default_rng(seed)
        self.x0, self.y0 = rng.uniform(0, self.w, n), rng.uniform(0, self.h, n)
        depth = rng.uniform(0.55, 1.4, n)
        self.speed = depth * cfg.snow_speed * d
        self.sway = rng.uniform(1.5, 5.0, n) * d
        self.rate = rng.uniform(0.25, 0.7, n) * TAU
        self.phase = rng.uniform(0, TAU, n)
        small = max(1, d // 2)
        self.size = np.where(depth > 1.15, small + max(1, d // 4), small).astype(int)

    def draw(self, surface: pygame.Surface, t: float) -> None:
        pad = 4 * self.d
        y = (self.y0 + self.speed * t) % (self.h + 2 * pad) - pad
        x = (self.x0 + self.wind * self.speed * 0.3 * t + self.sway * np.sin(self.rate * t + self.phase)) % self.w
        for xi, yi, s in zip(x.astype(int).tolist(), y.astype(int).tolist(), self.size.tolist(), strict=True):
            surface.fill((245, 248, 255), (xi, yi, s, s))


class Rain:
    """A slanting drizzle, the nearer drops longer and brighter."""

    def __init__(self, size: tuple[int, int], d: int, count: int, colour: Colour, speed: float, wind: float,
                 seed: int) -> None:
        self.w, self.h = size
        rng = np.random.default_rng(seed)
        depth = rng.uniform(0.45, 1.0, count)
        self.x0, self.y0 = rng.uniform(0, self.w, count), rng.uniform(0, self.h, count)
        self.speed, self.slant = depth * speed * d, wind * 0.16
        self.length = depth * 11 * d
        self.pad = 12 * d
        self.width = np.where(depth > 0.85, max(1, d // 3), 1).tolist()
        self.shades = [mix(colour, (255, 255, 255), 0.35 * k) for k in depth.tolist()]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        fallen = (self.y0 + self.speed * t) % (self.h + 2 * self.pad) - self.pad
        x = (self.x0 + self.slant * fallen) % self.w
        for x1, y1, length, width, colour in zip(x.tolist(), fallen.tolist(), self.length.tolist(), self.width,
                                                 self.shades, strict=True):
            pygame.draw.line(surface, colour, (x1 - self.slant * length, y1 - length), (x1, y1), width)


class FogBanks:
    """Long banks of mist sliding past each other over the water."""

    def __init__(self, size: tuple[int, int], d: int, colour: Colour, speed: float, seed: int) -> None:
        self.w = size[0]
        self.banks = []
        for k, (middle, half, strength) in enumerate(((0.55, 0.14, 100), (0.74, 0.12, 120), (0.85, 0.08, 130))):
            height = round(2 * half * size[1])
            bank = _fog(self.w, height, colour, strength, seed + k)
            self.banks.append((bank, round(middle * size[1] - height / 2), speed * d * (0.6 + 0.5 * k) * (-1) ** k))

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for bank, y, v in self.banks:
            x = round(v * t) % self.w
            surface.blit(bank, (x - self.w, y))
            surface.blit(bank, (x, y))


def _fog(w: int, h: int, colour: Colour, strength: int, seed: int) -> pygame.Surface:
    """A bank of mist whose right edge meets its left one."""
    rng = np.random.default_rng(seed)
    across = np.linspace(0, TAU, w // 8, endpoint=False)
    down = np.linspace(0, 1, max(2, h // 8))[:, None]
    wisps = sum(np.sin(k * across + rng.uniform(0, TAU) + rng.uniform(1, 4) * down * k ** 0.5) / k ** 0.8
                for k in range(1, 9))
    density = np.clip(0.62 + 0.3 * wisps, 0, 1) * np.sin(np.pi * down) ** 1.6
    small = pygame.Surface(density.shape[::-1], pygame.SRCALPHA)
    small.fill((*colour, 0))
    alpha = pygame.surfarray.pixels_alpha(small)
    alpha[:, :] = (density * strength).astype(np.uint8).T
    del alpha
    return pygame.transform.smoothscale(small, (w, h))
