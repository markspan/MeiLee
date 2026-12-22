"""Mei Lee's village by the river, for the ending and (bleak) for the start: houses, people and what moves there.

:func:`paint_village` paints the street over a theme's mountains, with the
Jade Peak and its monastery behind, and returns the :class:`Places` where
things move. :data:`VILLAGERS` are figures like the game's own (rigs, builds
and materials), kept apart so that the game never has to prepare them.
Everything is measured in units of a 320 x 200 picture.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, replace
from functools import partial

import pygame

from .figures import FAR, Character, fist_at, flap, frames, leg
from .level import FIELD_W
from .palette import Colour, Palette, Tint, mix, shade
from .poses import Build, Joints, Rig, add, breathe, run_cycle, walk_cycle
from .raster import Canvas, Material, ramp
from .vistas import (
    LEAF,
    MOSS,
    THATCH,
    TIMBER,
    WALL,
    draw_eaves,
    draw_line,
    draw_pagoda,
    draw_pine,
    draw_veil,
    draw_willow,
    lay_water,
)

STREET = 157.0               # where people stand
BANK = 166.0                 # the top of the river bank
RIVER = 172.0                # the water's edge
WHEEL = (299.0, 164.0, 15.0)  # the mill wheel: centre and radius
DOCK = (92.0, 138.0)         # the landing stage, left and right end
PLASTER, TILES, RICE, BLOSSOM = (232, 220, 196), (70, 78, 92), (222, 184, 78), (248, 176, 196)
LAMP = (255, 204, 120)


def daylight(p: Palette) -> Tint:
    """Colours as the village shows them: fresh by day, dim and blue in the festival night."""
    haze = mix(p.bottom, p.top, 0.4)
    light, share = (0.66, 0.16) if p.stars else (1.06, 0.07)
    return lambda c: mix(shade(c, light), haze, share)


@dataclass(frozen=True, slots=True)
class Places:
    """Where things move in the village (units)."""

    chimneys: tuple[tuple[float, float], ...]
    strings: tuple[tuple[float, float, float, float], ...]       # lantern strings from (x, y) to (x, y)
    beacon: tuple[float, float]                                  # the monastery on the Jade Peak
    blossoms: tuple[tuple[float, float], ...]                    # crowns of the trees that shed petals
    water: pygame.Rect                                           # pixels


def _house(land: pygame.Surface, x: float, base: float, width: float, storeys: int, col: Tint, d: int, lit: bool,
           roof: Colour, doors: Colour) -> float:
    """A white-plastered town house of one or two storeys under a tiled roof; returns the height of its ridge."""
    wall, timber, tiles = col(PLASTER), col(TIMBER), col(roof)
    glow = LAMP if lit else col((118, 96, 70))
    y, half = base, width / 2
    for storey in range(storeys):
        height = 27 if storey == 0 else 19
        top = y - height
        pygame.draw.rect(land, wall, ((x - half) * d, top * d, width * d, height * d))
        pygame.draw.rect(land, shade(wall, 0.82), ((x - half) * d, (y - 5) * d, width * d, 5 * d))
        bays = max(3, round(width / 11))
        for k in range(bays + 1):
            px = x - half + k * width / bays
            draw_line(land, timber, (px * d, top * d), (px * d, y * d), 1.3 * d)
        draw_line(land, timber, ((x - half) * d, (top + 2) * d), ((x + half) * d, (top + 2) * d), 1.4 * d)
        for k in range(bays):
            cx, bay = x - half + (k + 0.5) * width / bays, width / bays
            if storey == 0 and k == bays // 2:                        # the door, with red couplets beside it
                pygame.draw.rect(land, col(doors), ((cx - bay * 0.36) * d, (y - 21) * d, bay * 0.72 * d, 21 * d))
                draw_line(land, shade(col(doors), 0.6), (cx * d, (y - 21) * d), (cx * d, y * d), d * 0.6)
                for side in (-1, 1):
                    pygame.draw.rect(land, (206, 52, 44) if lit else col((196, 44, 38)),
                                     ((cx + side * bay * 0.46 - 0.8) * d, (y - 18) * d, 1.6 * d, 10 * d))
                    pygame.draw.circle(land, col((220, 180, 80)), ((cx + side * 1.1) * d, (y - 10) * d), d * 0.6)
            else:                                                     # a lattice window
                window = pygame.Rect(round((cx - bay * 0.3) * d), round((y - height * 0.72) * d),
                                     round(bay * 0.6 * d), round(height * 0.36 * d))
                pygame.draw.rect(land, glow, window)
                for j in range(1, 4):
                    draw_line(land, timber, (window.x + j * window.w / 4, window.y),
                          (window.x + j * window.w / 4, window.bottom), d * 0.45)
                for j in range(1, 3):
                    draw_line(land, timber, (window.x, window.y + j * window.h / 3),
                          (window.right, window.y + j * window.h / 3), d * 0.45)
                pygame.draw.rect(land, timber, window.inflate(d, d), max(1, round(d * 0.7)))
        draw_eaves(land, x * d, top * d, half * 1.06 * d, (6 if storey == storeys - 1 else 4) * d, tiles,
               mix(tiles, (255, 255, 255), 0.25), d)
        y = top - 3.5
    return y - 5


def _gate(land: pygame.Surface, x: float, base: float, col: Tint, d: int) -> None:
    """The village gate: red posts, three little roofs and a name board."""
    red, gold, roof = col((178, 46, 38)), col((224, 178, 72)), col((54, 92, 86))
    for dx, top in ((-17, 30), (-9, 38), (9, 38), (17, 30)):
        pygame.draw.rect(land, red, ((x + dx - 1.3) * d, (base - top) * d, 2.6 * d, top * d))
        pygame.draw.rect(land, col(WALL), ((x + dx - 2.2) * d, (base - 4) * d, 4.4 * d, 4 * d))
    for dx in (-13, 13):
        pygame.draw.rect(land, shade(red, 0.8), ((x + dx - 5) * d, (base - 29) * d, 10 * d, 3 * d))
        draw_eaves(land, (x + dx) * d, (base - 30) * d, 7 * d, 3 * d, roof, gold, d)
    pygame.draw.rect(land, shade(red, 0.8), ((x - 10) * d, (base - 37) * d, 20 * d, 9 * d))
    pygame.draw.rect(land, gold, ((x - 7) * d, (base - 35.5) * d, 14 * d, 6 * d))
    pygame.draw.rect(land, col((36, 62, 70)), ((x - 6.2) * d, (base - 34.7) * d, 12.4 * d, 4.4 * d))
    for k in (-3.6, 0, 3.6):                                          # three signs brushed in gold
        draw_line(land, gold, ((x + k - 1.1) * d, (base - 33.4) * d), ((x + k + 1.1) * d, (base - 33.4) * d), d * 0.5)
        draw_line(land, gold, ((x + k) * d, (base - 34.2) * d), ((x + k) * d, (base - 31) * d), d * 0.5)
        draw_line(land, gold, ((x + k - 1) * d, (base - 31.4) * d), ((x + k + 1) * d, (base - 31.8) * d), d * 0.5)
    draw_eaves(land, x * d, (base - 38) * d, 13 * d, 4.4 * d, roof, gold, d)


def _stall(land: pygame.Surface, x: float, base: float, col: Tint, d: int, rng: random.Random,
           empty: bool = False) -> None:
    """A market stall under a striped awning, heaped with fruit unless ``empty``."""
    for dx in (-13, 13):
        draw_line(land, col(TIMBER), ((x + dx) * d, base * d), ((x + dx) * d, (base - 26) * d), 1.2 * d)
    pygame.draw.rect(land, col(shade(TIMBER, 1.3)), ((x - 14) * d, (base - 10) * d, 28 * d, 10 * d))
    for k in range(1, 6):
        post = (x - 14 + k * 4.7) * d
        draw_line(land, col(TIMBER), (post, (base - 10) * d), (post, base * d), d * 0.5)
    for k, fruit in enumerate(((236, 120, 44), (214, 54, 46), (150, 190, 70), (240, 200, 80))):
        for _ in range(0 if empty else 16):
            a, r = rng.uniform(0, math.pi), rng.uniform(0, 3.1)
            cx, cy = x - 10.5 + k * 7 + math.cos(a) * r, base - 10.5 - math.sin(a) * r
            tone = col(shade(fruit, rng.uniform(0.85, 1.1)))
            pygame.draw.circle(land, tone, (cx * d, cy * d), 1.15 * d)
    for k in range(8):
        stripe = col((204, 58, 48)) if k % 2 == 0 else col((240, 228, 204))
        x0, x1 = x - 16 + k * 4, x - 12 + k * 4
        pygame.draw.polygon(land, stripe, [((x0 * 0.8 + x * 0.2) * d, (base - 31) * d),
                                           ((x1 * 0.8 + x * 0.2) * d, (base - 31) * d),
                                           (x1 * d, (base - 24) * d), (x0 * d, (base - 24) * d)])
        pygame.draw.circle(land, stripe, ((x0 + 2) * d, (base - 24) * d), 2 * d, draw_bottom_left=True,
                           draw_bottom_right=True)


def _blossom(land: pygame.Surface, x: float, base: float, height: float, col: Tint, d: int, rng: random.Random,
             bare: bool = False) -> None:
    """A tree in full blossom, or ``bare``."""
    bark = col((78, 54, 48))
    crown = (x + height * 0.06, base - height * 0.68)
    draw_line(land, bark, (x * d, base * d), (crown[0] * d, crown[1] * d), height * 0.07 * d)
    for dx, dy in ((-0.28, -0.12), (0.3, -0.16), (-0.1, -0.28), (0.14, -0.3)):
        draw_line(land, bark, (crown[0] * d, (crown[1] + height * 0.12) * d),
              ((crown[0] + dx * height) * d, (crown[1] + dy * height) * d), height * 0.03 * d)
        for _ in range(7 if bare else 0):
            t, a = rng.uniform(0.3, 1), rng.uniform(-1.1, 1.1)
            x0, y0 = crown[0] + dx * height * t, crown[1] + height * 0.12 + (dy * height - height * 0.12) * t
            reach = rng.uniform(0.12, 0.24) * height
            tip = ((x0 + math.sin(a + dx) * reach) * d, (y0 - math.cos(a) * reach) * d)
            draw_line(land, bark, (x0 * d, y0 * d), tip, height * 0.012 * d)
    if bare:
        return
    for k in range(150):
        a, r = rng.uniform(0, math.tau), math.sqrt(rng.random())
        cx = crown[0] + math.cos(a) * r * height * 0.44
        cy = crown[1] - height * 0.08 + math.sin(a) * r * height * 0.27
        light = 0.78 + 0.22 * k / 150 - 0.12 * math.sin(a) * r
        pygame.draw.circle(land, col(shade(BLOSSOM, light)), (cx * d, cy * d), rng.uniform(1.2, 2.8) * d)


def _peak(land: pygame.Surface, p: Palette, col: Tint, d: int, rng: random.Random) -> tuple[float, float]:
    """The Jade Peak with the monastery on its shoulders; returns the place of the temple at the top."""
    rock, lit = mix(col((92, 128, 122)), p.bottom, 0.2), mix(col((176, 196, 176)), p.bottom, 0.2)
    top = (232.0, 57.0)
    left = [(top[0] - 7, top[1])]
    right = [(top[0] + 7, top[1])]
    for k in range(1, 10):
        left.append((left[-1][0] - rng.uniform(4, 9) - k * 0.9, left[-1][1] + rng.uniform(5, 9)))
        right.append((right[-1][0] + rng.uniform(3, 7) + k * 0.8, right[-1][1] + rng.uniform(5, 9)))
    outline = [(x * d, y * d) for x, y in [*reversed(left), *right]]
    pygame.draw.polygon(land, rock, outline)
    for k in range(0, 9, 2):                                          # sunlit ribs down the near side
        x, y = left[k]
        pygame.draw.polygon(land, mix(rock, lit, 0.5), [(x * d, y * d), ((x + 9 + k) * d, (y + 3) * d),
                                                        ((x + 4 + 2 * k) * d, (y + 24) * d),
                                                        ((x - 4) * d, (y + 15) * d)])
    for side, points in ((-1, left), (1, right)):
        for x, y in points[2:8]:
            draw_pine(land, (x - side * 4) * d, (y + 2) * d, rng.uniform(5, 9) * d,
                  mix(col(shade(LEAF, 0.7)), p.bottom, 0.2))
    for k, (x, y) in enumerate((left[3], right[3], left[5], right[5])):      # halls on the shoulders
        hx, hy = x + (6 if k % 2 == 0 else -6), y + 2
        pygame.draw.rect(land, col((168, 52, 44)), ((hx - 4) * d, (hy - 4) * d, 8 * d, 4 * d))
        draw_eaves(land, hx * d, (hy - 4) * d, 5 * d, 2 * d, col((48, 66, 70)), col((214, 168, 64)), max(1, d // 2))
    draw_pagoda(land, top[0] * d, (top[1] + 1) * d, 5.5 * d, 4, col, max(1, d // 2))
    return top[0], top[1] - 12


def paint_village(land: pygame.Surface, p: Palette, rng: random.Random, d: int, lit: bool,
                  bleak: bool = False) -> Places:
    """The village street by the river under the Jade Peak; ``lit`` when evening lamps burn in the windows.

    ``bleak`` is the village as the Crows left it: bare trees, an empty stall, no flowers.
    """
    col = daylight(p)
    w, h = land.get_size()
    beacon = _peak(land, p, col, d, rng)
    for k in range(12):                                               # morning mist, thicker towards the valley
        draw_veil(land, mix(p.bottom, p.top, 0.15), 6, (44 + 5 * k) * d)
    # hills behind the houses, terraced with ripe rice
    for k in range(7):
        base = 106 + k * 6.5
        pts = [(x * d, (base + math.sin(x * 0.021 + k * 0.5) * 6 + math.sin(x * 0.047 + k) * 2) * d)
               for x in range(0, int(FIELD_W) + 5, 5)]
        tone = mix(col(RICE if k % 3 else shade(MOSS, 1.25)), p.bottom, 0.26 - 0.035 * k)
        pygame.draw.polygon(land, tone, [(0, h), *pts, (w, h)])
        pygame.draw.lines(land, mix(tone, (255, 255, 255), 0.3), False, pts, max(1, d // 2))
        for x, y in pts[::1]:
            for j in range(3):
                across = x + j * 1.7 * d
                draw_line(land, shade(tone, 0.86), (across, y + (2 + j) * d), (across, y + (3.4 + j) * d),
                      d * 0.5)
    # the street, the bank and the river
    pygame.draw.rect(land, col((196, 172, 136)), (0, 149 * d, w, (BANK - 149) * d))
    for _ in range(150):                                              # worn paving stones
        x, y = rng.uniform(0, FIELD_W), rng.uniform(150, BANK - 1)
        pygame.draw.ellipse(land, col(shade((196, 172, 136), rng.uniform(0.86, 1.1))),
                            (x * d, y * d, rng.uniform(4, 9) * d, 1.6 * d))
    _blossom(land, 13, 152, 52, col, d, rng, bleak)
    tops = [_house(land, 46, 150, 44, 1, col, d, lit, TILES, (110, 60, 44)),
            _house(land, 178, 150, 52, 2, col, d, lit, (62, 84, 82), (150, 44, 38)),
            _house(land, 252, 150, 42, 1, col, d, lit, TILES, (92, 66, 48))]
    _gate(land, 127, 151, col, d)
    _blossom(land, 217, 152, 44, col, d, rng, bleak)
    mill = _house(land, 300, 150, 34, 1, col, d, lit, THATCH, (96, 66, 46))
    chimneys = ((58.0, tops[0] + 2), (262.0, tops[2] + 2), (307.0, mill + 2))
    for x, y in chimneys:
        pygame.draw.rect(land, col((146, 112, 96)), ((x - 2) * d, y * d, 4 * d, 8 * d))
        pygame.draw.rect(land, col((110, 84, 74)), ((x - 2.6) * d, y * d, 5.2 * d, 1.5 * d))
    _stall(land, 88, 153, col, d, rng, bleak)
    for x, y in () if bleak else ((66, 154), (70, 154), (68, 150.4)):                  # sacks of new rice by the stall
        pygame.draw.ellipse(land, col((218, 198, 156)), ((x - 2.6) * d, (y - 4.6) * d, 5.2 * d, 4.8 * d))
        draw_line(land, col((170, 130, 84)), ((x - 1) * d, (y - 4) * d), ((x + 1) * d, (y - 4) * d), d * 0.8)
    pygame.draw.rect(land, col(shade(WALL, 0.9)), (0, BANK * d, w, (RIVER - BANK) * d))
    for k in range(40):                                               # the stone embankment
        x = k * 8.2
        draw_line(land, col(shade(WALL, 0.68)), (x * d, BANK * d), (x * d, RIVER * d), d * 0.5)
    draw_line(land, col(shade(WALL, 1.15)), (0, BANK * d), (w, BANK * d), d)
    river = pygame.Rect(0, round(RIVER * d), w, h - round(RIVER * d))
    lay_water(land, river, p, col, rng, d)
    planks = col(shade(TIMBER, 1.25))                                 # the ferry's landing stage
    for x in range(int(DOCK[0]) + 3, int(DOCK[1]), 10):
        draw_line(land, col(shade(TIMBER, 0.75)), (x * d, 172 * d), (x * d, 184 * d), 1.8 * d)
    pygame.draw.rect(land, planks, (DOCK[0] * d, 170 * d, (DOCK[1] - DOCK[0]) * d, 3 * d))
    draw_line(land, mix(planks, (255, 255, 255), 0.25), (DOCK[0] * d, 170 * d), (DOCK[1] * d, 170 * d), d * 0.7)
    draw_willow(land, 318 * d, 172 * d, 46 * d, col(TIMBER), col(shade(LEAF, 1.15)), rng, d)
    for _ in range(0 if bleak else 46):                               # flowers along the bank
        x = rng.uniform(0, FIELD_W)
        if DOCK[0] - 4 < x < DOCK[1] + 4:
            continue
        pygame.draw.circle(land, col(shade(LEAF, 1.1)), (x * d, BANK * d), 1.4 * d)
        pygame.draw.circle(land, col(rng.choice(((250, 210, 90), (240, 110, 120), (250, 246, 240)))),
                           (x * d, (BANK - 1.4) * d), 0.9 * d)
    strings = ((24.0, 121.0, 70.0, 121.0), (70.0, 121.0, 110.0, 121.0), (144.0, 121.0, 150.0, 121.0),
               (150.0, 121.0, 206.0, 121.0), (206.0, 121.0, 274.0, 121.0))
    return Places(chimneys, strings, beacon, ((15.0, 115.0), (219.0, 121.0)), river.inflate(0, -river.h // 5))


# ------------------------------------------------------------------ moving art
def draw_wheel(surface: pygame.Surface, time: float, d: int, col: Tint) -> None:
    """The mill's water wheel, turning with the river."""
    x, y, r = (v * d for v in WHEEL)
    wood, dark = col(shade(TIMBER, 1.2)), col(shade(TIMBER, 0.7))
    turn = time * 0.7
    for k in range(12):
        a = turn + k * math.tau / 12
        tip = (x + math.cos(a) * r, y + math.sin(a) * r)
        draw_line(surface, dark if k % 2 else wood, (x, y), tip, 1.1 * d)
        side = (-math.sin(a) * 2.6 * d, math.cos(a) * 2.6 * d)
        draw_line(surface, wood, (tip[0] - side[0], tip[1] - side[1]), (tip[0] + side[0], tip[1] + side[1]), 1.4 * d)
        if 0.1 * math.pi < a % math.tau < 0.45 * math.pi:             # water running off the rising paddles
            draw_line(surface, (214, 236, 246), tip, (tip[0], tip[1] + 3 * d), d * 0.6)
    for radius in (r, r * 0.72):
        pygame.draw.circle(surface, wood, (x, y), radius, max(1, round(1.2 * d)))
    for side in (-1, 1):                                              # the trestle it turns on
        draw_line(surface, shade(dark, 0.8), (x, y), (x + side * 7 * d, y + r + 4 * d), 1.8 * d)
    pygame.draw.circle(surface, dark, (x, y), 2.2 * d)


