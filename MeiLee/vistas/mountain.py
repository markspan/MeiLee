"""On the mountain: the great temple, the bamboo grove, the terraces and the city wall."""

from __future__ import annotations

import math
import random

import pygame

from ..palette import Palette, mix, shade
from .craft import (
    BAMBOO,
    BRICK,
    EARTH,
    LEAF,
    MOSS,
    TEMPLE_GOLD,
    TEMPLE_RED,
    TEMPLE_ROOF,
    TEMPLE_STONE,
    THATCH,
    TIMBER,
    WALL,
    WATER,
    Vista,
    draw_eaves,
    draw_line,
    draw_veil,
    lay_ground,
    snow_on,
    tinted,
)


def great_temple(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A large temple close behind the room: terrace and stair, a double-eaved hall, two pagodas."""
    w, h = land.get_size()
    night = p.stars
    col = tinted(p)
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
    draw_eaves(land, cx, hall_top, hall_half * 1.15, h * 0.05, roof, gold, d)
    upper_y = hall_top - h * 0.075
    pygame.draw.rect(land, shade(red, 0.8), (cx - hall_half * 0.62, upper_y, hall_half * 1.24, h * 0.03))
    draw_eaves(land, cx, upper_y, hall_half * 0.8, h * 0.045, roof, gold, d)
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
            draw_eaves(land, px, y, half, h * 0.022, roof, gold, d)
            half *= 0.85
        pygame.draw.line(land, gold, (px, y - h * 0.03), (px, y - h * 0.09), max(1, d))
        for k in range(3):
            pygame.draw.circle(land, gold, (px, y - h * (0.045 + 0.016 * k)), max(1, round(1.3 * d - 0.3 * d * k)))
    return Vista()


def bamboo(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A bamboo grove: three depths of culms with ringed nodes and leaf sprays, shafts of light between."""
    w, h = land.get_size()
    col = tinted(p)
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
            draw_line(land, mix(culm, (255, 255, 255), 0.22), (x - half * 0.35, h), (top[0] - half * 0.3, top[1]),
                  half * 0.5)
            draw_line(land, shade(culm, 0.78), (x + half * 0.55, h), (top[0] + half * 0.5, top[1]), half * 0.35)
            step = rng.uniform(11, 15) * d * (0.8 + 0.2 * depth)
            y = h - rng.uniform(0, step)
            while y > 0:
                nx = x + lean * (h - y)
                draw_line(land, shade(culm, 0.62), (nx - half, y), (nx + half, y), d * 0.9)
                draw_line(land, mix(culm, (255, 255, 255), 0.35), (nx - half, y - d), (nx + half, y - d), d * 0.5)
                if y < h * 0.7 and rng.random() < 0.5:                # a spray of leaves on a twig
                    side = rng.choice((-1, 1))
                    tip = (nx + side * rng.uniform(5, 9) * d, y - rng.uniform(2, 5) * d)
                    draw_line(land, shade(culm, 0.8), (nx, y), tip, d * 0.5)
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
            draw_veil(land, haze, 46 - 16 * depth)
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


def rice_terraces(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A round hill of flooded rice terraces mirroring the sky, a farmhouse and a lone tree."""
    w, h = land.get_size()
    col = tinted(p)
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
                draw_line(land, light, (x - 4 * d, y), (x + 4 * d, y), d * 0.5)
            top = min(y for _, y in upper)
            water.append(pygame.Rect(0, round(top + 2 * d), w, max(1, round(h * 0.04))))
        else:
            for x in xs[::2]:                                  # rows of young rice
                y0, y1 = contour(k, x) + 2 * d, contour(k + 1, x)
                for j in range(3):
                    y = y0 + (y1 - y0) * (j + 0.5) / 3
                    draw_line(land, shade(rice, 0.72), (x, y), (x, y - 1.6 * d), d * 0.6)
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
        draw_line(land, shade(roof_c, 0.8), (x, hy - 9 * d), (x + (hx - x) * 0.25, hy - 17 * d), d * 0.5)
    draw_line(land, shade(roof_c, 0.65), (hx - 7 * d, hy - 18 * d), (hx + 7 * d, hy - 18 * d), d)
    snow_on(land, p, (hx - 7 * d, hy - 18.5 * d), (hx + 7 * d, hy - 18.5 * d), d)
    # a lone tree on a terrace edge
    tx = peak - w * rng.uniform(0.3, 0.4)
    ty = contour(5, tx) + d
    draw_line(land, col(TIMBER), (tx, ty), (tx + 2 * d, ty - 18 * d), 1.6 * d)
    for k in range(7):
        r = rng.uniform(5, 8) * d
        pygame.draw.circle(land, col(shade(LEAF, 0.85 + 0.05 * k)),
                           (tx + 2 * d + rng.uniform(-8, 8) * d, ty - 20 * d + rng.uniform(-5, 4) * d), r)
    return Vista(water=tuple(water[:5]))


def city_wall(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """A crenellated wall snaking over the hills with watchtowers, and a great gate tower before it."""
    w, h = land.get_size()
    col = tinted(p)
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
            snow_on(land, p, (x, y - 2.5 * d), (x + w / 96, y - 2.5 * d), d)
    for k in range(4):                                          # watchtowers
        x = w * (0.08 + 0.28 * k) + rng.uniform(-4, 4) * d
        y = crest(x)
        pygame.draw.rect(land, wall, (x - 7 * d, y - 13 * d, 14 * d, 13 * d + thick))
        pygame.draw.rect(land, dark, (x - 1.5 * d, y - 10 * d, 3 * d, 4 * d))
        draw_eaves(land, x, y - 13 * d, 7 * d, 2.6 * d, roof, gold, d)
        if p.stars:
            pygame.draw.rect(land, (240, 180, 100), (x - d, y - 9.5 * d, 2 * d, 2.5 * d))
    draw_veil(land, mix(p.bottom, p.top, 0.4), 40)
    lay_ground(land, h * 0.66, col(shade(MOSS, 0.8)), rng, d, col(shade(LEAF, 0.6)))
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
        draw_line(land, shade(stone, 0.82), (gx - half, y), (gx + half, y), d * 0.6)
        for j in range(12):
            x = gx - half + (j + 0.5 * (k % 2)) * 2 * half / 12
            draw_line(land, shade(stone, 0.82), (x, y - base_h / 8), (x, y), d * 0.5)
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
    draw_eaves(land, gx, hall_top, hall_half * 1.15, h * 0.045, roof, gold, d)
    upper = hall_top - h * 0.07
    pygame.draw.rect(land, shade(red, 0.8), (gx - hall_half * 0.6, upper, hall_half * 1.2, h * 0.025))
    draw_eaves(land, gx, upper, hall_half * 0.78, h * 0.04, roof, gold, d)
    for k in (-1, 1):                                           # banners on poles
        x = gx + k * half * 0.84
        draw_line(land, col(TIMBER), (x, top - 3 * d), (x, top - 32 * d), d)
        pygame.draw.polygon(land, red, [(x, top - 32 * d), (x + k * 10 * d, top - 29 * d),
                                        (x + k * 8 * d, top - 23 * d), (x, top - 22 * d)])
        pygame.draw.circle(land, gold, (x, top - 33 * d), d)
    return Vista()
