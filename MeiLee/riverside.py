"""Close backdrops of the river journey: the grey village with the bothy, marsh, willows and meadows.

Painters like those of :mod:`MeiLee.vistas` (registered there), painted at
twice their size and smoothed down, so that reeds and twigs stay fine. The
rooms run from the mist before dawn into full day, and these scenes with them:
all colour has gone out of the village; in the meadows it is back.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable

import pygame

from .palette import Colour, Palette, Tint, mix, shade
from .village import paint_village, sad_folk
from .vistas import LEAF, MOSS, THATCH, TIMBER, Painter, Vista, draw_line, draw_pagoda, draw_willow, tinted

TWICE = 2
STREET_LIFT = 20                       # the village's river meets the room's this many units higher than in the ending
QUAY = 144.0                           # the bothy's floor (units)


def _twice(land: pygame.Surface, d: int, paint: Callable[[pygame.Surface, int], None]) -> None:
    """Paint on a clear layer twice as large and lay it, smoothed, over the land."""
    w, h = land.get_size()
    big = pygame.Surface((w * TWICE, h * TWICE), pygame.SRCALPHA)
    paint(big, d * TWICE)
    land.blit(pygame.transform.smoothscale(big, (w, h)), (0, 0))


def _hill(s: pygame.Surface, u: int, base: float, swell: float, colour: Colour, phase: float,
          foot: Colour | None = None) -> list[tuple[float, float]]:
    """A rolling line of land from ``base`` down (units), paler or darker towards its foot; returns its skyline."""
    w, h = s.get_size()
    line = [(x, base + math.sin(x * 0.017 + phase) * swell + math.sin(x * 0.043 + 2 * phase) * swell * 0.4)
            for x in range(0, round(w / u) + 4, 4)]
    pygame.draw.polygon(s, colour, [(0, h), *((x * u, y * u) for x, y in line), (w, h)])
    if foot is not None:
        for k in range(14):
            pts = [(x * u, (y + 3 + 3.2 * k) * u) for x, y in line]
            pygame.draw.polygon(s, mix(colour, foot, (k + 1) / 14), [(0, h), *pts, (w, h)])
    return line


def _veil_band(s: pygame.Surface, u: int, colour: Colour, y: float, half: float, strength: int) -> None:
    """A bank of mist lying across the picture, thickest at ``y``."""
    w = s.get_width()
    band = pygame.Surface((w, round(2 * half * u)), pygame.SRCALPHA)
    for k in range(band.get_height()):
        a = math.sin(math.pi * (k + 0.5) / band.get_height()) ** 2
        band.fill((*colour, round(strength * a)), (0, k, w, 1))
    s.blit(band, (0, round((y - half) * u)))


def _reed_bed(s: pygame.Surface, u: int, rng: random.Random, x0: float, x1: float, foot: float, height: float,
              colour: Colour, count: int) -> None:
    for _ in range(count):
        x, tall = rng.uniform(x0, x1), height * rng.uniform(0.55, 1.1)
        lean = rng.uniform(-0.05, 0.22) * tall
        tone = shade(colour, rng.uniform(0.78, 1.18))
        pts = [((x + lean * (k / 5) ** 2) * u, (foot - tall * k / 5) * u) for k in range(6)]
        pygame.draw.lines(s, tone, False, pts, max(1, round(0.4 * u)))
        if rng.random() < 0.4:                                            # a feathered head
            for k in range(6):
                px, py = pts[-1]
                draw_line(s, mix(tone, (222, 206, 170), 0.55), (px - k * 0.12 * u, py + k * 0.7 * u),
                      (px + (1.8 - 0.2 * k) * u, py + (k * 0.7 + 0.6) * u), 0.3 * u)


# ----------------------------------------------------------------- the village
def village(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """Mei Lee's village with the life gone out of it, and the ferryman's bothy on its quay."""
    w, h = land.get_size()
    street = pygame.Surface((w, h + STREET_LIFT * d), pygame.SRCALPHA)
    places = paint_village(street, p, random.Random(5), d, lit=False, bleak=True)
    land.blit(street, (0, -STREET_LIFT * d))
    grey = pygame.transform.grayscale(land)
    grey.fill((190, 200, 218, 255), special_flags=pygame.BLEND_RGBA_MULT)
    grey.set_alpha(226)                                                   # a breath of colour is left
    land.blit(grey, (0, 0))
    haze = mix(p.bottom, p.top, 0.3)
    _twice(land, d, lambda s, u: _bothy(s, u, tinted(p), haze, rng))
    smoke = tuple((x, y - STREET_LIFT, 1.6) for x, y in places.chimneys[:1])
    return Vista(folk=sad_folk(d, -STREET_LIFT), smoke=smoke, lamps=((263.0, 116.0, 16.0),))


def _bothy(s: pygame.Surface, u: int, col: Tint, haze: Colour, rng: random.Random) -> None:
    """A boathouse of weathered planks under a sagging thatch, a net on its rack and one lamp still burning."""
    plank, dark = col((132, 104, 80)), col((58, 46, 42))
    left, right, top, floor = 254.0, 316.0, 104.0, QUAY
    for x in (left + 2, left + 20, right - 20, right - 2):
        draw_line(s, shade(dark, 0.9), (x * u, floor * u), (x * u, 176 * u), 2.4 * u)
    pygame.draw.rect(s, dark, (left * u, top * u, (right - left) * u, (floor - top) * u))
    x = left
    while x < right:                                                      # planks of uneven width and age
        wide = rng.uniform(2.4, 4.2)
        tone = shade(plank, rng.uniform(0.74, 1.08))
        high = floor - top - rng.uniform(0, 1.5)
        pygame.draw.rect(s, tone, (x * u, top * u, min(wide, right - x) * u - 1, high * u))
        for _ in range(4):
            gx, gy = x + rng.uniform(0.5, wide - 0.4), rng.uniform(top, floor - 8)
            draw_line(s, shade(tone, 0.8), (gx * u, gy * u), (gx * u, (gy + rng.uniform(3, 9)) * u), 0.25 * u)
        x += wide
    # the open door with the lamp inside, and a square window
    pygame.draw.rect(s, shade(dark, 0.55), (258 * u, 114 * u, 16 * u, 30 * u))
    for k in range(9):
        glow = mix(shade(dark, 0.55), (214, 140, 66), (k + 1) / 9 * 0.8)
        pygame.draw.ellipse(s, glow, ((259 + 0.45 * k) * u, (108 + k) * u, (12 - 0.9 * k) * u, (18 - 1.8 * k) * u))
    pygame.draw.circle(s, (255, 216, 140), (263 * u, 116 * u), 1.7 * u)
    pygame.draw.rect(s, shade(plank, 0.62), (258 * u, 114 * u, 16 * u, 30 * u), round(1.3 * u))
    pygame.draw.rect(s, shade(dark, 0.6), (292 * u, 114 * u, 13 * u, 11 * u))
    for k in range(3):
        draw_line(s, shade(plank, 0.6), ((295.2 + 3.2 * k) * u, 114 * u), ((295.2 + 3.2 * k) * u, 125 * u), 0.6 * u)
    pygame.draw.rect(s, shade(plank, 0.62), (292 * u, 114 * u, 13 * u, 11 * u), round(u))
    # the thatch: thousands of stalks over a sagging ridge
    ridge = [(246 + 78 * k / 20, 84 + 4.5 * math.sin(math.pi * k / 20) + (0.6 if k % 3 else -0.4)) for k in range(21)]
    eave = [(242 + 84 * k / 20, 107 + 2.4 * math.sin(math.pi * k / 20)) for k in range(21)]
    straw = col(shade(THATCH, 0.92))
    pygame.draw.polygon(s, shade(straw, 0.6), [(x * u, y * u) for x, y in [*ridge, *reversed(eave)]])
    for _ in range(2600):
        a, t = rng.uniform(0, 19.99), rng.random()
        i, f = int(a), a % 1
        x0 = ridge[i][0] + (ridge[i + 1][0] - ridge[i][0]) * f
        y0 = ridge[i][1] + (ridge[i + 1][1] - ridge[i][1]) * f
        x1, y1 = eave[i][0] + (eave[i + 1][0] - eave[i][0]) * f, eave[i][1] + rng.uniform(-0.6, 1.8)
        px, py = x0 + (x1 - x0) * t, y0 + (y1 - y0) * t
        length = rng.uniform(0.12, 0.2)
        layer = 0.88 + 0.16 * (t * 4 % 1)
        draw_line(s, shade(straw, layer * rng.uniform(0.76, 1.16)), (px * u, py * u),
              ((px + (x1 - x0) * length) * u, (py + (y1 - y0) * length) * u), 0.42 * u)
    pygame.draw.lines(s, shade(straw, 1.12), False, [(x * u, y * u) for x, y in ridge], round(2.2 * u))
    for k in range(1, 20, 3):                                             # the ridge is pegged down with crossed sticks
        x, y = ridge[k]
        for side in (-1, 1):
            draw_line(s, shade(dark, 1.2), ((x - 2 * side) * u, (y - 2.6) * u),
                  ((x + 2 * side) * u, (y + 2.4) * u), 0.7 * u)
    for x in (249, 319):                                                  # moss has the north corner
        for _ in range(60):
            pygame.draw.circle(s, col(shade(MOSS, rng.uniform(0.8, 1.2))),
                               ((x + rng.gauss(0, 3)) * u, (100 + rng.gauss(0, 3.4)) * u), rng.uniform(0.4, 1.1) * u)
    # a net drying on its rack, oars against the wall
    for x in (278, 290):
        draw_line(s, shade(dark, 1.25), (x * u, 122 * u), (x * u, floor * u), 1.1 * u)
    draw_line(s, shade(dark, 1.25), (276 * u, 123 * u), (292 * u, 123 * u), 1.1 * u)
    cord = mix(plank, haze, 0.55)
    for k in range(9):
        draw_line(s, cord, ((277.5 + 1.6 * k) * u, 123 * u), ((276 + 2.0 * k) * u, 138 * u), 0.22 * u)
        draw_line(s, cord, ((277.5 + 1.6 * k) * u, 123 * u), ((280 + 1.0 * k) * u, 138 * u), 0.22 * u)
    for k in range(6):
        y = 125 + 2.5 * k
        pts = [((277 + 1.5 * j) * u, (y + 1.3 * math.sin(math.pi * j / 10)) * u) for j in range(11)]
        pygame.draw.lines(s, cord, False, pts, max(1, round(0.22 * u)))
    for lean in (0, 3.4):
        a, b = ((309 + lean) * u, floor * u), ((306 + lean) * u, 110 * u)
        draw_line(s, shade(plank, 1.2), a, b, 0.9 * u)
        pygame.draw.ellipse(s, shade(plank, 1.12), ((304.6 + lean) * u, 106 * u, 2.6 * u, 10 * u))


# ------------------------------------------------------------------- the marsh
def marsh(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """Reed beds one behind another in the mist, a dead tree, and a heron that has seen it all."""
    col, haze = tinted(p), mix(p.bottom, p.light, 0.25)
    reed = col((126, 132, 88))

    def paint(s: pygame.Surface, u: int) -> None:
        _hill(s, u, 92, 5, mix(col(MOSS), haze, 0.72), 0.4, haze)
        for _ in range(26):                                               # far poplars, hardly there
            x, tall = rng.uniform(0, 320), rng.uniform(12, 26)
            tone = mix(col(LEAF), haze, 0.74)
            pygame.draw.ellipse(s, tone, ((x - tall * 0.13) * u, (94 - tall) * u, tall * 0.26 * u, tall * u))
        _veil_band(s, u, haze, 96, 16, 200)
        for k in range(5):                                                # bed behind bed, nearer and darker
            foot, share = 112 + 14 * k, 0.62 - 0.14 * k
            tone = mix(reed, haze, share)
            pygame.draw.rect(s, mix(mix(p.bottom, (96, 124, 130), 0.4), haze, share),
                             (0, (foot - 3) * u, 320 * u, 90 * u))
            for _ in range(5 + k):
                x = rng.uniform(-20, 320)
                _reed_bed(s, u, rng, x, x + rng.uniform(34, 76), foot, 12 + 6.5 * k, tone, 90)
            if k == 2:
                _dead_tree(s, u, 236, foot, mix(col((74, 62, 58)), haze, 0.28), rng)
            if k == 3:
                _heron(s, u, 92, foot - 1, mix(col((186, 192, 202)), haze, 0.08), col((70, 74, 92)))
            _veil_band(s, u, haze, foot - 4, 9, 150 - 26 * k)

    _twice(land, d, paint)
    return Vista()


def _dead_tree(s: pygame.Surface, u: int, x: float, foot: float, colour: Colour, rng: random.Random) -> None:
    def branch(a: tuple[float, float], angle: float, length: float, width: float) -> None:
        b = (a[0] + math.sin(angle) * length, a[1] - math.cos(angle) * length)
        pygame.draw.line(s, colour, (a[0] * u, a[1] * u), (b[0] * u, b[1] * u), max(1, round(width * u)))
        pygame.draw.circle(s, colour, (b[0] * u, b[1] * u), width * u / 2)
        if length > 3.4:
            for side in (-1, 1):
                branch(b, angle + side * rng.uniform(0.25, 0.7), length * rng.uniform(0.6, 0.8), width * 0.64)
    branch((x, foot), -0.08, 22, 3.2)


def _heron(s: pygame.Surface, u: int, x: float, foot: float, light: Colour, dark: Colour) -> None:
    """Standing on one leg, its neck drawn in."""
    draw_line(s, dark, (x * u, foot * u), ((x + 0.6) * u, (foot - 12) * u), 0.5 * u)
    draw_line(s, dark, ((x + 0.8) * u, (foot - 11) * u), ((x - 1.6) * u, (foot - 6.5) * u), 0.5 * u)
    pygame.draw.polygon(s, light, [((x + px) * u, (foot - py) * u) for px, py in (
        (-3, 17), (0, 18.6), (4, 15), (10, 9.5), (5, 11), (0, 11.4), (-2.6, 13.4))])
    pygame.draw.polygon(s, dark, [((x + px) * u, (foot - py) * u) for px, py in ((3, 14.6), (11.4, 8.4), (4, 11.4))])
    pygame.draw.lines(s, light, False, [((x + px) * u, (foot - py) * u) for px, py in (
        (-1.4, 16.6), (-4.4, 19), (-2.2, 22), (-3.2, 25))], round(1.5 * u))
    pygame.draw.ellipse(s, light, ((x - 5) * u, (foot - 27) * u, 3.8 * u, 2.6 * u))
    pygame.draw.polygon(s, (206, 160, 84), [((x + px) * u, (foot - py) * u) for px, py in (
        (-4.6, 26.4), (-10.6, 24.8), (-4.6, 25))])
    draw_line(s, dark, ((x - 4.4) * u, (foot - 26.6) * u), ((x + 2.4) * u, (foot - 25) * u), 0.5 * u)


# ----------------------------------------------------------------- the willows
def willows(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """Old willows trailing in the water, row behind row, with an empty swing under the nearest."""
    col, haze = tinted(p), mix(p.bottom, p.light, 0.2)

    def paint(s: pygame.Surface, u: int) -> None:
        _hill(s, u, 88, 6, mix(col(MOSS), haze, 0.7), 1.9, haze)
        draw_pagoda(s, 74 * u, 92 * u, 6 * u, 5, lambda c: mix(col(c), haze, 0.62), max(1, u // 2))
        for row, (foot, tall, share) in enumerate(((112, 46, 0.6), (126, 66, 0.4), (142, 98, 0.16))):
            _veil_band(s, u, haze, foot - 12, 14, 130 - 30 * row)
            _hill(s, u, foot - 3, 2.2, mix(col(shade(MOSS, 0.95)), haze, share), row * 1.7,
                  mix(col(shade(MOSS, 0.7)), haze, share))
            count = (7, 4, 2)[row]
            for k in range(count):
                x = (k + 0.5) * 320 / count + rng.uniform(-14, 14)
                draw_willow(s, x * u, foot * u, tall * rng.uniform(0.85, 1.1) * u, mix(col(TIMBER), haze, share),
                        mix(col(shade(LEAF, 1.05)), haze, share), rng, u)
        for x in (150, 162):                                              # the swing, from a branch out of sight
            draw_line(s, col((150, 124, 92)), (x * u, 40 * u), (x * u, 126 * u), 0.4 * u)
        pygame.draw.rect(s, col((150, 104, 66)), (147 * u, 126 * u, 18 * u, 1.8 * u))

    _twice(land, d, paint)
    return Vista()


# ----------------------------------------------------------------- the meadows
PETALS = ((250, 206, 66), (240, 92, 86), (250, 248, 240), (178, 122, 214), (246, 142, 182))


def meadow(land: pygame.Surface, p: Palette, rng: random.Random, d: int) -> Vista:
    """The far meadows in full colour: hills like waves, drifts of flowers, one great tree and a red kite."""
    fresh = tinted(p)

    def col(c: Colour) -> Colour:
        return shade(mix(fresh(c), c, 0.55), 1.05)

    def paint(s: pygame.Surface, u: int) -> None:
        haze = mix(p.bottom, p.light, 0.3)
        greens = ((126, 168, 104), (120, 176, 84), (104, 170, 70), (88, 156, 60))
        lines = []
        for k, base in enumerate((84, 98, 114, 132)):
            colour = mix(col(greens[k]), haze, 0.5 - 0.15 * k)
            line = _hill(s, u, base, 7 - k, colour, 2.3 + 1.4 * k, shade(colour, 0.82))
            pygame.draw.lines(s, mix(colour, (255, 250, 210), 0.35), False, [(x * u, y * u) for x, y in line],
                              max(1, round(0.7 * u)))                     # the sun along every ridge
            lines.append(line)
            for _ in range(70 + 60 * k):                                  # light and shadow of the grass
                x, y = rng.uniform(0, 320), base + rng.uniform(4, 40)
                draw_line(s, mix(colour, (255, 255, 200) if rng.random() < 0.5 else (30, 60, 30), 0.12), (x * u, y * u),
                      ((x + rng.uniform(3, 12)) * u, (y + rng.uniform(-0.6, 0.6)) * u), 0.35 * u)
            for _ in range(3 + 2 * k):                                    # drifts of one kind of flower each
                cx, cy, petal = rng.uniform(0, 320), base + rng.uniform(8, 26), col(rng.choice(PETALS))
                for _ in range(46):
                    x, y = cx + rng.gauss(0, 13), cy + rng.gauss(0, 2.6)
                    size = (0.35 + 0.17 * k) * rng.uniform(0.8, 1.3)
                    pygame.draw.circle(s, mix(petal, haze, 0.34 - 0.1 * k), (x * u, y * u), size * u)
            if k == 1:
                for x in (40, 52, 262, 270, 290):                         # a far hamlet with lit thatch
                    y = next(ly for lx, ly in line if lx >= x)
                    pygame.draw.rect(s, mix(col((236, 222, 196)), haze, 0.3), ((x - 3) * u, (y - 3) * u, 6 * u, 4 * u))
                    pygame.draw.polygon(s, mix(col(THATCH), haze, 0.25), [((x - 4.4) * u, (y - 2.8) * u),
                                                                         (x * u, (y - 6.4) * u),
                                                                         ((x + 4.4) * u, (y - 2.8) * u)])
        _great_tree(s, u, rng.uniform(50, 280), 128, col, rng)
        for _ in range(420):                                              # flowers close by, stalk and all
            x, foot = rng.uniform(0, 320), rng.uniform(146, 176)
            tall = rng.uniform(4, 9) * (0.6 + (foot - 146) / 50)
            tip = (x + rng.uniform(-1.4, 1.4), foot - tall)
            draw_line(s, col(shade((84, 150, 56), rng.uniform(0.75, 1.1))), (x * u, foot * u),
                  (tip[0] * u, tip[1] * u), 0.35 * u)
            if rng.random() < 0.5:
                petal, r = col(rng.choice(PETALS)), rng.uniform(0.5, 1.0)
                for q in range(5):
                    a = q * math.tau / 5
                    middle = (tip[0] + math.cos(a) * r) * u, (tip[1] + math.sin(a) * r) * u
                    pygame.draw.circle(s, petal, middle, r * 0.72 * u)
                pygame.draw.circle(s, (250, 226, 120), (tip[0] * u, tip[1] * u), r * 0.55 * u)

    _twice(land, d, paint)
    return Vista(butterflies=9)


def _great_tree(s: pygame.Surface, u: int, x: float, foot: float, col: Tint,
                rng: random.Random) -> None:
    """A camphor tree older than the monastery."""
    bark = col((112, 82, 62))
    pygame.draw.polygon(s, bark, [((x + px) * u, (foot + py) * u) for px, py in (
        (-9, 3), (-3.4, -6), (-3, -26), (3, -26), (3.6, -6), (10, 3))])
    for px, py in ((-20, -44), (-9, -52), (7, -54), (21, -42)):
        draw_line(s, bark, (x * u, (foot - 22) * u), ((x + px) * u, (foot + py) * u), 2.6 * u)
    for k in range(900):                                    # leaves from the shaded inside out to the light
        a, r = rng.uniform(0, math.tau), math.sqrt(rng.random())
        cx, cy = math.cos(a) * r * 34, math.sin(a) * r * 20
        light = 0.62 + 0.34 * k / 900 - 0.012 * cy - 0.004 * cx
        pygame.draw.circle(s, col(shade((96, 158, 66), light)), ((x + cx) * u, (foot - 50 + cy) * u),
                           rng.uniform(1.4, 3.4) * u)


RIVERSIDE: dict[str, Painter] = {"village": village, "marsh": marsh, "willows": willows, "meadow": meadow}