def draw_ferry(surface: pygame.Surface, x: float, time: float, d: int, col: Tint) -> float:
    """The ferry on the water at ``x``; returns the height of its deck (units)."""
    y = 184 + math.sin(time * 1.7) * 0.6
    hull = col((112, 70, 46))
    pygame.draw.polygon(surface, hull, [(px * d, py * d) for px, py in (
        (x - 27, y - 8), (x - 20, y - 5), (x + 20, y - 5), (x + 27, y - 8), (x + 19, y), (x - 19, y))])
    draw_line(surface, mix(hull, (255, 255, 255), 0.3), ((x - 25) * d, (y - 7) * d), ((x - 19.5) * d, (y - 4.6) * d), d)
    draw_line(surface, mix(hull, (255, 255, 255), 0.3), ((x - 20) * d, (y - 4.6) * d), ((x + 20) * d, (y - 4.6) * d), d)
    draw_line(surface, mix(hull, (255, 255, 255), 0.3), ((x + 19.5) * d, (y - 4.6) * d), ((x + 25) * d, (y - 7) * d), d)
    for k in range(5):                                                # its wake
        half = 24 - 3 * k
        draw_line(surface, (222, 238, 246), ((x - half) * d, (y + 0.6 + 1.5 * k) * d),
              ((x - half + 9) * d, (y + 0.6 + 1.5 * k) * d), d * 0.5)
        draw_line(surface, (222, 238, 246), ((x + half - 9) * d, (y + 1.2 + 1.5 * k) * d),
              ((x + half) * d, (y + 1.2 + 1.5 * k) * d), d * 0.5)
    return y - 5


