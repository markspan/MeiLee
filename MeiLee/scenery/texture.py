"""Gradients, noise and glows that the backdrops and tiles are painted with."""

from __future__ import annotations

import math
import random

import numpy as np
import pygame

from ..palette import Colour


def surface_from(rgb: np.ndarray) -> pygame.Surface:
    return pygame.surfarray.make_surface(np.ascontiguousarray(rgb.swapaxes(0, 1)))


def gradient(w: int, h: int, top: Colour, bottom: Colour) -> np.ndarray:
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    rgb = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    return np.repeat(rgb, w, axis=1)


def noise(w: int, h: int, cell: int, rng: np.random.Generator) -> np.ndarray:
    """Smooth value noise in 0..1, features about ``cell`` pixels across."""
    gw, gh = w // cell + 2, h // cell + 2
    grid = rng.random((gh, gw), dtype=np.float32)
    ys, xs = np.linspace(0, gh - 1.001, h), np.linspace(0, gw - 1.001, w)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = grid[y0][:, x0], grid[y0][:, x0 + 1]
    c, d = grid[y0 + 1][:, x0], grid[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def ridge_line(w: int, base: float, rough: float, rng: random.Random, step: int) -> list[tuple[float, float]]:
    """A mountain skyline by midpoint displacement."""
    n = 2 ** max(2, math.ceil(math.log2(w / step)))
    heights = [base + rng.uniform(-rough, rough), base + rng.uniform(-rough, rough)]
    span, spread = n, rough
    pts = {0: heights[0], n: heights[1]}
    while span > 1:
        half = span // 2
        for x in range(half, n, span):
            pts[x] = (pts[x - half] + pts[x + half]) / 2 + rng.uniform(-spread, spread)
        span, spread = half, spread * 0.55
    return [(x * w / n, pts[x]) for x in range(n + 1)]


_GLOWS: dict[tuple[int, int, Colour], pygame.Surface] = {}


def soft_glow(w: int, h: int, colour: Colour) -> pygame.Surface:
    """A soft elliptical light for additive blending, kept once made."""
    key = (w, h, colour)
    if key not in _GLOWS:
        ys, xs = np.mgrid[0:h, 0:w]
        r2 = ((xs - w / 2) / (w / 2)) ** 2 + ((ys - h * 0.8) / (h * 0.8)) ** 2
        falloff = np.exp(-r2 * 3.2)[..., None]
        rgb = (np.array(colour, np.float32) * falloff).astype(np.uint8)
        _GLOWS[key] = surface_from(rgb)
    return _GLOWS[key]
