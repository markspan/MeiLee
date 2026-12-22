"""What the vistas share: colours, eaves, roofs, pines, willows and water."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import pygame

from ..palette import Colour, Palette, Tint, mix, shade


@dataclass(frozen=True, slots=True)
class Vista:
    """What a vista's moving parts need: where water falls and lies (pixels), and what else lives there (units)."""

    falls: tuple[pygame.Rect, ...] = ()
    water: tuple[pygame.Rect, ...] = ()
    smoke: tuple[tuple[float, float, float], ...] = ()           # a chimney's x, y and the width of its smoke
    lamps: tuple[tuple[float, float, float], ...] = ()           # a lamp's x, y and the reach of its light
    folk: tuple[Any, ...] = ()                                   # people who draw themselves (village.Folk)
    butterflies: int = 0


Painter = Callable[[pygame.Surface, Palette, random.Random, int], Vista]


def tinted(p: Palette) -> Tint:
    """Colour as the backdrop's light shows it: dimmer by night, a quarter of the way to the dusk haze."""
    dusk = mix(p.bottom, p.top, 0.4)
    tint = 0.55 if p.stars else 0.85
    return lambda c: mix(shade(c, tint), dusk, 0.25)


TEMPLE_RED, TEMPLE_GOLD, TEMPLE_ROOF, TEMPLE_STONE = (150, 36, 30), (214, 168, 64), (38, 52, 58), (150, 140, 128)