# ------------------------------------------------------------------ the people
def _clothes(robe: Colour, sash: Colour, hair: Colour = (46, 40, 44), legs: Colour = (84, 80, 96),
             hat: Colour = (222, 188, 112)) -> dict[str, Material]:
    cool = (6, 4, 22)
    return {
        "skin": Material(((104, 54, 42), (184, 116, 86), (238, 178, 136), (255, 220, 186))),
        "hair": Material(ramp(hair, hue_shift=cool)), "robe": Material(ramp(robe, hue_shift=cool)),
        "sash": Material(ramp(sash)), "legs": Material(ramp(legs, hue_shift=cool)), "hat": Material(ramp(hat)),
        "shoe": Material(ramp((62, 52, 52))), "eye": Material(((30, 18, 26),) * 4),
        "lip": Material(((150, 60, 56),) * 4), "wood": Material(ramp((140, 94, 56))),
        "rice": Material(ramp((240, 206, 110))),
    }


TOWN_BUILD = Build(head=3.3, neck=1.2, torso=8.0, shoulder=3.2, hip=2.4, thigh=6.9, shin=6.8, ankle=1.0,
                   upper_arm=4.8, forearm=4.5, foot=2.5)


def _sleeve(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 1.5, 1.35, "robe", layer, dim)
    cv.capsule(e, w, 1.3, 1.45, "robe", layer, dim)
    cv.ellipse(fist_at(j, i, 0.9), 0.95, 0.9, "skin", layer, dim=dim)


