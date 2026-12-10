"""Vistas: close backdrops painted on a room's land layer, in front of the far mountains.

Each vista is a painter ``(land, palette, rng, detail) -> Vista`` registered
in :data:`VISTAS` under the name a room's ``backdrop`` setting uses
(:data:`MeiLee.level.BACKDROPS`). Painters tint their colours to the theme's
light (dimmer by night, warmer at dusk) so a vista sits behind the play area
instead of competing with it. A :class:`Vista` tells :mod:`MeiLee.ambience`
where water falls or glints, so it can move.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from .palette import Colour, Palette, mix, shade


@dataclass(frozen=True, slots=True)
class Vista:
    """What a vista's moving parts need: where water falls, where water lies (pixels)."""

    falls: tuple[pygame.Rect, ...] = ()
    water: tuple[pygame.Rect, ...] = ()


Painter = Callable[[pygame.Surface, Palette, random.Random, int], Vista]


def _tinted(p: Palette) -> Callable[[Colour], Colour]:
    """Colour as the backdrop's light shows it: dimmer by night, a quarter of the way to the dusk haze."""
    dusk = mix(p.bottom, p.top, 0.4)
    tint = 0.55 if p.stars else 0.85
    return lambda c: mix(shade(c, tint), dusk, 0.25)


TEMPLE_RED, TEMPLE_GOLD, TEMPLE_ROOF, TEMPLE_STONE = (150, 36, 30), (214, 168, 64), (38, 52, 58), (150, 140, 128)


def _eaves(surface: pygame.Surface, cx: float, y: float, half: float, depth: float, colour, edge, d: int) -> None:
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