def draw_eaves(surface: pygame.Surface, cx: float, y: float, half: float, depth: float, colour: Colour,
               edge: Colour, d: int) -> None:
    """A sweeping tiled roof: broad, sagging in the middle, its four corners turned up."""
    curl = depth * 0.9
    pts = [(cx - half - curl, y - curl * 0.9), (cx - half + depth * 0.6, y), (cx - half * 0.5, y + depth * 0.15),
           (cx + half * 0.5, y + depth * 0.15), (cx + half - depth * 0.6, y), (cx + half + curl, y - curl * 0.9),
           (cx + half * 0.62, y - depth * 1.35), (cx - half * 0.62, y - depth * 1.35)]
    pygame.draw.polygon(surface, colour, pts)
    for k in range(1, 9):                                        # rows of roof tiles
        x = cx - half * 0.62 + k * half * 1.24 / 9
        pygame.draw.line(surface, shade(colour, 0.75), (x, y - depth * 1.3), (x + (x - cx) * 0.15, y), max(1, d // 2))
    pygame.draw.lines(surface, edge, False, pts[:6], max(1, d))  # gilded eave line
    ridge_y = y - depth * 1.35
    pygame.draw.line(surface, edge, (cx - half * 0.62, ridge_y), (cx + half * 0.62, ridge_y), max(2, d + d // 2))
    for side in (-1, 1):                                         # ridge ornaments
        x = cx + side * half * 0.62
        pygame.draw.polygon(surface, edge, [(x, ridge_y), (x + side * depth * 0.5, ridge_y - depth * 0.9),
                                            (x - side * depth * 0.2, ridge_y - depth * 0.3)])


BAMBOO, LEAF, ROCK, MOSS = (118, 156, 74), (74, 118, 52), (124, 114, 106), (86, 120, 62)
WATER, FOAM, EARTH, THATCH = (150, 196, 218), (236, 246, 250), (118, 92, 62), (176, 146, 92)
WALL, BRICK, TIMBER = (156, 146, 128), (122, 110, 98), (96, 64, 44)


def draw_line(surface: pygame.Surface, colour: Colour, a: tuple[float, float], b: tuple[float, float],
              width: float) -> None:
    pygame.draw.line(surface, colour, a, b, max(1, round(width)))


def draw_veil(surface: pygame.Surface, colour: Colour, alpha: int, top: float = 0.0) -> None:
    """Mist over everything painted so far below ``top``: pushes it into the distance."""
    w, h = surface.get_size()
    layer = pygame.Surface((w, h - int(top)), pygame.SRCALPHA)
    layer.fill((*colour, alpha))
    surface.blit(layer, (0, int(top)))


def reflect(surface: pygame.Surface, line: float, rect: pygame.Rect, alpha: int) -> None:
    """Mirror what stands above the waterline ``line`` into ``rect`` (the water below it), faintly."""
    height = min(rect.h, int(line))
    if height <= 0:
        return
    above = surface.subsurface(pygame.Rect(rect.x, int(line) - height, rect.w, height)).copy()
    mirror = pygame.transform.flip(above, False, True)
    mirror.set_alpha(alpha)
    surface.blit(mirror, (rect.x, int(line)))


def lay_water(surface: pygame.Surface, rect: pygame.Rect, p: Palette, col: Tint, rng: random.Random, d: int,
           line: float | None = None) -> pygame.Rect:
    """Still water: the sky's colours, what stands above it mirrored, ripple lines; returns ``rect``."""
    top, bottom = col(mix(p.top, WATER, 0.45)), col(mix(p.bottom, WATER, 0.35))
    for y in range(rect.top, rect.bottom):
        t = (y - rect.top) / max(1, rect.h - 1)
        pygame.draw.line(surface, mix(bottom, top, t * 0.8), (rect.left, y), (rect.right - 1, y))
    reflect(surface, rect.top if line is None else line, rect, 70)
    light = mix(col(p.light), (255, 255, 255), 0.3)
    for _ in range(int(rect.w * rect.h / (260 * d * d))):
        x, y = rng.uniform(rect.left, rect.right), rng.uniform(rect.top + 2 * d, rect.bottom)
        length = rng.uniform(3, 10) * d * (0.5 + (y - rect.top) / rect.h)
        draw_line(surface, mix(light, top, rng.uniform(0.3, 0.7)), (x - length / 2, y), (x + length / 2, y), d / 2)
    return rect


def draw_pine(surface: pygame.Surface, x: float, y: float, height: float, colour: Colour, lean: float = 0.0) -> None:
    """A wind-shaped pine: a crooked trunk and flat tiers of needles."""
    trunk = shade(colour, 0.7)
    draw_line(surface, trunk, (x, y), (x + lean * height, y - height), max(1, height / 14))
    for k in range(4):
        cx = x + lean * height * (0.45 + 0.18 * k)
        cy = y - height * (0.45 + 0.17 * k)
        half = height * (0.42 - 0.08 * k)
        pygame.draw.ellipse(surface, colour, (cx - half, cy - half * 0.22, 2 * half, half * 0.44))
        pygame.draw.ellipse(surface, mix(colour, (255, 255, 255), 0.12),
                            (cx - half * 0.8, cy - half * 0.22, 1.4 * half, half * 0.2))


def draw_willow(surface: pygame.Surface, x: float, y: float, height: float, trunk: Colour, leaf: Colour,
            rng: random.Random, d: int) -> None:
    """A weeping willow: a leaning trunk forking into a crown that falls in a curtain of strands."""
    top = (x + height * 0.1, y - height * 0.8)
    draw_line(surface, trunk, (x, y), top, height / 10)
    for side in (-1, 1):
        draw_line(surface, trunk, top, (top[0] + side * height * 0.22, top[1] - height * 0.15), height / 18)
    crown_w = height * 0.62
    for k in range(int(34 + height / d)):
        u = rng.uniform(-1, 1)
        sx = top[0] + u * crown_w
        sy = top[1] - height * 0.18 * (1 - u * u) + rng.uniform(-0.04, 0.04) * height
        length = (0.45 + 0.35 * (1 - abs(u))) * height * rng.uniform(0.8, 1.1)
        sway = rng.uniform(0.5, 1.5) * d
        pts = [(sx + u * k2 * 0.6 * d + math.sin(k2 * 0.6 + k) * sway, sy + k2 * length / 8) for k2 in range(9)]
        tone = mix(leaf, (255, 255, 255), rng.uniform(0, 0.18)) if k % 3 else shade(leaf, 0.82)
        pygame.draw.lines(surface, tone, False, pts, max(1, d))


def lay_ground(surface: pygame.Surface, top: float, colour: Colour, rng: random.Random, d: int,
            pines: Colour | None = None, x0: float = 0.0, x1: float | None = None) -> None:
    """Rolling foreground ground from ``top`` down to the bottom, with a few pines on it."""
    w, h = surface.get_size()
    x1 = w if x1 is None else x1
    phase = rng.uniform(0, math.tau)
    pts = [(x0 + (x1 - x0) * k / 24, top + math.sin(k * 0.55 + phase) * 3 * d + rng.uniform(-1, 1) * d)
           for k in range(25)]
    pygame.draw.polygon(surface, colour, [(x0, h), *pts, (x1, h)])
    pygame.draw.lines(surface, mix(colour, (255, 255, 255), 0.15), False, pts, max(1, d))
    if pines is not None:
        for x, y in pts[1:-1:3]:
            if rng.random() < 0.6:
                draw_pine(surface, x, y + d, rng.uniform(10, 18) * d, pines, rng.uniform(-0.15, 0.15))


def _roof(surface: pygame.Surface, cx: float, y: float, half: float, rise: float, colour: Colour,
          edge: Colour, d: int) -> None:
    """A small hipped roof with turned-up corners (a pavilion's or a watchtower's)."""
    curl = rise * 0.6
    pts = [(cx - half - curl, y - curl), (cx - half * 0.6, y), (cx + half * 0.6, y), (cx + half + curl, y - curl),
           (cx + half * 0.25, y - rise), (cx - half * 0.25, y - rise)]
    pygame.draw.polygon(surface, colour, pts)
    pygame.draw.lines(surface, edge, False, pts[:4], max(1, d))


def snow_on(surface: pygame.Surface, p: Palette, a: tuple[float, float], b: tuple[float, float], d: int) -> None:
    """A rim of snow along a top edge, in snowy and night themes."""
    if p.cap_kind == "snow":
        draw_line(surface, shade(p.cap, 0.8 if p.stars else 1.0), a, b, 1.5 * d)


def draw_pagoda(surface: pygame.Surface, x: float, ground: float, half: float, storeys: int, col: Tint,
                d: int) -> float:
    """A pagoda: storeys narrowing upwards, each under its own sweeping eaves; returns its top."""
    body, roof, gold = col((150, 62, 50)), col((46, 56, 62)), col((210, 164, 66))
    y = ground
    for _ in range(storeys):
        height = half * 0.9
        pygame.draw.rect(surface, body, (x - half * 0.55, y - height, half * 1.1, height))
        y -= height
        draw_eaves(surface, x, y, half, half * 0.32, roof, gold, d)
        y -= half * 0.35
        half *= 0.88
    draw_line(surface, gold, (x, y), (x, y - half * 1.6), d)
    for k in range(3):
        pygame.draw.circle(surface, gold, (x, y - half * (0.5 + 0.35 * k)), max(1, round(d * (1.2 - 0.25 * k))))
    return y - half * 1.6