def draw_villager(cv: Canvas, j: Joints, rig: Rig, b: Build, hat: bool = False, skirt: bool = False,
                  beard: bool = False, yoke: bool = False) -> None:
    """Someone from the valley in a wrapped robe: straw hat or topknot, skirt, beard, or baskets on a yoke."""
    p, t, h = frames(j)
    leg(cv, j, 1, 10, FAR, ("legs", 1.7, 1.3), ("legs", 1.3, 1.0), ("shoe", 1.0, 0.75))
    _sleeve(cv, j, 1, 12, FAR)
    cv.polygon([t.at(-1.3, 1.5), t.at(-2.5, 0.5), p.at(-2.1, 2.0), p.at(-2.4, -0.6), p.at(2.2, -0.6),
                p.at(1.9, 2.0), t.at(2.4, -0.6), t.at(1.3, 1.5)], "robe", 20)
    cv.capsule(t.at(-0.3, 1.5), t.at(2.0, -1.6), 0.42, 0.42, "sash", 21)
    leg(cv, j, 0, 22, 1.0, ("legs", 1.7, 1.3), ("legs", 1.3, 1.0), ("shoe", 1.0, 0.75))
    reach = b.thigh + (b.shin * 0.72 if skirt else 0.5)               # a long skirt or a knee-length robe
    ends = [add(j.hips[i], flap(j, i, 1.0, 0.55)[2], reach) for i in (0, 1)]
    front, back = max(ends), min(ends)
    cv.polygon([p.at(-2.3, 1.4), p.at(2.1, 1.4), (front[0] + 2.6, front[1]), (back[0] - 2.6, back[1])], "robe", 24)
    cv.capsule((back[0] - 2.4, back[1]), (front[0] + 2.4, front[1]), 0.4, 0.4, "sash", 25)
    cv.capsule(p.at(-2.2, 1.9), p.at(2.0, 1.9), 0.95, 0.95, "sash", 26)
    cv.capsule(t.at(0.0, 0.4), j.neck, 1.1, 1.0, "skin", 30)
    a = h.angle
    cv.ellipse(h.at(0.8, 0.0), 2.6, 2.9, "skin", 34, angle=a)
    cv.ellipse(h.at(3.2, -0.2), 0.6, 0.5, "skin", 34)
    cv.ellipse(h.at(-0.9, 0.9), 2.6, 2.7, "hair", 35, angle=a)
    cv.polygon([h.at(-1.6, 3.0), h.at(1.2, 3.2), h.at(2.9, 2.0), h.at(1.2, 1.7), h.at(-0.6, -0.4)], "hair", 35)
    if cv.detail >= 3:
        cv.ellipse(h.at(2.1, 0.3), 0.34, 0.5, "eye", 37, angle=a)
        cv.capsule(h.at(2.1, -1.4), h.at(3.0, -1.1), 0.2, 0.16, "lip", 37)          # a smile
    else:
        cv.pixel(h.at(2.2, 0.3), "eye")
    if beard:
        cv.polygon([h.at(1.2, -1.6), h.at(3.2, -1.5), h.at(2.6, -5.6)], "hair", 38)
    if hat:
        cv.polygon([h.at(-5.4, 1.4), h.at(0.3, 5.4), h.at(5.8, 1.6), h.at(0.3, 2.2)], "hat", 40)
    else:
        cv.ellipse(h.at(-1.4, 3.6), 1.4, 1.2, "hair", 36)
        cv.capsule(h.at(-2.4, 3.0), h.at(-0.4, 3.4), 0.4, 0.4, "sash", 37)
    if yoke:                                                          # a pole with two baskets of rice
        grip = add(j.shoulders[0], (0.0, -1.2))
        for side in (-1, 1):
            end = (grip[0] + side * 11, grip[1] + 1.2)
            cv.capsule(grip, end, 0.55, 0.4, "wood", 42)
            for dx in (-2, 2):
                cv.capsule(end, (end[0] + dx, end[1] + 8), 0.18, 0.18, "wood", 41)
            cv.ellipse((end[0], end[1] + 8.4), 3.0, 1.9, "rice", 43)
            cv.polygon([(end[0] - 3.2, end[1] + 8.6), (end[0] + 3.2, end[1] + 8.6), (end[0] + 2.4, end[1] + 12.4),
                        (end[0] - 2.4, end[1] + 12.4)], "wood", 44)
    _sleeve(cv, j, 0, 46, 1.0)


