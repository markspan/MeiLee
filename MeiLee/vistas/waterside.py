"""By the water: the waterfall, the river and the lake pavilion."""

from __future__ import annotations

import math
import random

import pygame

from ..palette import Palette, mix, shade
from .craft import (
    EARTH,
    FOAM,
    LEAF,
    MOSS,
    ROCK,
    THATCH,
    TIMBER,
    WALL,
    WATER,
    Vista,
    draw_eaves,
    draw_line,
    draw_pagoda,
    draw_pine,
    draw_willow,
    lay_water,
    reflect,
    snow_on,
    tinted,
)


def waterfall(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """Two cliffs and the fall between them: a long white drop into a misty pool, a stream running out."""
    w, h = land.get_size()
    col = tinted(p)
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
        snow_on(land, p, edge[0], edge[-1], d)
        for k in range(4):                                     # pines on the top
            x = x0 + (inner - x0) * (0.12 + 0.22 * k) + rng.uniform(-3, 3) * d
            draw_pine(land, x, top + d, rng.uniform(14, 22) * d, col(shade(LEAF, 0.7)), -0.12 * side)
    # a pavilion on the right-hand cliff, looking at the fall
    px, py = w * 0.82, h * 0.27
    red, gold = col((170, 50, 40)), col((214, 168, 64))
    pygame.draw.rect(land, col(WALL), (px - 10 * d, py - 2 * d, 20 * d, 3 * d))
    for k in (-1, 1):
        draw_line(land, red, (px + k * 7 * d, py - 2 * d), (px + k * 7 * d, py - 12 * d), 1.6 * d)
    draw_eaves(land, px, py - 12 * d, 9 * d, 4 * d, col((52, 60, 66)), gold, d)
    # the fall: a sheet of water, streaked, foaming at the lip
    fall = pygame.Rect(round(fall_l), round(lip), round(fall_r - fall_l), round(pool - lip))
    water, foam = col(mix(WATER, p.light, 0.25)), col(FOAM)
    pygame.draw.rect(land, water, fall)
    for _ in range(int(fall.w / d)):
        x = rng.uniform(fall.left, fall.right)
        draw_line(land, mix(water, foam, rng.uniform(0.3, 0.9)), (x, fall.top), (x, fall.bottom), d * 0.6)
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
        draw_line(land, mix(pond, foam, 0.4), (x - 3 * d, y), (x + 3 * d, y), d * 0.6)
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


def river(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A broad river: willows and a pagoda on the far bank, a junk under sail and a ferry boat."""
    w, h = land.get_size()
    col = tinted(p)
    bank_y = h * 0.46
    far = col(mix(p.far, MOSS, 0.45))
    pts = [(0, bank_y)] + [(w * k / 20, bank_y - h * 0.03 - math.sin(k * 0.9 + rng.random()) * h * 0.012)
                           for k in range(21)] + [(w, bank_y)]
    pygame.draw.polygon(land, far, pts)
    draw_pagoda(land, w * rng.uniform(0.62, 0.72), bank_y - h * 0.02, 6 * d, 7, col, d)
    for k in range(6):
        x = w * (0.04 + 0.17 * k) + rng.uniform(-5, 5) * d
        draw_willow(land, x, bank_y - h * 0.01, rng.uniform(22, 30) * d, col(TIMBER), col(LEAF), rng, d)
    river_rect = pygame.Rect(0, round(bank_y), w, h - round(bank_y))
    lay_water(land, river_rect, p, col, rng, d)
    hull, sail = col((92, 58, 38)), col((198, 120, 70))
    # a junk under a ribbed sail
    jx, jy = w * 0.3, bank_y + h * 0.17
    pygame.draw.polygon(land, hull, [(jx - 26 * d, jy - 7 * d), (jx - 18 * d, jy - 5 * d), (jx + 22 * d, jy - 6 * d),
                                     (jx + 30 * d, jy - 9 * d), (jx + 20 * d, jy), (jx - 18 * d, jy)])
    draw_line(land, shade(hull, 1.3), (jx - 18 * d, jy - 4 * d), (jx + 21 * d, jy - 4 * d), d * 0.7)
    pygame.draw.rect(land, shade(hull, 1.2), (jx - 12 * d, jy - 11 * d, 16 * d, 5 * d))
    pygame.draw.polygon(land, shade(hull, 0.9), [(jx - 14 * d, jy - 11 * d), (jx + 6 * d, jy - 11 * d),
                                                 (jx + 3 * d, jy - 14 * d), (jx - 11 * d, jy - 14 * d)])
    for mast, tall, wide in ((jx + 2 * d, 46 * d, 20 * d), (jx + 20 * d, 30 * d, 13 * d)):
        draw_line(land, hull, (mast, jy - 6 * d), (mast, jy - tall), 1.2 * d)
        sail_pts = [(mast + d, jy - tall + d), (mast + wide * 0.8, jy - tall + 4 * d),
                    (mast + wide, jy - 14 * d), (mast + d, jy - 14 * d)]
        pygame.draw.polygon(land, sail, sail_pts)
        for k in range(1, 6):                                   # the battens
            t = k / 6
            a = (mast + d, jy - tall + d + (tall - 15 * d) * t)
            b = (mast + wide * 0.8 + wide * 0.2 * t, jy - tall + 4 * d + (tall - 18 * d) * t)
            draw_line(land, shade(sail, 0.6), a, b, d * 0.6)
    reflect(land, jy, pygame.Rect(round(jx - 28 * d), round(jy), round(60 * d), round(24 * d)), 45)
    # a small ferry boat with a curved awning
    fx, fy = w * 0.76, bank_y + h * 0.3
    pygame.draw.polygon(land, hull, [(fx - 18 * d, fy - 5 * d), (fx + 18 * d, fy - 5 * d), (fx + 12 * d, fy),
                                     (fx - 12 * d, fy)])
    pygame.draw.ellipse(land, col(THATCH), (fx - 9 * d, fy - 14 * d, 18 * d, 14 * d))
    pygame.draw.rect(land, hull, (fx - 10 * d, fy - 7 * d, 20 * d, 2 * d))
    draw_line(land, col(TIMBER), (fx + 14 * d, fy - 5 * d), (fx + 26 * d, fy - 26 * d), d * 0.8)   # the pole
    # reeds in clumps along the near shore
    for cx in (w * 0.06, w * 0.48, w * 0.94):
        for _ in range(26):
            x = cx + rng.uniform(-14, 14) * d
            height = rng.uniform(8, 18) * d
            base = h - rng.uniform(0, 6) * d
            tip = (x + rng.uniform(-4, 4) * d, base - height)
            draw_line(land, col(shade(MOSS, rng.uniform(0.7, 1.0))), (x, base), tip, d * 0.7)
            if rng.random() < 0.25:
                pygame.draw.ellipse(land, col(EARTH), (tip[0] - d, tip[1], 2 * d, 4 * d))
    return Vista(water=(river_rect.inflate(0, -river_rect.h // 5),))


def lake_pavilion(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A lake garden: a moon bridge, a zigzag walk out to a six-sided pavilion, willows and lotus."""
    w, h = land.get_size()
    col = tinted(p)
    shore = h * 0.47
    far = col(mix(p.far, MOSS, 0.45))
    pygame.draw.polygon(land, far, [(0, shore)] + [(w * k / 16, shore - h * (0.03 + 0.015 * math.sin(k * 1.7)))
                                                   for k in range(17)] + [(w, shore)])
    stone, red, gold, roof = col(WALL), col((176, 48, 40)), col((214, 168, 64)), col((44, 56, 60))
    for k in range(4):
        x = w * (0.32 + 0.2 * k) + rng.uniform(-6, 6) * d
        draw_willow(land, x, shore, rng.uniform(22, 30) * d, col(TIMBER), col(shade(LEAF, 1.1)), rng, d)
    # a moon bridge: a high round arch whose reflection closes the circle
    bx, r = w * 0.16, 20 * d
    pygame.draw.circle(land, stone, (bx, shore), r + 5 * d, draw_top_right=True, draw_top_left=True)
    pygame.draw.circle(land, col(mix(p.top, WATER, 0.4)), (bx, shore), r, draw_top_right=True, draw_top_left=True)
    for k in range(11):                                         # the railing posts along its back
        a = math.pi * k / 10
        x, y = bx - math.cos(a) * (r + 5 * d), shore - math.sin(a) * (r + 5 * d)
        draw_line(land, stone, (x, y), (x, y - 3 * d), d)
    snow_on(land, p, (bx - 9 * d, shore - r - 5.5 * d), (bx + 9 * d, shore - r - 5.5 * d), d)
    lake = pygame.Rect(0, round(shore), w, h - round(shore))
    lay_water(land, lake, p, col, rng, d)
    # the six-sided pavilion on its stone island
    px, py, u = w * 0.7, shore + h * 0.14, 1.5 * d
    island = [(px - 18 * u, py), (px + 18 * u, py), (px + 15 * u, py + 5 * u), (px - 15 * u, py + 5 * u)]
    pygame.draw.polygon(land, stone, island)
    draw_line(land, shade(stone, 1.2), island[0], island[1], d)
    pygame.draw.rect(land, shade(red, 0.55), (px - 11 * u, py - 16 * u, 22 * u, 16 * u))
    for x in (-12, -4, 4, 12):
        pygame.draw.rect(land, red, (px + x * u - u, py - 17 * u, 2 * u, 17 * u))
    draw_line(land, red, (px - 13 * u, py - 5 * u), (px + 13 * u, py - 5 * u), u)          # the railing
    for x in range(-12, 13, 3):
        draw_line(land, red, (px + x * u, py - 5 * u), (px + x * u, py), d * 0.6)
    pts = [(px - 22 * u, py - 15 * u), (px - 15 * u, py - 18 * u), (px, py - 32 * u), (px + 15 * u, py - 18 * u),
           (px + 22 * u, py - 15 * u), (px, py - 18 * u)]
    pygame.draw.polygon(land, roof, pts)
    for k in range(1, 5):
        x = px - 15 * u + k * 6 * u
        draw_line(land, shade(roof, 0.7), (px, py - 31 * u), (x, py - 18 * u), d * 0.5)
    pygame.draw.lines(land, gold, False, pts[:5], max(1, d))
    draw_line(land, gold, (px, py - 32 * u), (px, py - 38 * u), d)
    pygame.draw.circle(land, gold, (px, py - 38 * u), 1.5 * u)
    if p.stars:
        pygame.draw.ellipse(land, (236, 84, 60), (px - 2 * u, py - 15 * u, 4 * u, 5 * u))        # a lantern
    reflect(land, py + 5 * u, pygame.Rect(round(px - 24 * u), round(py + 5 * u), round(48 * u), round(30 * u)), 60)
    # the zigzag walk from the near shore out to the pavilion
    walk = [(w * 0.3, h), (w * 0.38, py + 30 * u), (w * 0.5, py + 38 * u), (w * 0.56, py + 14 * u),
            (px - 15 * u, py + 3 * u)]
    for a, b in zip(walk, walk[1:], strict=False):
        draw_line(land, col(shade(TIMBER, 0.7)), (a[0], a[1] + 1.5 * d), (b[0], b[1] + 1.5 * d), 3 * d)
        draw_line(land, col(TIMBER), a, b, 3 * d)
        for k in range(5):
            t = k / 4
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            draw_line(land, red, (x, y), (x, y - 4 * d), d * 0.8)
        draw_line(land, red, (a[0], a[1] - 4 * d), (b[0], b[1] - 4 * d), d * 0.7)
    # lotus leaves and flowers near the front
    for _ in range(26):
        x, y = rng.uniform(0, w), rng.uniform(lake.top + lake.h * 0.45, h)
        r = rng.uniform(2.5, 5) * d * (0.6 + (y - lake.top) / lake.h)
        pygame.draw.ellipse(land, col(shade(MOSS, 1.15)), (x - r, y - r * 0.35, 2 * r, r * 0.7))
        draw_line(land, col(shade(MOSS, 0.8)), (x, y), (x + r * 0.8, y - r * 0.1), d * 0.5)
        if rng.random() < 0.35:
            pygame.draw.polygon(land, col((236, 150, 176)), [(x - 2 * d, y - r * 0.3), (x - d, y - r * 0.3 - 4 * d),
                                                             (x, y - r * 0.3 - 2 * d), (x + d, y - r * 0.3 - 4 * d),
                                                             (x + 2 * d, y - r * 0.3)])
    # a willow leaning in from the left foreground
    draw_willow(land, w * 0.02, h, 70 * d, col(shade(TIMBER, 0.9)), col(LEAF), rng, d)
    return Vista(water=(lake.inflate(0, -lake.h // 4),))