def great_temple(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A large temple close behind the room: terrace and stair, a double-eaved hall, two pagodas."""
    w, h = land.get_size()
    night = p.stars
    col = _tinted(p)
    red, gold, roof, stone = col(TEMPLE_RED), col(TEMPLE_GOLD), col(TEMPLE_ROOF), col(TEMPLE_STONE)
    glow = (255, 196, 110) if night else mix(gold, (255, 240, 200), 0.3)
    cx, ground = w * 0.5, h * 0.74
    # terrace with a central stair
    terrace_top = ground - h * 0.07
    pygame.draw.rect(land, stone, (cx - w * 0.36, terrace_top, w * 0.72, ground - terrace_top + h * 0.3))
    pygame.draw.line(land, shade(stone, 1.15), (cx - w * 0.36, terrace_top), (cx + w * 0.36, terrace_top), max(1, d))
    for k in range(9):                                            # balustrade posts
        x = cx - w * 0.34 + k * w * 0.085
        pygame.draw.rect(land, shade(stone, 0.85), (x, terrace_top - 3 * d, 2 * d, 3 * d))
    stair_w = w * 0.1
    for k in range(8):
        y = terrace_top + k * (ground - terrace_top) / 8
        pygame.draw.line(land, shade(stone, 0.8 + 0.03 * k), (cx - stair_w / 2, y), (cx + stair_w / 2, y), max(1, d))
    # the main hall: a row of red columns under a double-eaved roof
    hall_half, hall_h = w * 0.22, h * 0.17
    hall_top = terrace_top - hall_h
    pygame.draw.rect(land, shade(red, 0.7), (cx - hall_half, hall_top, 2 * hall_half, hall_h))
    for k in range(9):
        x = cx - hall_half + (k + 0.5) * 2 * hall_half / 9
        pygame.draw.rect(land, red, (x - 1.5 * d, hall_top, 3 * d, hall_h))
        if k not in (0, 8):                                       # lattice doors and windows between columns
            door = pygame.Rect(x + 2 * d, hall_top + hall_h * 0.25, 2 * hall_half / 9 - 4 * d, hall_h * 0.7)
            pygame.draw.rect(land, glow if night and k % 2 else shade(red, 0.55), door)
            for j in range(1, 4):
                pygame.draw.line(land, shade(red, 0.4), (door.x, door.y + j * door.h / 4),
                                 (door.right, door.y + j * door.h / 4), max(1, d // 2))
    pygame.draw.rect(land, gold, (cx - hall_half, hall_top, 2 * hall_half, 2 * d))   # gilded lintel
    _eaves(land, cx, hall_top, hall_half * 1.15, h * 0.05, roof, gold, d)
    upper_y = hall_top - h * 0.075
    pygame.draw.rect(land, shade(red, 0.8), (cx - hall_half * 0.62, upper_y, hall_half * 1.24, h * 0.03))
    _eaves(land, cx, upper_y, hall_half * 0.8, h * 0.045, roof, gold, d)
    # name board under the upper eaves
    pygame.draw.rect(land, gold, (cx - 7 * d, upper_y + d, 14 * d, 5 * d))
    pygame.draw.rect(land, shade(red, 0.6), (cx - 6 * d, upper_y + 2 * d, 12 * d, 3 * d))
    # red lanterns hanging from the lower eaves
    for side in (-1, 1):
        for k in (0.35, 0.75):
            x = cx + side * hall_half * k
            pygame.draw.line(land, gold, (x, hall_top + d), (x, hall_top + 4 * d), max(1, d // 2))
            lantern = (230, 70, 50) if night else col((210, 50, 40))
            pygame.draw.ellipse(land, lantern, (x - 2 * d, hall_top + 4 * d, 4 * d, 5 * d))
            pygame.draw.line(land, gold, (x - 2 * d, hall_top + 6 * d), (x + 2 * d, hall_top + 6 * d), max(1, d // 2))
    # a pagoda on each side
    for side in (-1, 1):
        px, y, half = cx + side * w * 0.33, terrace_top, w * 0.05
        for storey in range(5):
            height = h * (0.07 - 0.008 * storey)
            pygame.draw.rect(land, shade(red, 0.75), (px - half * 0.55, y - height, half * 1.1, height))
            if night and storey % 2 == 0:
                pygame.draw.rect(land, glow, (px - d, y - height * 0.7, 2 * d, height * 0.4))
            y -= height
            _eaves(land, px, y, half, h * 0.022, roof, gold, d)
            half *= 0.85
        pygame.draw.line(land, gold, (px, y - h * 0.03), (px, y - h * 0.09), max(1, d))
        for k in range(3):
            pygame.draw.circle(land, gold, (px, y - h * (0.045 + 0.016 * k)), max(1, round(1.3 * d - 0.3 * d * k)))
    return Vista()



# ----------------------------------------------------------------- helpers
BAMBOO, LEAF, ROCK, MOSS = (118, 156, 74), (74, 118, 52), (124, 114, 106), (86, 120, 62)
WATER, FOAM, EARTH, THATCH = (150, 196, 218), (236, 246, 250), (118, 92, 62), (176, 146, 92)
WALL, BRICK, TIMBER = (156, 146, 128), (122, 110, 98), (96, 64, 44)


def _line(surface: pygame.Surface, colour: Colour, a, b, width: float) -> None:
    pygame.draw.line(surface, colour, a, b, max(1, round(width)))


def _veil(surface: pygame.Surface, colour: Colour, alpha: int, top: float = 0.0) -> None:
    """Mist over everything painted so far below ``top``: pushes it into the distance."""
    w, h = surface.get_size()
    layer = pygame.Surface((w, h - int(top)), pygame.SRCALPHA)
    layer.fill((*colour, alpha))
    surface.blit(layer, (0, int(top)))


def _reflect(surface: pygame.Surface, line: float, rect: pygame.Rect, alpha: int) -> None:
    """Mirror what stands above the waterline ``line`` into ``rect`` (the water below it), faintly."""
    height = min(rect.h, int(line))
    if height <= 0:
        return
    above = surface.subsurface(pygame.Rect(rect.x, int(line) - height, rect.w, height)).copy()
    mirror = pygame.transform.flip(above, False, True)
    mirror.set_alpha(alpha)
    surface.blit(mirror, (rect.x, int(line)))


def _water(surface: pygame.Surface, rect: pygame.Rect, p: Palette, col, rng: random.Random, d: int,
           line: float | None = None) -> pygame.Rect:
    """Still water: the sky's colours, what stands above it mirrored, ripple lines; returns ``rect``."""
    top, bottom = col(mix(p.top, WATER, 0.45)), col(mix(p.bottom, WATER, 0.35))
    for y in range(rect.top, rect.bottom):
        t = (y - rect.top) / max(1, rect.h - 1)
        pygame.draw.line(surface, mix(bottom, top, t * 0.8), (rect.left, y), (rect.right - 1, y))
    _reflect(surface, rect.top if line is None else line, rect, 70)
    light = mix(col(p.light), (255, 255, 255), 0.3)
    for _ in range(int(rect.w * rect.h / (260 * d * d))):
        x, y = rng.uniform(rect.left, rect.right), rng.uniform(rect.top + 2 * d, rect.bottom)
        length = rng.uniform(3, 10) * d * (0.5 + (y - rect.top) / rect.h)
        _line(surface, mix(light, top, rng.uniform(0.3, 0.7)), (x - length / 2, y), (x + length / 2, y), d / 2)
    return rect


def _pine(surface: pygame.Surface, x: float, y: float, height: float, colour: Colour, lean: float = 0.0) -> None:
    """A wind-shaped pine: a crooked trunk and flat tiers of needles."""
    trunk = shade(colour, 0.7)
    _line(surface, trunk, (x, y), (x + lean * height, y - height), max(1, height / 14))
    for k in range(4):
        cx = x + lean * height * (0.45 + 0.18 * k)
        cy = y - height * (0.45 + 0.17 * k)
        half = height * (0.42 - 0.08 * k)
        pygame.draw.ellipse(surface, colour, (cx - half, cy - half * 0.22, 2 * half, half * 0.44))
        pygame.draw.ellipse(surface, mix(colour, (255, 255, 255), 0.12),
                            (cx - half * 0.8, cy - half * 0.22, 1.4 * half, half * 0.2))


def _willow(surface: pygame.Surface, x: float, y: float, height: float, trunk: Colour, leaf: Colour,
            rng: random.Random, d: int) -> None:
    """A weeping willow: a leaning trunk forking into a crown that falls in a curtain of strands."""
    top = (x + height * 0.1, y - height * 0.8)
    _line(surface, trunk, (x, y), top, height / 10)
    for side in (-1, 1):
        _line(surface, trunk, top, (top[0] + side * height * 0.22, top[1] - height * 0.15), height / 18)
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


def _ground(surface: pygame.Surface, top: float, colour: Colour, rng: random.Random, d: int,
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
                _pine(surface, x, y + d, rng.uniform(10, 18) * d, pines, rng.uniform(-0.15, 0.15))


def _roof(surface: pygame.Surface, cx: float, y: float, half: float, rise: float, colour: Colour,
          edge: Colour, d: int) -> None:
    """A small hipped roof with turned-up corners (a pavilion's or a watchtower's)."""
    curl = rise * 0.6
    pts = [(cx - half - curl, y - curl), (cx - half * 0.6, y), (cx + half * 0.6, y), (cx + half + curl, y - curl),
           (cx + half * 0.25, y - rise), (cx - half * 0.25, y - rise)]
    pygame.draw.polygon(surface, colour, pts)
    pygame.draw.lines(surface, edge, False, pts[:4], max(1, d))


def _snow_on(surface: pygame.Surface, p: Palette, a, b, d: int) -> None:
    """A rim of snow along a top edge, in snowy and night themes."""
    if p.cap_kind == "snow":
        _line(surface, shade(p.cap, 0.8 if p.stars else 1.0), a, b, 1.5 * d)


# ------------------------------------------------------------------ painters
def bamboo(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A bamboo grove: three depths of culms with ringed nodes and leaf sprays, shafts of light between."""
    w, h = land.get_size()
    col = _tinted(p)
    haze = mix(p.bottom, p.top, 0.3)
    for depth, count, width in ((0, 22, 1.8), (1, 14, 3.0), (2, 7, 5.0)):
        culm = mix(col(shade(BAMBOO, 0.7 + 0.2 * depth)), haze, 0.36 - 0.18 * depth)
        leaf = mix(col(shade(LEAF, 0.75 + 0.15 * depth)), haze, 0.3 - 0.15 * depth)
        for _ in range(count):
            x, lean = rng.uniform(-0.02, 1.02) * w, rng.uniform(-0.05, 0.05)
            half = width * d * rng.uniform(0.85, 1.15) / 2
            top = (x + lean * h, -2 * d)
            pygame.draw.polygon(land, culm, [(x - half, h), (top[0] - half * 0.85, top[1]),
                                             (top[0] + half * 0.85, top[1]), (x + half, h)])
            _line(land, mix(culm, (255, 255, 255), 0.22), (x - half * 0.35, h), (top[0] - half * 0.3, top[1]),
                  half * 0.5)
            _line(land, shade(culm, 0.78), (x + half * 0.55, h), (top[0] + half * 0.5, top[1]), half * 0.35)
            step = rng.uniform(11, 15) * d * (0.8 + 0.2 * depth)
            y = h - rng.uniform(0, step)
            while y > 0:
                nx = x + lean * (h - y)
                _line(land, shade(culm, 0.62), (nx - half, y), (nx + half, y), d * 0.9)
                _line(land, mix(culm, (255, 255, 255), 0.35), (nx - half, y - d), (nx + half, y - d), d * 0.5)
                if y < h * 0.7 and rng.random() < 0.5:                # a spray of leaves on a twig
                    side = rng.choice((-1, 1))
                    tip = (nx + side * rng.uniform(5, 9) * d, y - rng.uniform(2, 5) * d)
                    _line(land, shade(culm, 0.8), (nx, y), tip, d * 0.5)
                    for k in range(rng.randint(3, 6)):
                        a = math.radians(rng.uniform(10, 60) + 22 * k)
                        length = rng.uniform(5, 9) * d * (0.8 + 0.25 * depth)
                        end = (tip[0] + side * math.cos(a) * length, tip[1] + math.sin(a) * length * 0.7)
                        mid = ((tip[0] + end[0]) / 2, (tip[1] + end[1]) / 2)
                        nxp = ((end[1] - tip[1]) * 0.14, -(end[0] - tip[0]) * 0.14)
                        tone = leaf if k % 2 else mix(leaf, (255, 255, 255), 0.12)
                        pygame.draw.polygon(land, tone, [tip, (mid[0] + nxp[0], mid[1] + nxp[1]), end,
                                                         (mid[0] - nxp[0], mid[1] - nxp[1])])
                y -= step
        if depth < 2:
            _veil(land, haze, 46 - 16 * depth)
            beam = pygame.Surface((w, h), pygame.SRCALPHA)
            for _ in range(2):                                         # shafts of light between the rows
                x = rng.uniform(0.2, 1.0) * w
                pygame.draw.polygon(beam, (*mix(p.light, (255, 255, 255), 0.4), 22),
                                    [(x, 0), (x + 16 * d, 0), (x - 0.3 * h + 30 * d, h), (x - 0.3 * h, h)])
            land.blit(beam, (0, 0))
    # undergrowth: low ferny clumps along the foot of the grove
    under = col(shade(LEAF, 0.6))
    for _ in range(int(w / (4 * d))):
        x, r = rng.uniform(0, w), rng.uniform(4, 9) * d
        pygame.draw.ellipse(land, mix(under, haze, rng.uniform(0, 0.2)), (x - r, h * 0.84 - r * 0.5, 2 * r, r + h))
    return Vista()


def waterfall(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """Two cliffs and the fall between them: a long white drop into a misty pool, a stream running out."""
    w, h = land.get_size()
    col = _tinted(p)
    rock, dark, lit = col(ROCK), col(shade(ROCK, 0.62)), col(mix(ROCK, p.light, 0.35))
    fall_l, fall_r, lip, pool = w * 0.44, w * 0.53, h * 0.16, h * 0.62

    for side, x0, inner, top in ((1, 0.0, fall_l, h * 0.2), (-1, float(w), fall_r, h * 0.27)):
        edge = [(x0 + (inner - x0) * k / 10, top + rng.uniform(-1, 1) * 4 * d + (k % 3) * 1.5 * d)
                for k in range(11)]
        face = [(inner - side * (1 + k * 0.9) * d + side * rng.uniform(0, 2) * d, top + (h - top) * k / 8)
                for k in range(1, 9)]
        outline = [(x0, h), *edge, *face]
        pygame.draw.polygon(land, rock, outline)
        for k in range(1, 6):                                  # the face darkens downwards
            shadow = pygame.Surface((w, h), pygame.SRCALPHA)
            pygame.draw.polygon(shadow, (*dark, 30), [(x0, h), (x0, top + (h - top) * k / 6),
                                                      (inner, top + (h - top) * k / 6), *face[k:]])
            land.blit(shadow, (0, 0))
        for _ in range(9):                                     # boulders and blocks standing out of the face
            bx = x0 + (inner - x0) * rng.uniform(0.05, 0.9)
            by = top + (h - top) * rng.uniform(0.1, 0.85)
            rw, rh = rng.uniform(10, 26) * d, rng.uniform(6, 14) * d
            pygame.draw.ellipse(land, dark, (bx - rw / 2 + d, by - rh / 2 + d, rw, rh))
            pygame.draw.ellipse(land, rock, (bx - rw / 2, by - rh / 2, rw, rh))
            pygame.draw.arc(land, lit, (bx - rw / 2, by - rh / 2, rw, rh), 0.4, 2.7, max(1, d))
        for _ in range(4):                                     # cracks running down
            cx = x0 + (inner - x0) * rng.uniform(0.2, 0.9)
            pts = [(cx, top + 3 * d)]
            for _k in range(5):
                pts.append((pts[-1][0] + rng.uniform(-3, 3) * d, pts[-1][1] + rng.uniform(6, 12) * d))
            pygame.draw.lines(land, dark, False, pts, max(1, d))
        for _ in range(3):                                     # vines hanging over the edge
            vx = x0 + (inner - x0) * rng.uniform(0.3, 0.95)
            vy = top + 2 * d
            length = rng.uniform(10, 24) * d
            pygame.draw.lines(land, col(MOSS), False, [(vx + math.sin(k) * d, vy + k * length / 6) for k in range(7)],
                              max(1, d))
        pygame.draw.lines(land, lit, False, edge, max(1, d))
        _snow_on(land, p, edge[0], edge[-1], d)
        for k in range(4):                                     # pines on the top
            x = x0 + (inner - x0) * (0.12 + 0.22 * k) + rng.uniform(-3, 3) * d
            _pine(land, x, top + d, rng.uniform(14, 22) * d, col(shade(LEAF, 0.7)), -0.12 * side)
    # a pavilion on the right-hand cliff, looking at the fall
    px, py = w * 0.82, h * 0.27
    red, gold = col((170, 50, 40)), col((214, 168, 64))
    pygame.draw.rect(land, col(WALL), (px - 10 * d, py - 2 * d, 20 * d, 3 * d))
    for k in (-1, 1):
        _line(land, red, (px + k * 7 * d, py - 2 * d), (px + k * 7 * d, py - 12 * d), 1.6 * d)
    _eaves(land, px, py - 12 * d, 9 * d, 4 * d, col((52, 60, 66)), gold, d)
    # the fall: a sheet of water, streaked, foaming at the lip
    fall = pygame.Rect(round(fall_l), round(lip), round(fall_r - fall_l), round(pool - lip))
    water, foam = col(mix(WATER, p.light, 0.25)), col(FOAM)
    pygame.draw.rect(land, water, fall)
    for _ in range(int(fall.w / d)):
        x = rng.uniform(fall.left, fall.right)
        _line(land, mix(water, foam, rng.uniform(0.3, 0.9)), (x, fall.top), (x, fall.bottom), d * 0.6)
    pygame.draw.ellipse(land, foam, (fall.left - 2 * d, fall.top - 2 * d, fall.w + 4 * d, 4 * d))
    # the pool, and the stream running out of it towards us between the cliffs' feet
    basin = pygame.Rect(round(w * 0.33), round(pool - h * 0.03), round(w * 0.36), round(h * 0.1))
    stream = [(basin.centerx - basin.w * 0.35, basin.centery), (basin.centerx + basin.w * 0.35, basin.centery),
              (w * 0.66, h), (w * 0.34, h)]
    pond = col(mix(WATER, p.top, 0.35))
    pygame.draw.polygon(land, pond, stream)
    pygame.draw.ellipse(land, pond, basin)
    for _ in range(int(h / (3 * d))):
        y = rng.uniform(basin.centery, h)
        t = (y - basin.centery) / (h - basin.centery)
        half = basin.w * 0.35 + (w * 0.16 - basin.w * 0.35) * t
        x = basin.centerx + rng.uniform(-1, 1) * half * 0.8
        _line(land, mix(pond, foam, 0.4), (x - 3 * d, y), (x + 3 * d, y), d * 0.6)
    for k in range(10):                                        # stones along the banks
        t = k / 9
        for sgn in (-1, 1):
            x = basin.centerx + sgn * (basin.w * 0.35 + (w * 0.16 - basin.w * 0.35) * t) + rng.uniform(-3, 3) * d
            y = basin.centery + (h - basin.centery) * t
            r = (2 + 4 * t) * d
            pygame.draw.ellipse(land, dark, (x - r, y - r * 0.6, 2 * r, 1.2 * r))
            pygame.draw.ellipse(land, rock, (x - r, y - r * 0.7, 2 * r * 0.9, r))
    mist = pygame.Surface((w, h), pygame.SRCALPHA)
    for _ in range(16):
        rx, ry = rng.uniform(8, 20) * d, rng.uniform(4, 8) * d
        cx, cy = (fall_l + fall_r) / 2 + rng.uniform(-1, 1) * 24 * d, pool + rng.uniform(-8, 3) * d
        pygame.draw.ellipse(mist, (*foam, 64), (cx - rx, cy - ry, 2 * rx, 2 * ry))
    land.blit(mist, (0, 0))
    return Vista(falls=(fall,), water=(basin.inflate(-basin.w // 4, -basin.h // 3),))


def rice_terraces(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A round hill of flooded rice terraces mirroring the sky, a farmhouse and a lone tree."""
    w, h = land.get_size()
    col = _tinted(p)
    earth, bund = col(EARTH), col(shade(MOSS, 0.85))
    sky_top, sky_low = col(mix(p.top, WATER, 0.25)), col(mix(p.bottom, WATER, 0.2))
    rice = col((126, 176, 70))
    bands = 13
    peak = rng.uniform(0.55, 0.75) * w
    phase = rng.uniform(0, math.tau)

    def contour(k: int, x: float) -> float:
        """The edge of terrace ``k``: rings round a hill whose crown stands at ``peak``."""
        spread = (x - peak) / w
        base = h * (0.3 + 0.058 * k)
        return base + spread * spread * h * (0.5 - 0.02 * k) + math.sin(x / w * 9 + phase + k * 0.7) * h * 0.012

    water = []
    xs = [w * i / 80 for i in range(81)]
    for k in range(bands):
        upper = [(x, contour(k, x)) for x in xs]
        lower = [(x, contour(k + 1, x)) for x in reversed(xs)]
        pygame.draw.polygon(land, earth, upper + lower)
        flooded = k % 4 not in (1, 2)
        fill = mix(sky_top, sky_low, min(1.0, k / bands * 1.3)) if flooded else rice
        pygame.draw.polygon(land, fill, [(x, y + 1.8 * d) for x, y in upper] + lower)
        if flooded:
            light = mix(fill, mix(p.light, (255, 255, 255), 0.4), 0.5)
            for _ in range(14):
                x = rng.uniform(0, w)
                y = contour(k, x) + rng.uniform(0.4, 0.85) * (contour(k + 1, x) - contour(k, x))
                _line(land, light, (x - 4 * d, y), (x + 4 * d, y), d * 0.5)
            top = min(y for _, y in upper)
            water.append(pygame.Rect(0, round(top + 2 * d), w, max(1, round(h * 0.04))))
        else:
            for x in xs[::2]:                                  # rows of young rice
                y0, y1 = contour(k, x) + 2 * d, contour(k + 1, x)
                for j in range(3):
                    y = y0 + (y1 - y0) * (j + 0.5) / 3
                    _line(land, shade(rice, 0.72), (x, y), (x, y - 1.6 * d), d * 0.6)
        pygame.draw.lines(land, bund, False, upper, max(1, round(1.4 * d)))
        pygame.draw.lines(land, shade(earth, 0.8), False, [(x, y + 1.8 * d) for x, y in upper], max(1, d // 2))
    # a farmhouse on the crown of the hill
    hx = peak + rng.uniform(-0.1, 0.1) * w
    hy = contour(1, hx) + d
    wall_c, roof_c = col((214, 200, 170)), col(THATCH)
    pygame.draw.rect(land, wall_c, (hx - 11 * d, hy - 10 * d, 22 * d, 10 * d))
    pygame.draw.rect(land, col(TIMBER), (hx - 2 * d, hy - 7 * d, 4 * d, 7 * d))
    for k in (-1, 1):
        pygame.draw.rect(land, (240, 190, 110) if p.stars else col(TIMBER),
                         (hx + k * 7 * d - 1.5 * d, hy - 8 * d, 3 * d, 2.5 * d))
    pygame.draw.polygon(land, roof_c, [(hx - 15 * d, hy - 9 * d), (hx - 7 * d, hy - 18 * d),
                                       (hx + 7 * d, hy - 18 * d), (hx + 15 * d, hy - 9 * d)])
    for k in range(6):
        x = hx - 12 * d + k * 5 * d
        _line(land, shade(roof_c, 0.8), (x, hy - 9 * d), (x + (hx - x) * 0.25, hy - 17 * d), d * 0.5)
    _line(land, shade(roof_c, 0.65), (hx - 7 * d, hy - 18 * d), (hx + 7 * d, hy - 18 * d), d)
    _snow_on(land, p, (hx - 7 * d, hy - 18.5 * d), (hx + 7 * d, hy - 18.5 * d), d)
    # a lone tree on a terrace edge
    tx = peak - w * rng.uniform(0.3, 0.4)
    ty = contour(5, tx) + d
    _line(land, col(TIMBER), (tx, ty), (tx + 2 * d, ty - 18 * d), 1.6 * d)
    for k in range(7):
        r = rng.uniform(5, 8) * d
        pygame.draw.circle(land, col(shade(LEAF, 0.85 + 0.05 * k)),
                           (tx + 2 * d + rng.uniform(-8, 8) * d, ty - 20 * d + rng.uniform(-5, 4) * d), r)
    return Vista(water=tuple(water[:5]))


def river(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A broad river: willows and a pagoda on the far bank, a junk under sail and a ferry boat."""
    w, h = land.get_size()
    col = _tinted(p)
    bank_y = h * 0.46
    far = col(mix(p.far, MOSS, 0.45))
    pts = [(0, bank_y)] + [(w * k / 20, bank_y - h * 0.03 - math.sin(k * 0.9 + rng.random()) * h * 0.012)
                           for k in range(21)] + [(w, bank_y)]
    pygame.draw.polygon(land, far, pts)
    _pagoda(land, w * rng.uniform(0.62, 0.72), bank_y - h * 0.02, 6 * d, 7, col, d)
    for k in range(6):
        x = w * (0.04 + 0.17 * k) + rng.uniform(-5, 5) * d
        _willow(land, x, bank_y - h * 0.01, rng.uniform(22, 30) * d, col(TIMBER), col(LEAF), rng, d)
    river_rect = pygame.Rect(0, round(bank_y), w, h - round(bank_y))
    _water(land, river_rect, p, col, rng, d)
    hull, sail = col((92, 58, 38)), col((198, 120, 70))
    # a junk under a ribbed sail
    jx, jy = w * 0.3, bank_y + h * 0.17
    pygame.draw.polygon(land, hull, [(jx - 26 * d, jy - 7 * d), (jx - 18 * d, jy - 5 * d), (jx + 22 * d, jy - 6 * d),
                                     (jx + 30 * d, jy - 9 * d), (jx + 20 * d, jy), (jx - 18 * d, jy)])
    _line(land, shade(hull, 1.3), (jx - 18 * d, jy - 4 * d), (jx + 21 * d, jy - 4 * d), d * 0.7)
    pygame.draw.rect(land, shade(hull, 1.2), (jx - 12 * d, jy - 11 * d, 16 * d, 5 * d))
    pygame.draw.polygon(land, shade(hull, 0.9), [(jx - 14 * d, jy - 11 * d), (jx + 6 * d, jy - 11 * d),
                                                 (jx + 3 * d, jy - 14 * d), (jx - 11 * d, jy - 14 * d)])
    for mast, tall, wide in ((jx + 2 * d, 46 * d, 20 * d), (jx + 20 * d, 30 * d, 13 * d)):
        _line(land, hull, (mast, jy - 6 * d), (mast, jy - tall), 1.2 * d)
        sail_pts = [(mast + d, jy - tall + d), (mast + wide * 0.8, jy - tall + 4 * d),
                    (mast + wide, jy - 14 * d), (mast + d, jy - 14 * d)]
        pygame.draw.polygon(land, sail, sail_pts)
        for k in range(1, 6):                                   # the battens
            t = k / 6
            a = (mast + d, jy - tall + d + (tall - 15 * d) * t)
            b = (mast + wide * 0.8 + wide * 0.2 * t, jy - tall + 4 * d + (tall - 18 * d) * t)
            _line(land, shade(sail, 0.6), a, b, d * 0.6)
    _reflect(land, jy, pygame.Rect(round(jx - 28 * d), round(jy), round(60 * d), round(24 * d)), 45)
    # a small ferry boat with a curved awning
    fx, fy = w * 0.76, bank_y + h * 0.3
    pygame.draw.polygon(land, hull, [(fx - 18 * d, fy - 5 * d), (fx + 18 * d, fy - 5 * d), (fx + 12 * d, fy),
                                     (fx - 12 * d, fy)])
    pygame.draw.ellipse(land, col(THATCH), (fx - 9 * d, fy - 14 * d, 18 * d, 14 * d))
    pygame.draw.rect(land, hull, (fx - 10 * d, fy - 7 * d, 20 * d, 2 * d))
    _line(land, col(TIMBER), (fx + 14 * d, fy - 5 * d), (fx + 26 * d, fy - 26 * d), d * 0.8)   # the pole
    # reeds in clumps along the near shore
    for cx in (w * 0.06, w * 0.48, w * 0.94):
        for _ in range(26):
            x = cx + rng.uniform(-14, 14) * d
            height = rng.uniform(8, 18) * d
            base = h - rng.uniform(0, 6) * d
            tip = (x + rng.uniform(-4, 4) * d, base - height)
            _line(land, col(shade(MOSS, rng.uniform(0.7, 1.0))), (x, base), tip, d * 0.7)
            if rng.random() < 0.25:
                pygame.draw.ellipse(land, col(EARTH), (tip[0] - d, tip[1], 2 * d, 4 * d))
    return Vista(water=(river_rect.inflate(0, -river_rect.h // 5),))


def _pagoda(surface: pygame.Surface, x: float, ground: float, half: float, storeys: int, col, d: int) -> float:
    """A pagoda: storeys narrowing upwards, each under its own sweeping eaves; returns its top."""
    body, roof, gold = col((150, 62, 50)), col((46, 56, 62)), col((210, 164, 66))
    y = ground
    for _ in range(storeys):
        height = half * 0.9
        pygame.draw.rect(surface, body, (x - half * 0.55, y - height, half * 1.1, height))
        y -= height
        _eaves(surface, x, y, half, half * 0.32, roof, gold, d)
        y -= half * 0.35
        half *= 0.88
    _line(surface, gold, (x, y), (x, y - half * 1.6), d)
    for k in range(3):
        pygame.draw.circle(surface, gold, (x, y - half * (0.5 + 0.35 * k)), max(1, round(d * (1.2 - 0.25 * k))))
    return y - half * 1.6


def city_wall(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A crenellated wall snaking over the hills with watchtowers, and a great gate tower before it."""
    w, h = land.get_size()
    col = _tinted(p)
    wall, face, dark = col(WALL), col(shade(WALL, 1.12)), col(shade(WALL, 0.7))
    roof, gold, red = col((40, 52, 58)), col((214, 168, 64)), col((168, 44, 36))
    phase = rng.uniform(0, math.tau)

    def crest(x: float) -> float:
        return h * 0.4 + math.sin(x / w * 5.5 + phase) * h * 0.06 + math.sin(x / w * 13 + 2 * phase) * h * 0.015

    xs = [w * k / 96 for k in range(97)]
    thick = 7 * d
    pygame.draw.polygon(land, wall, [(x, crest(x)) for x in xs] + [(x, crest(x) + thick) for x in reversed(xs)])
    pygame.draw.lines(land, face, False, [(x, crest(x) + thick) for x in xs], max(1, d))
    pygame.draw.lines(land, dark, False, [(x, crest(x) + thick * 0.4) for x in xs], max(1, d // 2))
    for k, x in enumerate(xs[:-1]):                             # merlons along the top
        if k % 2 == 0:
            y = crest(x)
            pygame.draw.rect(land, wall, (x, y - 2.5 * d, w / 96 + 1, 2.5 * d))
            _snow_on(land, p, (x, y - 2.5 * d), (x + w / 96, y - 2.5 * d), d)
    for k in range(4):                                          # watchtowers
        x = w * (0.08 + 0.28 * k) + rng.uniform(-4, 4) * d
        y = crest(x)
        pygame.draw.rect(land, wall, (x - 7 * d, y - 13 * d, 14 * d, 13 * d + thick))
        pygame.draw.rect(land, dark, (x - 1.5 * d, y - 10 * d, 3 * d, 4 * d))
        _eaves(land, x, y - 13 * d, 7 * d, 2.6 * d, roof, gold, d)
        if p.stars:
            pygame.draw.rect(land, (240, 180, 100), (x - d, y - 9.5 * d, 2 * d, 2.5 * d))
    _veil(land, mix(p.bottom, p.top, 0.4), 40)
    _ground(land, h * 0.66, col(shade(MOSS, 0.8)), rng, d, col(shade(LEAF, 0.6)))
    # the gate tower: a battered base with an arched gate, a hall of red columns on top
    gx, base = w * 0.5, h * 0.78
    stone = col(BRICK)
    half, base_h = w * 0.2, h * 0.24
    top = base - base_h
    pygame.draw.polygon(land, stone, [(gx - half, h), (gx - half * 0.92, top), (gx + half * 0.92, top), (gx + half, h)])
    for k in range(1, 12):                                       # courses of masonry
        y = top + k * base_h / 8
        if y >= h:
            break
        _line(land, shade(stone, 0.82), (gx - half, y), (gx + half, y), d * 0.6)
        for j in range(12):
            x = gx - half + (j + 0.5 * (k % 2)) * 2 * half / 12
            _line(land, shade(stone, 0.82), (x, y - base_h / 8), (x, y), d * 0.5)
    arch = pygame.Rect(round(gx - 10 * d), round(base - 26 * d), round(20 * d), round(60 * d))
    pygame.draw.circle(land, col((30, 24, 24)), arch.midtop, arch.w / 2, draw_top_left=True, draw_top_right=True)
    pygame.draw.rect(land, col((30, 24, 24)), (arch.x, arch.y, arch.w, arch.h))
    pygame.draw.arc(land, shade(stone, 1.25), (arch.x - 2 * d, arch.y - arch.w / 2 - 2 * d, arch.w + 4 * d,
                                               arch.w + 4 * d), 0, math.pi, max(1, d + d // 2))
    if p.stars:                                                 # lamplight from the street through the gate
        pygame.draw.rect(land, (112, 74, 44), (arch.x + 2 * d, arch.y + 14 * d, arch.w - 4 * d, arch.h))
        pygame.draw.rect(land, (150, 100, 56), (arch.x + 4 * d, arch.y + 22 * d, arch.w - 8 * d, arch.h))
    for j in range(16):                                         # crenellations on the gate wall
        x = gx - half * 0.92 + j * 2 * half * 0.92 / 16
        pygame.draw.rect(land, stone, (x, top - 3 * d, half * 0.92 / 16, 3 * d))
    hall_half, hall_h = half * 0.64, h * 0.1
    hall_top = top - 3 * d - hall_h
    pygame.draw.rect(land, shade(red, 0.7), (gx - hall_half, hall_top, 2 * hall_half, hall_h))
    for k in range(7):
        x = gx - hall_half + (k + 0.5) * 2 * hall_half / 7
        pygame.draw.rect(land, red, (x - 1.3 * d, hall_top, 2.6 * d, hall_h))
        if k < 6:
            door = pygame.Rect(round(x + 2.5 * d), round(hall_top + hall_h * 0.3), round(2 * hall_half / 7 - 5 * d),
                               round(hall_h * 0.6))
            pygame.draw.rect(land, (250, 196, 110) if p.stars and k % 2 else shade(red, 0.5), door)
    pygame.draw.rect(land, gold, (gx - hall_half, hall_top, 2 * hall_half, d))
    _eaves(land, gx, hall_top, hall_half * 1.15, h * 0.045, roof, gold, d)
    upper = hall_top - h * 0.07
    pygame.draw.rect(land, shade(red, 0.8), (gx - hall_half * 0.6, upper, hall_half * 1.2, h * 0.025))
    _eaves(land, gx, upper, hall_half * 0.78, h * 0.04, roof, gold, d)
    for k in (-1, 1):                                           # banners on poles
        x = gx + k * half * 0.84
        _line(land, col(TIMBER), (x, top - 3 * d), (x, top - 32 * d), d)
        pygame.draw.polygon(land, red, [(x, top - 32 * d), (x + k * 10 * d, top - 29 * d),
                                        (x + k * 8 * d, top - 23 * d), (x, top - 22 * d)])
        pygame.draw.circle(land, gold, (x, top - 33 * d), d)
    return Vista()


def lake_pavilion(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A lake garden: a moon bridge, a zigzag walk out to a six-sided pavilion, willows and lotus."""
    w, h = land.get_size()
    col = _tinted(p)
    shore = h * 0.47
    far = col(mix(p.far, MOSS, 0.45))
    pygame.draw.polygon(land, far, [(0, shore)] + [(w * k / 16, shore - h * (0.03 + 0.015 * math.sin(k * 1.7)))
                                                   for k in range(17)] + [(w, shore)])
    stone, red, gold, roof = col(WALL), col((176, 48, 40)), col((214, 168, 64)), col((44, 56, 60))
    for k in range(4):
        x = w * (0.32 + 0.2 * k) + rng.uniform(-6, 6) * d
        _willow(land, x, shore, rng.uniform(22, 30) * d, col(TIMBER), col(shade(LEAF, 1.1)), rng, d)
    # a moon bridge: a high round arch whose reflection closes the circle
    bx, r = w * 0.16, 20 * d
    pygame.draw.circle(land, stone, (bx, shore), r + 5 * d, draw_top_right=True, draw_top_left=True)
    pygame.draw.circle(land, col(mix(p.top, WATER, 0.4)), (bx, shore), r, draw_top_right=True, draw_top_left=True)
    for k in range(11):                                         # the railing posts along its back
        a = math.pi * k / 10
        x, y = bx - math.cos(a) * (r + 5 * d), shore - math.sin(a) * (r + 5 * d)
        _line(land, stone, (x, y), (x, y - 3 * d), d)
    _snow_on(land, p, (bx - 9 * d, shore - r - 5.5 * d), (bx + 9 * d, shore - r - 5.5 * d), d)
    lake = pygame.Rect(0, round(shore), w, h - round(shore))
    _water(land, lake, p, col, rng, d)
    # the six-sided pavilion on its stone island
    px, py, u = w * 0.7, shore + h * 0.14, 1.5 * d
    island = [(px - 18 * u, py), (px + 18 * u, py), (px + 15 * u, py + 5 * u), (px - 15 * u, py + 5 * u)]
    pygame.draw.polygon(land, stone, island)
    _line(land, shade(stone, 1.2), island[0], island[1], d)
    pygame.draw.rect(land, shade(red, 0.55), (px - 11 * u, py - 16 * u, 22 * u, 16 * u))
    for x in (-12, -4, 4, 12):
        pygame.draw.rect(land, red, (px + x * u - u, py - 17 * u, 2 * u, 17 * u))
    _line(land, red, (px - 13 * u, py - 5 * u), (px + 13 * u, py - 5 * u), u)          # the railing
    for x in range(-12, 13, 3):
        _line(land, red, (px + x * u, py - 5 * u), (px + x * u, py), d * 0.6)
    pts = [(px - 22 * u, py - 15 * u), (px - 15 * u, py - 18 * u), (px, py - 32 * u), (px + 15 * u, py - 18 * u),
           (px + 22 * u, py - 15 * u), (px, py - 18 * u)]
    pygame.draw.polygon(land, roof, pts)
    for k in range(1, 5):
        x = px - 15 * u + k * 6 * u
        _line(land, shade(roof, 0.7), (px, py - 31 * u), (x, py - 18 * u), d * 0.5)
    pygame.draw.lines(land, gold, False, pts[:5], max(1, d))
    _line(land, gold, (px, py - 32 * u), (px, py - 38 * u), d)
    pygame.draw.circle(land, gold, (px, py - 38 * u), 1.5 * u)
    if p.stars:
        pygame.draw.ellipse(land, (236, 84, 60), (px - 2 * u, py - 15 * u, 4 * u, 5 * u))        # a lantern
    _reflect(land, py + 5 * u, pygame.Rect(round(px - 24 * u), round(py + 5 * u), round(48 * u), round(30 * u)), 60)
    # the zigzag walk from the near shore out to the pavilion
    walk = [(w * 0.3, h), (w * 0.38, py + 30 * u), (w * 0.5, py + 38 * u), (w * 0.56, py + 14 * u),
            (px - 15 * u, py + 3 * u)]
    for a, b in zip(walk, walk[1:], strict=False):
        _line(land, col(shade(TIMBER, 0.7)), (a[0], a[1] + 1.5 * d), (b[0], b[1] + 1.5 * d), 3 * d)
        _line(land, col(TIMBER), a, b, 3 * d)
        for k in range(5):
            t = k / 4
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            _line(land, red, (x, y), (x, y - 4 * d), d * 0.8)
        _line(land, red, (a[0], a[1] - 4 * d), (b[0], b[1] - 4 * d), d * 0.7)
    # lotus leaves and flowers near the front
    for _ in range(26):
        x, y = rng.uniform(0, w), rng.uniform(lake.top + lake.h * 0.45, h)
        r = rng.uniform(2.5, 5) * d * (0.6 + (y - lake.top) / lake.h)
        pygame.draw.ellipse(land, col(shade(MOSS, 1.15)), (x - r, y - r * 0.35, 2 * r, r * 0.7))
        _line(land, col(shade(MOSS, 0.8)), (x, y), (x + r * 0.8, y - r * 0.1), d * 0.5)
        if rng.random() < 0.35:
            pygame.draw.polygon(land, col((236, 150, 176)), [(x - 2 * d, y - r * 0.3), (x - d, y - r * 0.3 - 4 * d),
                                                             (x, y - r * 0.3 - 2 * d), (x + d, y - r * 0.3 - 4 * d),
                                                             (x + 2 * d, y - r * 0.3)])
    # a willow leaning in from the left foreground
    _willow(land, w * 0.02, h, 70 * d, col(shade(TIMBER, 0.9)), col(LEAF), rng, d)
    return Vista(water=(lake.inflate(0, -lake.h // 4),))


VISTAS: dict[str, Painter] = {
    "great-temple": great_temple,
    "bamboo": bamboo,
    "waterfall": waterfall,
    "rice-terraces": rice_terraces,
    "river": river,
    "city-wall": city_wall,
    "lake-pavilion": lake_pavilion,
}