TOWN_STAND = Rig(lean=2, thigh=(6, -6), knee=(5, 3), shoulder=(14, 4), elbow=(30, 26), flow=6)
CHEER = (
    Rig(lean=-2, head=-8, thigh=(8, -8), knee=(8, 6), shoulder=(204, 134), elbow=(26, 30), flow=14),
    Rig(lean=-4, head=-12, thigh=(8, -8), knee=(4, 2), shoulder=(202, 150), elbow=(4, 8), flow=22),
    Rig(lean=-2, head=-8, thigh=(8, -8), knee=(8, 6), shoulder=(196, 142), elbow=(34, 18), flow=14),
)
TOWN_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(TOWN_STAND),
    "walk": walk_cycle(8, stride=20, arm=18),
    "run": run_cycle(8, stride=34, knee_lift=60, arm=40),
    "cheer": CHEER,
}
YOKE_MOVES = {"walk": tuple(replace(r, shoulder=(64, r.shoulder[1]), elbow=(112, r.elbow[1]))
                            for r in walk_cycle(8, stride=18, arm=14))}
YOKE_MOVES["stand"] = YOKE_MOVES["walk"][:1]
MOURN = breathe(Rig(crouch=0.03, lean=15, head=26, thigh=(5, -4), knee=(8, 5), shoulder=(-4, -12), elbow=(8, 6),
                    flow=4), depth=0.03)              # bowed down, arms hanging


def _person(materials: dict[str, Material], scale: float = 1.0, moves: dict[str, tuple[Rig, ...]] | None = None,
            **looks: bool) -> Character:
    return Character(TOWN_BUILD, materials, partial(draw_villager, **looks), moves or TOWN_MOVES, (72, 60), 54, scale)


VILLAGERS = {
    "ferryman": _person(_clothes((58, 84, 132), (222, 178, 74)), hat=True),                  # Mei Lee's father
    "weaver": _person(_clothes((206, 96, 112), (250, 222, 150), legs=(220, 200, 190)), skirt=True),
    "farmer": _person(_clothes((112, 146, 86), (150, 96, 56)), hat=True),
    "grandmother": _person(_clothes((122, 92, 138), (214, 180, 96), hair=(206, 204, 210)), 0.92, skirt=True),
    "hermit": _person(_clothes((176, 142, 100), (110, 72, 48), hair=(232, 230, 228)), beard=True),
    "potter": _person(_clothes((188, 92, 58), (84, 96, 120), hair=(70, 48, 40))),
    "girl": _person(_clothes((240, 150, 66), (206, 60, 58)), 0.72),
    "boy": _person(_clothes((76, 160, 160), (236, 200, 90)), 0.66),
    "porter": _person(_clothes((150, 110, 78), (206, 70, 56)), moves=YOKE_MOVES, hat=True, yoke=True),
}


@dataclass(frozen=True, slots=True)
class Folk:
    """Someone in the background, bowed down: a few breathing frames with the light of a grey day on them."""

    x: float                          # where they stand (pixels)
    foot: float
    frames: tuple[tuple[pygame.Surface, tuple[int, int]], ...]
    phase: float

    def draw(self, surface: pygame.Surface, t: float) -> None:
        sprite, (ax, ay) = self.frames[int(t / 0.7 + self.phase) % len(self.frames)]
        surface.blit(sprite, (round(self.x - ax), round(self.foot - ay)))


def sad_folk(d: int, lift: float) -> tuple[Folk, ...]:
    """The villagers under the Crows: standing in the rain with nothing to sell and nowhere to go."""
    out = []
    for k, (who, x, foot, left) in enumerate((("grandmother", 34, 160, False), ("boy", 45, 161, True),
                                              ("farmer", 108, 158, True), ("weaver", 152, 159, False),
                                              ("potter", 199, 158, True), ("hermit", 233, 160, True))):
        sad = replace(VILLAGERS[who], moves={"stand": MOURN})
        frames_ = []
        for n in (0, 1, 2, 1):
            sprite, (ax, ay) = sad.render("stand", n, d)
            grey = pygame.transform.grayscale(sprite)
            grey.fill((176, 188, 208, 255), special_flags=pygame.BLEND_RGBA_MULT)
            grey.set_alpha(196)                                          # a little of their colour is left
            sprite.blit(grey, (0, 0))
            if left:
                sprite, ax = pygame.transform.flip(sprite, True, False), sprite.get_width() - ax
            frames_.append((sprite, (ax, ay)))
        out.append(Folk(x * d, (foot + lift) * d, tuple(frames_), k * 1.3))
    return tuple(out)
