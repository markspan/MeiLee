"""Interiors: what stands behind the caves and the monastery's halls, one scene for every inside room.

The inside counterpart of :mod:`MeiLee.vistas`: each painter is registered
under the name a room's ``backdrop`` setting uses, in :data:`CAVES` (for the
cave and ice themes) or :data:`HALLS` (for the temple theme); the names are
in :mod:`MeiLee.level`. A painter gets a :class:`Brush`, which measures in
units (the room is 320 x 176, its floor at :data:`FLOOR`), paints the scene,
pushes it back behind the play area with :meth:`Brush.veil`, and returns an
:class:`Interior`: where lamps flicker, steam rises, sparks fly, water lies
and molten metal pours, for :mod:`MeiLee.ambience` to move.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import pygame

from .palette import Colour, Palette, mix, shade
from .raster import soft_light

WIDTH, HEIGHT, FLOOR = 320.0, 176.0, 128.0          # units
Point = tuple[float, float]
HOLE = 66.0                                          # where daylight falls into the sunken lake
WHITE: Colour = (255, 255, 255)
FLAME, EMBER = (255, 190, 96), (255, 112, 40)
RED, GOLD, BRONZE = (158, 42, 34), (214, 168, 70), (146, 104, 56)
WOOD, DARK_WOOD, PAPER = (122, 78, 48), (70, 42, 30), (236, 218, 176)


@dataclass(frozen=True, slots=True)
class Interior:
    """What moves in an interior (units)."""

    lamps: tuple[tuple[float, float, float], ...] = ()         # flickering lights: x, y, radius
    glows: tuple[tuple[float, float, float], ...] = ()         # slowly breathing lights: x, y, radius
    steam: tuple[tuple[float, float, float], ...] = ()         # rising vapour: x, y, size of its puffs
    sparks: tuple[tuple[float, float, float], ...] = ()        # rising embers: x, y, width they rise from
    falls: tuple[tuple[float, float, float, float], ...] = ()  # running water: left, top, width, height
    water: tuple[tuple[float, float, float, float], ...] = ()  # still water that glints: left, top, width, height
    molten: tuple[tuple[float, float, float, float], ...] = () # pouring metal: left, top, width, height
    glow: Colour = FLAME                                       # colour of ``glows``


class Brush:
    """Draws on a surface in units."""

    def __init__(self, surface: pygame.Surface, d: int):
        self.s, self.d = surface, d

    def _pts(self, points: Sequence[Point]) -> list[Point]:
        return [(x * self.d, y * self.d) for x, y in points]

    def rect(self, colour: Colour, x: float, y: float, w: float, h: float, radius: float = 0) -> None:
        d = self.d
        box = (round(x * d), round(y * d), max(1, round(w * d)), max(1, round(h * d)))
        pygame.draw.rect(self.s, colour, box, border_radius=round(radius * d))

    def frame(self, colour: Colour, x: float, y: float, w: float, h: float, width: float = 1.0) -> None:
        d = self.d
        pygame.draw.rect(self.s, colour, (round(x * d), round(y * d), round(w * d), round(h * d)),
                         max(1, round(width * d)))

    def poly(self, colour: Colour, points: Sequence[Point]) -> None:
        pygame.draw.polygon(self.s, colour, self._pts(points))

    def line(self, colour: Colour, a: Point, b: Point, width: float = 1.0) -> None:
        pygame.draw.line(self.s, colour, *self._pts((a, b)), max(1, round(width * self.d)))

    def path(self, colour: Colour, points: Sequence[Point], width: float = 1.0) -> None:
        pygame.draw.lines(self.s, colour, False, self._pts(points), max(1, round(width * self.d)))

    def disc(self, colour: Colour, x: float, y: float, r: float, width: float = 0) -> None:
        pygame.draw.circle(self.s, colour, (x * self.d, y * self.d), r * self.d,
                           max(1, round(width * self.d)) if width else 0)

    def oval(self, colour: Colour, x: float, y: float, rx: float, ry: float, width: float = 0) -> None:
        d = self.d
        pygame.draw.ellipse(self.s, colour, ((x - rx) * d, (y - ry) * d, 2 * rx * d, 2 * ry * d),
                            max(1, round(width * d)) if width else 0)

    def wash(self, colour: Colour, alpha: int, x: float = 0, y: float = 0, w: float = WIDTH, h: float = HEIGHT) -> None:
        """See-through colour over a box."""
        layer = pygame.Surface((round(w * self.d), round(h * self.d)), pygame.SRCALPHA)
        layer.fill((*colour, alpha))
        self.s.blit(layer, (round(x * self.d), round(y * self.d)))

    def fade(self, top: Colour, bottom: Colour, x: float = 0, y: float = 0, w: float = WIDTH,
             h: float = HEIGHT) -> None:
        """An opaque vertical gradient."""
        x0, x1, y0, rows = round(x * self.d), round((x + w) * self.d), round(y * self.d), max(1, round(h * self.d))
        for k in range(rows):
            self.s.fill(mix(top, bottom, k / rows), (x0, y0 + k, x1 - x0, 1))

    def veil(self, p: Palette, strength: float = 0.3) -> None:
        """Dusk over everything painted so far, deepest at the foot: it steps back behind the play area."""
        self.wash(mix(p.far, p.top, 0.5), round(255 * strength))
        for k in range(6):
            self.wash(p.near, 12, 0, FLOOR - 34 + 6 * k, WIDTH, HEIGHT)

    def beam(self, colour: Colour, alpha: int, points: Sequence[Point]) -> None:
        """A see-through shape: a shaft of light or a shadow."""
        layer = pygame.Surface(self.s.get_size(), pygame.SRCALPHA)
        pygame.draw.polygon(layer, (*colour, alpha), self._pts(points))
        self.s.blit(layer, (0, 0))

    def halo(self, x: float, y: float, r: float, colour: Colour) -> None:
        """A soft light added to what is there."""
        size = round(2 * r * self.d)
        small = soft_light(max(2, size // 4), max(2, size // 4), colour)                # painted small, smoothed up
        self.s.blit(pygame.transform.smoothscale(small, (size, size)), (x * self.d - size / 2, y * self.d - size / 2),
                    special_flags=pygame.BLEND_RGB_ADD)


# ------------------------------------------------------------ parts of caves
def _rock(b: Brush, p: Palette, rng: random.Random, depth: int = 3, open_to: float = 0.0) -> None:
    """A cavern seen through arches of rock, darker the nearer they stand; ``open_to`` widens the arches."""
    far = mix(p.bottom, p.light, 0.3)
    b.fade(mix(p.bottom, p.top, 0.35), far)
    for k in range(depth):
        tone = mix(far, p.far, 0.34 + 0.6 * k / max(1, depth - 1))
        half = 104 + k * 13 + open_to
        cx = WIDTH / 2 + rng.uniform(-26, 26) * (1 - k / depth)
        crown = 14 + (depth - k) * 11
        outline = []
        for i in range(25):                                           # the mouth of the arch, from left to right
            a = math.pi * (1 - i / 24)
            jag = rng.uniform(-5, 5)
            outline.append((cx + math.cos(a) * (half + jag), FLOOR - math.sin(a) ** 0.6 * (FLOOR - crown) + jag))
        b.poly(tone, [(0, HEIGHT), (0, 0), (WIDTH, 0), (WIDTH, HEIGHT), (outline[-1][0], HEIGHT), *reversed(outline),
                      (outline[0][0], HEIGHT)])
        b.path(mix(tone, p.light, 0.22), outline, 0.7)
        for _ in range(26):                                           # facets catching a little light
            x, y = rng.uniform(0, WIDTH), rng.uniform(0, FLOOR)
            if abs(x - cx) < half and y > crown + 10:
                continue
            w, h = rng.uniform(4, 13), rng.uniform(3, 9)
            b.poly(mix(tone, p.light, rng.uniform(0.02, 0.09)), [(x, y), (x + w, y + h * 0.3), (x + w * 0.6, y + h)])
        for _ in range(9):                                            # stalactites along its edge
            x, y = rng.choice(outline[3:-3])
            length, w = rng.uniform(5, 17), rng.uniform(1.4, 3.4)
            b.poly(tone, [(x - w, y - 4), (x + w, y - 4), (x + rng.uniform(-0.6, 0.6), y + length)])


def _crystal(b: Brush, x: float, y: float, length: float, lean: float, p: Palette, glow: float = 1.0) -> None:
    """One hexagonal crystal growing out of (x, y): a lit face, a middle face and a dark one."""
    a = math.radians(lean)
    up, side = (math.sin(a), -math.cos(a)), (math.cos(a), math.sin(a))
    half = length * 0.13

    def at(along: float, across: float) -> Point:
        return (x + up[0] * along * length + side[0] * across * half,
                y + up[1] * along * length + side[1] * across * half)

    deep, body, pale = mix(p.light, p.top, 0.72), mix(p.light, p.bottom, 0.5), mix(p.light, WHITE, 0.35)
    body, pale = mix(deep, body, glow), mix(deep, pale, glow)
    b.poly(body, [at(0, -0.3), at(0.82, -0.3), at(1, 0.1), at(0.8, 0.45), at(0, 0.45)])
    b.poly(mix(body, pale, 0.55), [at(0, -1), at(0.76, -1), at(1, 0.1), at(0.82, -0.3), at(0, -0.3)])
    b.poly(deep, [at(0, 0.45), at(0.8, 0.45), at(1, 0.1), at(0.72, 1), at(0, 1)])
    b.line(pale, at(0.05, -0.3), at(0.82, -0.3), 0.5)
    b.line(pale, at(0.82, -0.3), at(1, 0.1), 0.5)


def _cluster(b: Brush, x: float, y: float, size: float, p: Palette, rng: random.Random, glow: float = 1.0,
             hang: bool = False) -> None:
    """A spray of crystals, the tall ones in the middle behind the short ones."""
    leans = sorted((rng.uniform(-46, 46) for _ in range(7)), key=abs)
    for lean in leans:
        length = size * (1.05 - abs(lean) / 80) * rng.uniform(0.8, 1.1)
        _crystal(b, x + lean * size * 0.006, y, length, 180 - lean if hang else lean, p, glow)


def _mushroom(b: Brush, x: float, y: float, height: float, p: Palette, rng: random.Random) -> Point:
    """A glowing mushroom as tall as a tree; returns the middle of its cap."""
    lean = rng.uniform(-0.12, 0.12) * height
    top, half = (x + lean, y - height), height * 0.42
    stem, cap = mix(p.light, (208, 196, 178), 0.6), mix(p.light, (70, 90, 150), 0.45)
    b.poly(shade(stem, 0.55), [(x - height * 0.07, y), (top[0] - height * 0.04, top[1]),
                               (top[0] + height * 0.04, top[1]),
                               (x + height * 0.07, y)])
    b.line(shade(stem, 0.8), (x - height * 0.025, y), (top[0] - height * 0.015, top[1]), height * 0.03)
    dome = [(top[0] + math.cos(a) * half, top[1] - math.sin(a) * height * 0.3)
            for a in (math.pi * k / 14 for k in range(15))]
    b.poly(shade(cap, 0.72), dome)
    b.poly(shade(cap, 0.95), [(top[0] + (px - top[0]) * 0.72 - half * 0.1, top[1] + (py - top[1]) * 0.84 - 0.4)
                              for px, py in dome])
    b.oval(mix(p.light, WHITE, 0.25), top[0], top[1], half, height * 0.055)                  # the glowing gills
    for k in range(-4, 5):
        b.line(shade(stem, 0.5), (top[0] + k * half * 0.2, top[1] - height * 0.02),
               (top[0] + k * half * 0.16, top[1] + height * 0.035), 0.4)
    for _ in range(5):
        u = rng.uniform(-0.7, 0.7)
        b.oval(mix(p.light, WHITE, 0.45), top[0] + u * half,
               top[1] - height * 0.22 * math.sqrt(1 - u * u) * rng.uniform(0.5, 1),
               height * 0.03, height * 0.02)
    return top


def _pool(b: Brush, p: Palette, rng: random.Random, y: float, tint: Colour) -> None:
    """Dark still water from ``y`` to the bottom, with what stands above it mirrored."""
    d, line = b.d, round(y * b.d)
    rows = b.s.get_height() - line
    above = b.s.subsurface((0, max(0, line - rows), b.s.get_width(), min(rows, line))).copy()
    b.s.blit(pygame.transform.flip(above, False, True), (0, line))
    b.wash(tint, 120, 0, y, WIDTH, HEIGHT - y)
    for _ in range(46):
        x, yy = rng.uniform(0, WIDTH), y + rng.random() ** 1.5 * (FLOOR + 6 - y)
        half = rng.uniform(3, 12) * (0.5 + (yy - y) / 40)
        b.line(mix(tint, p.light, rng.uniform(0.2, 0.5)), (x - half, yy), (x + half, yy), 0.5)
    b.line(mix(tint, p.light, 0.5), (0, y), (WIDTH, y), 1 / d)


def _ground(b: Brush, colour: Colour, rng: random.Random, top: float = 118.0) -> None:
    """A rough cave floor rising a little above the room's own."""
    pts = [(x, top + rng.uniform(-3, 3)) for x in range(0, int(WIDTH) + 12, 12)]
    b.poly(colour, [(0, HEIGHT), *pts, (WIDTH, HEIGHT)])
    b.path(mix(colour, WHITE, 0.12), pts, 0.7)
    for _ in range(18):
        x, r = rng.uniform(0, WIDTH), rng.uniform(2, 6)
        b.oval(shade(colour, rng.uniform(0.75, 1.2)), x, top + rng.uniform(1, 7), r, r * 0.5)


# ------------------------------------------------------------------- the caves
def crystal_cave(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Giant crystals standing and hanging in a cavern, lighting the rock around them."""
    _rock(b, p, rng, 3, 14)
    glows = []
    for x, y, size, hang in ((62, 122, 46, False), (112, 124, 30, False), (168, 124, 74, False), (224, 123, 38, False),
                             (272, 122, 58, False), (138, 22, 34, True), (240, 18, 42, True), (30, 14, 28, True)):
        middle = y + (size if hang else -size) * 0.45
        b.halo(x, middle, size * 1.1, shade(p.light, 0.34))
        _cluster(b, x, y, size, p, rng, 0.95 if size > 40 else 0.75, hang)
        glows.append((x, middle, size * 0.9))
    _ground(b, mix(p.far, p.near, 0.4), rng)
    for _ in range(16):
        _crystal(b, rng.uniform(6, 314), 121, rng.uniform(4, 10), rng.uniform(-35, 35), p, 0.8)
    b.veil(p, 0.26)
    return Interior(glows=tuple(glows), glow=p.light)


def sunken_lake(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """An underground lake: daylight falling through a hole in the roof, vines, a thin waterfall."""
    _rock(b, p, rng, 3, 20)
    sky, green = (206, 232, 214), (92, 148, 78)
    b.oval(sky, HOLE, 16, 34, 7)                                      # the hole in the roof
    b.oval(mix(sky, WHITE, 0.5), HOLE, 14.5, 26, 4.5)
    water_y = 96.0
    for k in range(9):                                                # pillars where drips met
        x, w = 16 + k * 37 + rng.uniform(-9, 9), rng.uniform(4, 9)
        if abs(x - HOLE) < 48 or abs(x - 264) < 16:
            continue
        tone = mix(p.far, p.bottom, rng.uniform(0.25, 0.6))
        b.poly(tone, [(x - w, 0), (x + w, 0), (x + w * 0.35, 46), (x + w * 0.5, 64), (x + w, water_y),
                      (x - w, water_y), (x - w * 0.5, 64), (x - w * 0.35, 46)])
        b.path(mix(tone, p.light, 0.25), [(x - w * 0.9, 2), (x - w * 0.3, 46), (x - w * 0.45, 64), (x - w * 0.9, 95)],
               0.7)
    fall = (260.0, 34.0, 8.0, water_y - 34)
    lip = mix(p.far, p.bottom, 0.8)                                   # the ledge it springs from
    b.poly(lip, [(236, 0), (318, 0), (318, 30), (286, 38), (268, 34), (258, 35), (244, 26)])
    b.path(mix(lip, p.light, 0.35), [(244, 26), (258, 35), (268, 34), (286, 38), (318, 30)], 0.8)
    b.rect(mix(p.light, sky, 0.45), *fall)
    for k in range(4):
        b.rect(mix(p.light, WHITE, 0.2 + 0.15 * k), 260.6 + k * 2, 34, 0.7, water_y - 34)
    b.oval(mix(p.light, WHITE, 0.5), 264, water_y, 13, 2.2)
    b.oval(mix(p.far, p.bottom, 0.5), HOLE, water_y + 1, 40, 5)       # a grassy island in the light
    b.oval(shade(green, 0.8), HOLE, water_y - 1.5, 34, 4)
    for _ in range(40):
        x = HOLE + rng.uniform(-30, 30)
        b.line(shade(green, rng.uniform(0.8, 1.3)), (x, water_y - 2),
               (x + rng.uniform(-2, 2), water_y - rng.uniform(4, 9)), 0.6)
    # a small tree, the only one down here
    b.line((96, 72, 52), (HOLE - 6, water_y - 3), (HOLE - 3, water_y - 26), 2.4)
    for side in (-1, 1):
        b.line((96, 72, 52), (HOLE - 4, water_y - 18), (HOLE - 4 + side * 9, water_y - 30), 1.4)
    for k in range(60):                                               # its crown, lighter towards the sun
        x, y = rng.gauss(0, 8.5), rng.gauss(0, 4.4)
        b.disc(shade(green, 0.72 + 0.6 * k / 60 - 0.02 * y), HOLE - 3 + x, water_y - 33 + y, rng.uniform(1.6, 3.4))
    _pool(b, p, rng, water_y, mix(p.top, p.light, 0.14))
    for dx, reach in ((-30, 30), (-22, 46), (23, 38), (32, 24), (-14, 20)):        # vines round the hole
        pts = [(HOLE + dx + math.sin(k * 0.9 + dx) * 1.2, 15 + reach * k / 9) for k in range(10)]
        b.path(shade(green, 0.65), pts, 0.8)
        for px, py in pts[1:]:
            b.oval(shade(green, 0.95), px + 1.2, py, 1.6, 0.8)
    b.veil(p, 0.2)
    b.beam(sky, 34, [(HOLE - 28, 14), (HOLE + 28, 14), (HOLE + 56, HEIGHT), (HOLE - 56, HEIGHT)])
    b.beam(sky, 26, [(HOLE - 16, 14), (HOLE + 16, 14), (HOLE + 30, HEIGHT), (HOLE - 30, HEIGHT)])
    return Interior(falls=(fall,), water=((0.0, water_y + 2, WIDTH, 30.0),), steam=((264, water_y, 3.0),),
                    glows=((HOLE, water_y - 14, 46),), glow=sky)


def hot_springs(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Steaming pools on terraces of pale stone, under mushrooms as tall as trees."""
    _rock(b, p, rng, 3, 10)
    caps = [(*_mushroom(b, x, y, height, p, rng), height * 0.8) for x, y, height in (
        (26, 110, 62), (60, 112, 34), (286, 108, 70), (252, 110, 40), (310, 112, 36), (112, 70, 26), (214, 66, 22))]
    stone, water = (196, 176, 150), mix(p.light, (84, 190, 206), 0.45)
    steam, pools = [], []
    for k, (cx, y, half) in enumerate(((164, 66, 30), (128, 78, 34), (204, 82, 36), (150, 94, 46), (226, 101, 44),
                                       (92, 105, 46), (170, 113, 62))):
        tone = mix(stone, p.bottom, 0.5 - 0.04 * k)
        b.poly(shade(tone, 0.72), [(cx - half, y), (cx + half, y), (cx + half * 0.94, y + 22),
                                   (cx - half * 0.94, y + 22)])
        for i in range(int(half)):                                    # limestone run down the edge in ribs
            x = cx - half + 2 * i + 1
            b.line(shade(tone, rng.uniform(0.66, 0.95)), (x, y), (x, y + rng.uniform(8, 20)), 1.2)
        b.oval(mix(tone, WHITE, 0.25), cx, y, half, 5)
        b.oval(shade(water, 0.8), cx, y, half - 2.5, 3.8)
        b.oval(mix(water, WHITE, 0.3), cx - half * 0.2, y - 0.8, half * 0.5, 1.4)
        pools.append((cx - half * 0.7, y - 2.0, half * 1.4, 4.0))
        steam.append((cx + rng.uniform(-0.3, 0.3) * half, y, 4.5))
    _ground(b, mix(p.far, p.near, 0.4), rng, 122)
    b.veil(p, 0.22)
    return Interior(glows=tuple(caps), steam=tuple(steam), water=tuple(pools), glow=p.light)


def quarry_works(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The old diggings: a guardian half carved out of the rock, props and planks, a cart on its rails, lamps."""
    _rock(b, p, rng, 2, 26)
    stone = mix((150, 134, 118), p.bottom, 0.25)
    hew, lit, dark = shade(stone, 0.8), shade(stone, 1.12), shade(stone, 0.52)
    # the giant: head, shoulders and folded hands, still joined to the cliff
    b.poly(hew, [(96, FLOOR), (102, 84), (122, 70), (140, 66), (180, 66), (198, 70), (218, 84), (224, FLOOR)])
    b.poly(shade(stone, 0.92), [(134, 68), (132, 34), (142, 20), (160, 16), (178, 20), (188, 34), (186, 68), (160, 76)])
    b.poly(lit, [(138, 34), (146, 23), (160, 19), (160, 34)])
    b.poly(dark, [(136, 40), (156, 43), (156, 47), (138, 46)])
    b.poly(dark, [(184, 40), (164, 43), (164, 47), (182, 46)])
    b.poly(lit, [(157, 42), (163, 42), (166, 56), (154, 56)])
    b.rect(dark, 149, 61, 22, 2)
    for y in (84, 96, 108):
        b.path(dark, [(106, y + 8), (130, y), (160, y + 5), (190, y), (214, y + 8)], 0.8)
    b.poly(lit, [(138, 104), (160, 98), (182, 104), (180, 114), (140, 114)])
    for x in range(144, 180, 6):
        b.line(dark, (x, 102), (x, 113), 0.6)
    for _ in range(46):                                               # chisel marks
        x, y = rng.uniform(100, 220), rng.uniform(70, 126)
        b.line(shade(stone, rng.uniform(0.6, 1.05)), (x, y), (x + 3, y + 2), 0.5)
    plank, post = shade(WOOD, 0.9), shade(WOOD, 0.7)                  # scaffolding round it
    for x in (88, 118, 204, 234):
        b.line(post, (x, 12), (x, FLOOR), 2.2)
        b.line(shade(post, 1.4), (x - 0.7, 12), (x - 0.7, FLOOR), 0.5)
    for y, x0, x1 in ((88, 82, 124), (58, 82, 124), (72, 198, 240), (40, 198, 240)):
        b.rect(plank, x0, y, x1 - x0, 2.4)
        b.rect(shade(plank, 0.6), x0, y + 2.4, x1 - x0, 0.8)
        b.line(post, (x0 + 6, y + 3), (x1 - 6, y + 28), 1.0)
    for x, y in ((98, 60), (222, 42)):                                # hoists with blocks in their slings
        b.line(shade(PAPER, 0.5), (x, 12), (x, y + 10), 0.6)
        b.poly(shade(stone, 0.95), [(x - 6, y + 13), (x + 5, y + 11), (x + 7, y + 20), (x - 5, y + 22)])
        b.path(shade(PAPER, 0.5), [(x - 5, y + 22), (x, y + 9), (x + 6, y + 20)], 0.5)
    for x in (34, 286):                                               # tunnel mouths held up by props
        b.poly(shade(p.near, 0.7), [(x - 22, FLOOR), (x - 20, 78), (x - 10, 70), (x + 10, 70), (x + 20, 78),
                                    (x + 22, FLOOR)])
        for side in (-1, 1):
            b.line(plank, (x + side * 21, FLOOR), (x + side * 18, 74), 4)
        b.rect(shade(plank, 1.15), x - 24, 70, 48, 5)
        for k in range(1, 4):
            b.frame(shade(p.near, 1.2), x - 20 + 4 * k, 78 + 5 * k, 40 - 8 * k, 60, 1)
    b.rect(shade(BRONZE, 0.6), 0, 124.5, WIDTH, 1)                    # the rails, and a cart of stone
    for x in range(4, 320, 10):
        b.rect(shade(WOOD, 0.5), x, 125.5, 5, 2)
    for x in (66, 256):
        for k in range(7):
            b.disc(shade(stone, rng.uniform(0.7, 1.1)), x - 10 + k * 3.4, 106 - rng.uniform(0, 3), 3.4)
        b.poly(shade(WOOD, 0.75), [(x - 16, 106), (x + 16, 106), (x + 12, 120), (x - 12, 120)])
        b.line(shade(BRONZE, 0.9), (x - 16, 106), (x + 16, 106), 1.4)
        for dx in (-7, 7):
            b.disc(shade(BRONZE, 0.5), x + dx, 121.5, 3.4)
            b.disc(shade(BRONZE, 0.9), x + dx, 121.5, 1.2)
    b.veil(p, 0.28)
    lamps = ((88, 50, 22), (234, 34, 22), (34, 84, 20), (286, 84, 20), (118, 80, 18))
    for x, y, _ in lamps:
        b.line(shade(BRONZE, 0.6), (x, y - 8), (x, y - 3), 0.5)
        b.rect(FLAME, x - 1.6, y - 3, 3.2, 5)
        b.frame(shade(BRONZE, 0.5), x - 2, y - 3.4, 4, 5.8, 0.6)
    return Interior(lamps=lamps)


def smelter(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The heart of the forge: a furnace like a temple gate, a crucible pouring into a channel of bright metal."""
    _rock(b, p, rng, 2, 26)
    b.wash((120, 40, 14), 60)
    brick, hot, iron = (118, 66, 48), (255, 176, 70), (92, 84, 90)
    b.halo(160, 92, 130, (70, 26, 8))
    b.poly(shade(brick, 0.8), [(104, FLOOR), (112, 44), (126, 28), (194, 28), (208, 44), (216, FLOOR)])
    for k in range(12):                                               # courses of brick
        y = 34 + k * 8
        half = 48 + k * 0.8
        b.line(shade(brick, 0.5), (160 - half, y), (160 + half, y), 0.6)
        for i in range(11):
            x = 160 - half + (i + 0.5 * (k % 2)) * half / 5
            b.line(shade(brick, 0.5), (x, y), (x, y + 8), 0.5)
    b.poly(shade(iron, 1.1), [(104, 46), (112, 34), (208, 34), (216, 46)])
    b.rect(shade(brick, 0.7), 136, 0, 48, 34)                         # the chimney
    b.rect(shade(iron, 1.2), 133, 20, 54, 4)
    for r, tone in ((27, shade(brick, 1.2)), (23, (150, 40, 14)), (19, (236, 96, 26)), (14, hot), (8, (255, 232, 170))):
        b.disc(tone, 160, 100, r)
        b.rect(tone, 160 - r, 100, 2 * r, 30)
    for dx in (-14, -5, 5, 14):                                       # the grate
        b.line(shade(iron, 0.7), (160 + dx, 80), (160 + dx, FLOOR), 1.4)
    b.line(shade(iron, 0.7), (136, 104), (184, 104), 1.4)
    # the crucible on its chains, tipped, and the channel it fills
    for x in (246, 274):
        b.line(shade(iron, 0.9), (x, 0), (x, 52), 1)
        for k in range(13):
            b.oval(shade(iron, 1.4), x, 3 + k * 4, 1.1, 1.7, 0.5)
    b.poly(shade(iron, 0.9), [(238, 50), (282, 58), (272, 84), (250, 80)])
    b.poly(shade(iron, 1.5), [(238, 50), (282, 58), (281, 61), (239, 53)])
    b.oval(hot, 258, 54, 18, 2.6)
    molten = (236.0, 52.0, 4.0, 60.0)
    b.rect(hot, *molten)
    b.poly((112, 44, 24), [(0, 112), (WIDTH, 112), (WIDTH, 119), (0, 119)])
    b.rect((226, 120, 44), 0, 114.6, WIDTH, 1.2)
    b.rect(shade(brick, 0.5), 0, 119, WIDTH, 12)
    b.rect(shade(brick, 0.9), 0, 110, WIDTH, 2.4)
    # the smith's corner: bellows, anvil, tools on the wall
    b.poly(shade(WOOD, 0.8), [(34, 84), (72, 76), (72, 102), (34, 94)])
    for k in range(4):
        b.line(shade(WOOD, 0.45), (40 + k * 8, 83 - k * 1.6), (40 + k * 8, 95 + k * 1.6), 0.8)
    b.line(shade(iron, 1.2), (72, 89), (104, 96), 2.2)
    b.poly(shade(iron, 1.2), [(46, 102), (82, 102), (76, 106), (68, 107), (70, 112), (56, 112), (58, 107), (50, 106)])
    b.rect(shade(iron, 0.7), 24, 34, 60, 1.6)
    for k, tool in enumerate(("hammer", "tongs", "blade", "hammer", "tongs", "blade")):
        x = 29 + k * 10
        b.line(shade(WOOD, 0.8) if tool == "hammer" else shade(iron, 1.5), (x, 36), (x, 56), 1.2)
        if tool == "hammer":
            b.rect(shade(iron, 1.4), x - 3.5, 53, 7, 5)
        elif tool == "tongs":
            b.oval(shade(iron, 1.5), x, 58, 2.4, 4, 0.9)
        else:
            b.poly(shade(iron, 1.9), [(x - 1.5, 44), (x + 1.5, 44), (x + 1.5, 62), (x, 66), (x - 1.5, 62)])
    b.veil(p, 0.22)
    b.halo(160, 104, 60, (110, 46, 12))
    b.halo(238, 112, 44, (120, 56, 16))
    return Interior(lamps=((160, 104, 62), (238, 112, 34), (258, 54, 26)), sparks=((160, 96, 34), (238, 112, 12)),
                    molten=(molten,), steam=((246, 110, 2.5),))


def frozen_fall(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """A waterfall stopped in mid-air: curtains of blue ice, pillars of frost, light from deep inside."""
    _rock(b, p, rng, 3, 18)
    ice, pale = mix(p.light, p.bottom, 0.35), mix(p.light, WHITE, 0.45)
    b.halo(170, 66, 110, shade(p.light, 0.3))
    for fold in range(3):                                             # three curtains of ice, one before the other
        top, left, right = 10 + fold * 24, 96 + fold * 12 - 10 * (fold == 2), 246 - fold * 16 + 18 * (fold == 2)
        x = left
        while x < right:
            w = rng.uniform(5, 12)
            foot = 122 - rng.uniform(0, 26) * (fold != 2)
            tone = mix(ice, p.bottom, rng.uniform(0.1, 0.5) - 0.08 * fold)
            b.poly(tone, [(x, top), (x + w, top), (x + w * 0.9, foot - 8), (x + w * 0.5, foot),
                          (x + w * 0.1, foot - 8)])
            b.line(mix(tone, pale, 0.65), (x + w * 0.28, top), (x + w * 0.32, foot - 7), w * 0.1)
            b.line(shade(tone, 0.78), (x + w * 0.85, top), (x + w * 0.78, foot - 8), w * 0.12)
            x += w * 0.82
        lip = [(left - 4 + (right - left + 8) * k / 14, top - rng.uniform(1, 4)) for k in range(15)]   # a ledge of snow
        b.poly(mix(ice, WHITE, 0.42), [*lip, *((x, top + rng.uniform(1, 6)) for x, _ in reversed(lip))])
    for x, w in ((28, 11), (64, 7), (282, 12), (304, 8)):             # pillars frozen from roof to floor
        tone = mix(ice, p.bottom, 0.45)
        b.poly(tone, [(x - w, 0), (x + w, 0), (x + w * 0.4, 52), (x + w * 0.5, 80), (x + w * 1.1, FLOOR),
                      (x - w * 1.1, FLOOR), (x - w * 0.5, 80), (x - w * 0.4, 52)])
        b.path(mix(tone, pale, 0.7), [(x - w * 0.6, 0), (x - w * 0.2, 52), (x - w * 0.28, 80), (x - w * 0.7, FLOOR)],
               w * 0.16)
        for y in (24, 58, 92):
            b.path(shade(tone, 0.8), [(x - w * 0.6, y), (x, y + 2), (x + w * 0.6, y)], 0.5)
    for _ in range(34):                                               # icicles
        x, length, w = rng.uniform(4, 316), rng.uniform(5, 24), rng.uniform(1, 2.4)
        b.poly(mix(ice, p.bottom, 0.3), [(x - w, 6), (x + w, 6), (x, 8 + length)])
        b.line(pale, (x - w * 0.3, 7), (x, 6 + length), 0.35)
    _ground(b, mix(ice, WHITE, 0.25), rng, 121)
    for x in (84, 262, 130):
        _cluster(b, x, 121, 16, p, rng, 0.8)
    b.veil(p, 0.28)
    return Interior(glows=((170, 60, 60), (148, 96, 40), (210, 92, 44)), glow=p.light)


# -------------------------------------------------------------- parts of halls
def _columns(b: Brush, p: Palette, at: Sequence[float], width: float = 7, colour: Colour = RED, top: float = 8) -> None:
    """Lacquered round columns on stone feet, with gilded bands and carved brackets under the beam."""
    for x in at:
        for k in range(7):
            u = (k + 0.5) / 7
            b.rect(shade(colour, 0.42 + 0.7 * math.sin(math.pi * min(1, u * 1.15)) ** 1.2),
                   x - width / 2 + k * width / 7,
                   top, width / 7 + 0.3, FLOOR - top)
        for y in (top + 14, FLOOR - 12):
            b.rect(shade(GOLD, 0.75), x - width / 2 - 0.4, y, width + 0.8, 2)
        b.rect(mix((120, 116, 120), p.bottom, 0.3), x - width * 0.8, FLOOR - 4, width * 1.6, 8)
        for step in range(3):
            half = width * (0.75 + 0.5 * step)
            b.rect(shade((44, 92, 88) if step % 2 else GOLD, 0.62), x - half, top + 6 - 3 * step, 2 * half, 2.6)


def _beams(b: Brush, colour: Colour = RED, top: float = 8) -> None:
    """The painted beam under the ceiling: lacquer, with a band of green and gold."""
    b.rect(shade(colour, 0.5), 0, 0, WIDTH, top + 7)
    b.rect(shade((38, 84, 82), 0.8), 0, top + 1, WIDTH, 4)
    for x in range(0, 320, 10):
        b.poly(shade(GOLD, 0.62), [(x, top + 3), (x + 2.5, top + 1.6), (x + 5, top + 3), (x + 2.5, top + 4.4)])
    for y in (top + 0.4, top + 5):
        b.rect(shade(GOLD, 0.7), 0, y, WIDTH, 0.7)


def _wainscot(b: Brush, colour: Colour) -> None:
    """Panelling along the foot of the wall."""
    b.rect(shade(colour, 0.62), 0, 110, WIDTH, 70)
    b.rect(shade(colour, 1.0), 0, 109, WIDTH, 1.6)
    for x in range(0, 320, 16):
        b.frame(shade(colour, 0.42), x + 2, 113, 12, 12, 0.7)


def _lattice(b: Brush, x: float, y: float, w: float, h: float, light: Colour, wood: Colour, step: float = 4.0) -> None:
    """A paper window in a wooden lattice."""
    b.rect(light, x, y, w, h)
    for k in range(1, max(2, round(w / step))):
        b.rect(wood, x + k * w / max(2, round(w / step)) - 0.25, y, 0.5, h)
    for k in range(1, max(2, round(h / step))):
        b.rect(wood, x, y + k * h / max(2, round(h / step)) - 0.25, w, 0.5)
    b.frame(shade(wood, 0.8), x - 1, y - 1, w + 2, h + 2, 1.3)


def _lantern(b: Brush, x: float, y: float, size: float = 1.0, colour: Colour = (226, 74, 48),
             cord: float = 12.0) -> None:
    """A hanging lantern, lit."""
    b.line(shade(GOLD, 0.6), (x, y - 4 * size - cord), (x, y - 3 * size), 0.5)
    b.oval(colour, x, y, 4.2 * size, 4 * size)
    b.oval(mix(colour, (255, 214, 130), 0.6), x, y, 2.2 * size, 3 * size)
    for dy in (-4, 3.2):
        b.rect(shade(GOLD, 0.85), x - 2 * size, y + dy * size, 4 * size, 0.9 * size)
    b.line(shade(GOLD, 0.8), (x, y + 4 * size), (x, y + 8 * size), 0.6)


def _candle(b: Brush, x: float, y: float, height: float = 5.0) -> None:
    b.rect((226, 208, 176), x - 0.8, y - height, 1.6, height)
    b.oval(FLAME, x, y - height - 1.6, 0.8, 1.6)


def _jar(b: Brush, x: float, y: float, size: float, colour: Colour) -> None:
    """A glazed jar with a cloth lid, standing at (x, y)."""
    side = [(0.2, 0.0), (0.3, 0.14), (0.37, 0.34), (0.38, 0.52), (0.32, 0.7), (0.2, 0.82), (0.18, 0.92)]
    for share, tone in ((1.0, 0.55), (0.72, 0.78), (0.36, 1.0)):      # dark at the edge, lit on the belly
        left = [(x - u * size * share - size * 0.06 * (1 - share), y - v * size) for u, v in side]
        right = [(x + u * size * share - size * 0.1 * (1 - share), y - v * size) for u, v in reversed(side)]
        b.poly(shade(colour, tone), [*left, *right])
    b.rect(shade((180, 60, 46), 0.72), x - size * 0.21, y - size * 0.99, size * 0.42, size * 0.12, size * 0.05)
    b.line(shade(PAPER, 0.7), (x - size * 0.19, y - size * 0.86), (x + size * 0.19, y - size * 0.86), 0.5)


def _scroll_shelf(b: Brush, x: float, y: float, w: float, rng: random.Random, wood: Colour) -> None:
    """One shelf, twelve high: scrolls stacked with their ends to the room, or books lying and standing."""
    b.rect(shade(wood, 0.28), x, y, w, 12)
    at = x + 1
    while at < x + w - 5:
        kind = rng.random()
        if kind < 0.5:                                                # a pyramid of rolled scrolls
            count = rng.randint(2, 4)
            for row in range(min(3, count)):
                for i in range(count - row):
                    if at + (i + 0.5 + row / 2) * 3.4 > x + w - 2:
                        continue
                    cx, cy = at + (i + 0.5 + row / 2) * 3.4, y + 10.2 - row * 3
                    b.disc(shade(PAPER, rng.uniform(0.55, 0.8)), cx, cy, 1.65)
                    b.disc(shade(rng.choice((RED, WOOD, (50, 86, 96))), 0.75), cx, cy, 0.7)
            at += count * 3.4 + 1
        elif kind < 0.85:                                             # books standing
            for _ in range(rng.randint(3, 6)):
                if at > x + w - 3:
                    break
                height = rng.uniform(6.5, 9.5)
                tone = shade(rng.choice(((134, 52, 42), (54, 88, 98), (150, 118, 62), (74, 96, 64), (92, 66, 96))),
                             0.72)
                b.rect(tone, at, y + 11.6 - height, 1.9, height)
                b.rect(shade(PAPER, 0.62), at + 0.3, y + 13 - height, 1.2, 1.6)
                at += 2.1
            at += 1
        else:                                                         # a vase, or a gap
            if at < x + w - 8:
                _jar(b, at + 3.5, y + 11.6, 7, rng.choice(((70, 116, 120), (160, 104, 66))))
            at += 8
    b.rect(shade(wood, 0.95), x, y + 11.4, w, 1.4)


# ------------------------------------------------------------------- the halls
def scroll_library(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Shelves of scrolls and books to the ceiling, a reader's round window."""
    b.fade((52, 36, 32), (84, 54, 40))
    for x, w in ((10, 58), (76, 58), (202, 58), (268, 46)):
        for k in range(8):
            _scroll_shelf(b, x, 17 + k * 12.6, w, rng, WOOD)
        for dx in (-2, w):
            b.rect(shade(WOOD, 0.72), x + dx, 14, 2, FLOOR - 10)
        b.rect(shade(WOOD, 0.9), x - 3, 12, w + 6, 3)
    night = (40, 56, 92)                                              # the round window over the reading desk
    b.rect(shade(PAPER, 0.34), 136, 15, 64, 115)
    b.disc(shade(WOOD, 0.8), 168, 54, 27)
    b.disc(night, 168, 54, 24)
    b.disc((236, 228, 196), 176, 44, 6)
    for k, (x, y, r) in enumerate(((150, 70, 15), (170, 76, 18), (186, 70, 13))):
        b.poly(shade((52, 76, 104), 0.9 + 0.1 * k), [(x - r, 74), (x, y - r * 1.1), (x + r, 74)])
    b.disc(shade(WOOD, 0.55), 168, 54, 25.5, 3)
    b.poly(shade(PAPER, 0.34), [(140, 74), (196, 74), (196, 84), (140, 84)])
    for dx in (-8, 8):
        b.line(shade(WOOD, 0.55), (168 + dx, 31), (168 + dx, 74), 0.7)
    b.line(shade(WOOD, 0.55), (144, 54), (192, 54), 0.7)
    b.rect(shade(WOOD, 0.95), 142, 100, 52, 3)
    for x in (146, 187):
        b.rect(shade(WOOD, 0.7), x, 103, 3, 25)
    b.poly(shade(PAPER, 0.85), [(156, 100), (158, 97), (168, 98.4), (178, 97), (180, 100)])
    _candle(b, 187, 100, 6)
    b.veil(p, 0.28)
    lamps = ((72, 38, 22), (265, 38, 22), (168, 20, 18))
    for x, y, _ in lamps:
        _lantern(b, x, y, 0.85, (214, 128, 60))
    return Interior(lamps=(*lamps, (187, 92, 14)))


def sealed_archive(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Cabinets of a thousand little drawers on either side of a round door bound with jade."""
    b.fade((40, 46, 52), (66, 64, 62))
    wood = (104, 74, 54)
    for x0, columns in ((10, 12), (206, 12)):
        b.rect(shade(wood, 0.5), x0 - 3, 14, columns * 8.6 + 6, 116)
        for i in range(columns):
            for k in range(13):
                x, y = x0 + i * 8.6, 18 + k * 8.4
                tone = shade(wood, rng.uniform(0.72, 0.95))
                if rng.random() < 0.06:                               # one left open, its papers showing
                    b.rect(shade(wood, 0.2), x, y, 7.6, 7.4)
                    b.rect(shade(PAPER, 0.7), x + 1, y + 2, 5.6, 2.4)
                    b.rect(shade(wood, 1.15), x - 0.5, y + 4, 8.6, 4)
                else:
                    b.rect(tone, x, y, 7.6, 7.4)
                    b.line(shade(tone, 1.3), (x, y), (x + 7.6, y), 0.4)
                    b.rect(shade(PAPER, 0.62), x + 2.2, y + 1.6, 3.2, 1.8)
                b.disc(shade(GOLD, 0.8), x + 3.8, y + 5.4, 0.8)
        b.rect(shade(wood, 1.1), x0 - 5, 12, columns * 8.6 + 10, 3)
    b.rect((70, 72, 78), 118, 8, 84, 122)                             # the vault
    for k in range(13):
        for i in range(8):
            b.frame((50, 52, 58), 112 + i * 12 + 6 * (k % 2), 8 + k * 9.4, 12, 9.4, 0.5)
    jade = (70, 168, 126)
    b.disc((44, 44, 50), 160, 76, 37)
    b.disc(shade(BRONZE, 0.62), 160, 76, 34)
    b.disc(shade(BRONZE, 0.95), 160, 76, 34, 2.4)
    for k in range(16):
        a = k * math.tau / 16
        b.disc(shade(GOLD, 0.95), 160 + math.cos(a) * 29.5, 76 + math.sin(a) * 29.5, 1.7)
    b.disc(shade(BRONZE, 0.42), 160, 76, 24)
    b.line(shade(BRONZE, 0.95), (160, 44), (160, 108), 1)
    for k in range(8):                                                # cloud scrolls cast in the bronze
        a = k * math.tau / 8 + 0.2
        b.disc(shade(BRONZE, 0.85), 160 + math.cos(a) * 17, 76 + math.sin(a) * 17, 4.4, 1)
        b.disc(shade(BRONZE, 0.85), 160 + math.cos(a + 0.22) * 14.5, 76 + math.sin(a + 0.22) * 14.5, 2, 0.8)
    b.disc(shade(jade, 0.7), 160, 76, 9.5)
    b.disc(jade, 159.4, 75.4, 8)
    b.disc(shade(jade, 0.5), 160, 76, 3)
    for side in (-1, 1):                                              # chains across it
        for k in range(12):
            u = k / 11
            b.oval(shade((120, 120, 128), 0.9), 160 + side * (12 + 34 * u),
                   76 + side * (6 + 26 * u) - 5 * math.sin(math.pi * u),
                   2.1, 1.3, 0.8)
    b.veil(p, 0.28)
    lamps = ((122, 36, 20), (198, 36, 20))
    for x, y, _ in lamps:
        _lantern(b, x, y, 0.85, (120, 178, 150))
    return Interior(lamps=lamps, glows=((160, 76, 34),), glow=(96, 220, 168))


def kitchen(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The monks' kitchen: a long brick stove with steaming woks, shelves of crocks, everything hung from the beams."""
    b.fade((74, 50, 38), (124, 88, 60))
    _wainscot(b, (116, 78, 52))
    brick, iron = (150, 88, 64), (52, 50, 56)
    # shelves of jars and bowls
    for x0, w in ((14, 78), (236, 72)):
        for y in (34, 54):
            at = x0 + 5
            while at < x0 + w - 4:
                if rng.random() < 0.6:
                    _jar(b, at + 2, y, rng.uniform(8, 13),
                         rng.choice(((70, 110, 120), (168, 112, 70), (190, 176, 150), (96, 70, 60))))
                else:                                                 # a stack of bowls
                    for k in range(rng.randint(2, 4)):
                        b.oval(shade((206, 214, 214), 0.9 - 0.06 * k), at + 2, y - 1.4 - 1.7 * k, 4.2, 1.5)
                at += 11
            b.rect(shade(WOOD, 0.9), x0, y, w, 2)
            b.rect(shade(WOOD, 0.5), x0, y + 2, w, 0.8)
    # the hood and the stove
    b.poly(shade((150, 128, 104), 0.72), [(112, 62), (132, 28), (132, 0), (188, 0), (188, 28), (208, 62)])
    b.poly(shade((150, 128, 104), 0.9), [(112, 62), (132, 28), (148, 28), (136, 62)])
    b.rect(shade(WOOD, 0.8), 108, 61, 104, 4)
    b.rect(shade(brick, 0.72), 86, 92, 148, 38)
    for k in range(5):
        for i in range(17):
            b.frame(shade(brick, 0.52), 82 + i * 9 + 4.5 * (k % 2), 93 + k * 7, 9, 7, 0.5)
    b.rect(shade((176, 160, 140), 0.8), 82, 88, 156, 5)
    woks = (108, 160, 212)
    for x in woks:
        b.rect((40, 16, 10), x - 9, 106, 18, 18, 8)
        for _ in range(16):                                           # a bed of embers
            b.disc(shade(EMBER, rng.uniform(0.5, 0.95)), x + rng.uniform(-6.5, 6.5), 121 + rng.uniform(-2, 2), 1.5)
        b.poly(iron, [(x - 18, 80), (x + 18, 80), (x + 11, 89), (x - 11, 89)])
        b.oval(shade(iron, 1.5), x, 80, 18, 3)
        b.oval((188, 150, 96), x, 80, 15, 2)
        for side in (-1, 1):
            b.disc(shade(iron, 1.4), x + side * 18.5, 80, 2.2, 0.8)
    for k in range(3):                                                # bamboo steamers, piled by the stove
        b.rect(shade((206, 168, 104), 0.95 - 0.08 * k), 126, 82 - 6.4 * k - 1, 16, 6)
        b.line(shade((140, 104, 60), 0.9), (126, 84 - 6.4 * k), (142, 84 - 6.4 * k), 0.5)
    b.oval(shade((206, 168, 104), 1.05), 134, 67, 8.4, 2.4)
    # hung from the beam: pans, garlic, peppers, a ladle, a ham
    b.rect(shade(WOOD, 0.62), 0, 12, WIDTH, 3)
    for x, what in ((100, "pan"), (116, "garlic"), (204, "pepper"), (218, "pan"), (230, "ladle"), (6, "garlic"),
                    (94, "pepper"), (312, "ham")):
        b.line(shade(WOOD, 0.4), (x, 15), (x, 24), 0.5)
        if what == "pan":
            b.line(iron, (x, 22), (x, 32), 1.2)
            b.disc(shade(iron, 1.25), x, 37, 6)
            b.disc(shade(iron, 0.8), x, 37, 4.6)
        elif what == "ladle":
            b.line(shade(BRONZE, 0.95), (x, 22), (x, 40), 1)
            b.disc(shade(BRONZE, 0.95), x, 42, 3)
        elif what == "ham":
            b.oval((150, 70, 56), x, 33, 5, 9)
            b.oval((196, 120, 96), x - 1.4, 31, 2, 5)
        else:
            for k in range(7):
                tone = (226, 214, 196) if what == "garlic" else (196, 44, 34)
                b.oval(shade(tone, rng.uniform(0.8, 1)), x + (1.6 if k % 2 else -1.6), 25 + k * 2.8, 2,
                       1.7 if what == "garlic" else 2.6)
    # the table: cabbages, a chopping board, a cleaver
    b.rect(shade(WOOD, 1.0), 22, 98, 50, 3)
    for x in (26, 65):
        b.rect(shade(WOOD, 0.7), x, 101, 3, 28)
    for x in (30, 38, 34):
        b.oval((120, 158, 84), x, 94.5, 4.6, 3.8)
        b.oval((184, 206, 140), x - 1, 93.6, 2.2, 2.2)
    b.rect(shade((206, 168, 104), 0.9), 46, 96, 16, 2)
    b.poly((176, 182, 190), [(50, 90), (59, 90), (59, 96), (50, 96)])
    _lattice(b, 254, 70, 40, 20, (238, 208, 150), shade(WOOD, 0.6), 5)
    b.veil(p, 0.22)
    return Interior(lamps=tuple((x, 117, 22) for x in woks), steam=tuple((x, 78, 4.0) for x in (*woks, 134)),
                    sparks=((160, 112, 12),))


def founders_shrine(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The nun Lan Yue in stone, the first block of the monastery on her back, over tiers of candles."""
    b.fade((58, 24, 30), (112, 46, 36))
    _beams(b)
    stone, gold = (176, 172, 160), shade(GOLD, 0.85)
    b.rect(shade((40, 70, 74), 0.6), 112, 15, 96, 115)                # her niche
    for r, tone in ((40, shade(GOLD, 0.5)), (37, shade(GOLD, 0.72)), (33, shade((44, 84, 84), 0.75))):
        b.disc(tone, 160, 54, r)
    for k in range(24):                                               # rays carved round her head
        a = k * math.tau / 24
        b.line(shade(GOLD, 0.62), (160 + math.cos(a) * 24, 54 + math.sin(a) * 24),
               (160 + math.cos(a) * 34, 54 + math.sin(a) * 34), 0.8)
    b.poly(shade(stone, 0.5), [(147, 30), (181, 26), (186, 50), (151, 53)])                     # the first stone
    b.poly(shade(stone, 0.7), [(147, 30), (181, 26), (179, 23), (149, 26)])
    b.poly(shade(stone, 0.66), [(142, 98), (146, 58), (154, 48), (170, 48), (178, 60), (182, 98)])  # robe
    b.poly(shade(stone, 0.92), [(145, 98), (148, 60), (155, 50), (162, 50), (158, 98)])
    for k in range(4):
        b.path(shade(stone, 0.45), [(150 + k * 8, 62), (152 + k * 7, 80), (149 + k * 8.4, 97)], 0.7)
    b.oval(shade(stone, 0.9), 158, 42, 7, 8)                          # face, hood, closed eyes
    b.path(shade(stone, 0.6), [(150, 46), (150, 36), (158, 31.5), (167, 36), (168, 48)], 2.6)
    for dx in (-3, 2.6):
        b.line(shade(stone, 0.4), (157 + dx - 1.4, 42), (157 + dx + 1.4, 42.4), 0.6)
    b.line(shade(stone, 0.5), (155.5, 46.4), (159.5, 46.4), 0.5)
    b.oval(shade(stone, 0.98), 154, 70, 6, 3.4)                       # hands held together
    _columns(b, p, (106, 214), 8)
    for side in (-1, 1):                                              # drapes, and strings of folded charms
        x = 160 + side * 72
        for k in range(6):
            b.poly(shade((164, 46, 40), 0.55 + 0.12 * (k % 3)), [(x - 18 + k * 6, 14), (x - 12 + k * 6, 14),
                                                                 (x - 14 + k * 6 - side * 3, 70),
                                                                 (x - 19 + k * 6 - side * 3, 68)])
        b.rect(gold, x - 20, 13, 40, 2)
        for row in range(3):
            for k in range(5):
                cx = x + side * 24 + (k - 2) * 8
                if 10 < cx < 310 and abs(cx - 160) > 60:
                    b.rect(shade((232, 196, 92), 0.82), cx - 1.8, 32 + row * 26, 3.6, 9)
                    b.line((186, 44, 34), (cx, 34 + row * 26), (cx, 39 + row * 26), 0.8)
    lamps = []
    for tier, (half, y) in enumerate(((34, 98), (48, 106), (62, 114))):
        b.rect(shade(RED, 0.8 - 0.1 * tier), 160 - half, y, 2 * half, 9)
        b.rect(gold, 160 - half, y, 2 * half, 1.2)
        for k in range(5 + 2 * tier):
            x = 160 - half + 6 + k * (2 * half - 12) / (4 + 2 * tier)
            _candle(b, x, y, 3.5 + rng.uniform(0, 3))
            if k % 2 == 0:
                lamps.append((x, y - 6, 11))
    for x in (124, 196):                                              # bowls of peaches
        b.oval(shade(BRONZE, 0.9), x, 97, 8, 2.6)
        for dx, dy in ((-3.5, 0), (3.5, 0), (0, -3)):
            b.disc((236, 150, 120), x + dx, 93.6 + dy, 3)
    b.veil(p, 0.24)
    return Interior(lamps=tuple(lamps), steam=((136, 96, 1.6), (184, 96, 1.6)), glows=((160, 54, 44),),
                    glow=(226, 170, 84))


def great_bell(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The great bell in its timber frame, with the evening sky in the open arches behind it."""
    b.fade((62, 30, 30), (104, 54, 42))
    for x in (46, 160, 274):                                          # the open arches: sky, clouds, far peaks
        half = 40 if x == 160 else 30
        curve = (math.pi * k / 16 for k in range(17))
        opening = [(x - half, 112), (x - half, 46),
                   *((x - math.cos(a) * half, 46 - math.sin(a) * 26) for a in curve), (x + half, 112)]
        b.poly(shade(WOOD, 0.75), [(px + (3 if px > x else -3), py - 3) for px, py in opening])
        for k in range(92 * b.d):
            y = 20 + k / b.d
            reach = half if y > 46 else half * math.sqrt(max(0.0, 1 - ((46 - y) / 26) ** 2))
            b.rect(mix((70, 78, 138), (250, 176, 128), k / (92 * b.d)), x - reach, y, 2 * reach, 1 / b.d)
        for _ in range(5):
            cx, cy = x + rng.uniform(-0.8, 0.5) * half, rng.uniform(48, 74)
            b.oval((236, 190, 176), cx, cy, 9, 2.2)
            b.oval((250, 216, 190), cx + 4, cy - 1.4, 6, 1.8)
        for dx, height in ((-0.6, 16), (0.1, 26), (0.65, 14)):
            foot = half * 0.5
            b.poly((118, 92, 128), [(max(x - half, x + dx * half - foot), 112), (x + dx * half, 112 - height - 8),
                                    (min(x + half, x + dx * half + foot), 112)])
        b.rect(shade(RED, 0.75), x - half, 98, 2 * half, 1.6)         # the railing
        for k in range(int(half / 4)):
            b.rect(shade(RED, 0.65), x - half + k * 8 + 3, 98, 1.4, 14)
    _wainscot(b, (116, 56, 44))
    frame = shade(WOOD, 0.62)
    for x in (104, 216):
        b.rect(frame, x - 5, 8, 10, 122)
        b.rect(shade(frame, 1.35), x - 4, 8, 1.4, 122)
        b.line(frame, (x, 44), (160 + (x - 160) * 0.45, 17), 5)
    b.rect(shade(frame, 1.1), 92, 10, 136, 10)
    b.rect(shade(frame, 1.5), 92, 10, 136, 1.4)
    bronze, light, dark = shade(BRONZE, 0.9), (206, 168, 96), shade(BRONZE, 0.45)
    b.line(dark, (160, 18), (160, 28), 5)                             # the bell
    b.disc(bronze, 160, 27, 5.4, 2.4)
    for k in range(30):
        u = (k + 0.5) / 30 * 2 - 1
        tone = mix(mix(dark, bronze, math.sqrt(1 - u * u)), light, max(0.0, 0.7 - abs(u + 0.4) * 2.2))
        top = 34 + 9 * (1 - math.sqrt(1 - (u * 0.98) ** 2))
        flare = 1 + 0.05 * abs(u)
        b.poly(tone, [(160 + u * 24, top), (160 + (u + 0.07) * 24, top), (160 + (u + 0.07) * 31 * flare, 98),
                      (160 + u * 31 * flare, 98)])
    for y, half in ((46, 26), (66, 28), (84, 30.4), (96, 32)):
        b.path(shade(bronze, 1.25), [(160 - half, y), (160 - half * 0.5, y + 1.6), (160, y + 2),
                                     (160 + half * 0.5, y + 1.6), (160 + half, y)], 1)
    # rows of studs, and the seal where the log strikes
    for row in (52, 58):
        for k in range(-4, 5):
            b.disc(shade(bronze, 1.3), 160 + k * 5.4, row + 1.4 - abs(k) * 0.2, 1)
    b.disc(shade(bronze, 1.35), 160, 77, 6, 1.2)
    b.disc((86, 160, 124), 160, 77, 3.4)
    b.line(shade(WOOD, 1.2), (200, 80), (250, 77), 5)                 # the striking log on its ropes
    b.rect(shade(GOLD, 0.8), 199, 77.4, 4, 5.4)
    for x, y in ((212, 79), (240, 77.4)):
        b.line(shade(PAPER, 0.7), (x, y), (x + 2, 16), 0.8)
    b.line(shade((190, 60, 44), 0.9), (247, 77), (252, 108), 1.4)
    b.veil(p, 0.22)
    return Interior(glows=((160, 62, 46),), glow=(150, 92, 44))


def granary(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Rice for the winter: hills of sacks, crocks and baskets, a hoist, sunlight through the high windows."""
    b.fade((66, 48, 38), (118, 84, 56))
    for x in range(0, 320, 10):                                       # plank walls
        b.rect(shade((112, 78, 52), rng.uniform(0.58, 0.74)), x, 8, 9.4, 122)
    for x in (30, 108, 212, 290):
        b.rect(shade(WOOD, 0.95), x - 12, 18, 24, 14)
        b.rect((250, 224, 170), x - 10, 20, 20, 10)
        for k in range(1, 4):
            b.rect(shade(WOOD, 0.6), x - 10 + k * 5, 20, 0.9, 10)
    for x in (2, 70, 160, 250, 318):                                  # posts and braces
        b.rect(shade(WOOD, 0.68), x - 4, 8, 8, 122)
        b.rect(shade(WOOD, 0.95), x - 3, 8, 1.2, 122)
        for side in (-1, 1):
            b.line(shade(WOOD, 0.68), (x, 44), (x + side * 24, 16), 3.4)
    b.rect(shade(WOOD, 0.78), 0, 10, WIDTH, 6)
    b.rect(shade(WOOD, 0.8), 168, 70, 78, 3)                          # a loft of baskets
    for k, x in enumerate((178, 198, 218, 236)):
        b.poly(shade((190, 146, 84), 0.85 + 0.05 * (k % 2)), [(x - 9, 56), (x + 9, 56), (x + 7, 70), (x - 7, 70)])
        for y in (60, 64, 68):
            b.line(shade((140, 100, 56), 0.9), (x - 8, y), (x + 8, y), 0.6)
        b.oval((240, 220, 160) if k % 2 else (206, 96, 60), x, 56, 8.4, 2.6)

    def sack(x: float, y: float, size: float) -> None:
        tone = shade((206, 184, 140), rng.uniform(0.74, 0.94))
        b.oval(shade(tone, 0.72), x, y - size * 0.42, size * 0.62, size * 0.44)
        b.oval(tone, x - size * 0.06, y - size * 0.46, size * 0.54, size * 0.38)
        b.poly(shade(tone, 0.9), [(x - 2, y - size * 0.8), (x + 2, y - size * 0.8), (x + 3.4, y - size * 1.04),
                                  (x - 3.4, y - size * 1.04)])
        b.line((168, 60, 44), (x - 2.4, y - size * 0.82), (x + 2.4, y - size * 0.82), 1)
        b.frame(shade((168, 60, 44), 0.9), x - 2.6, y - size * 0.56, 5.2, 5.2, 0.7)

    for base, rows in ((36, 4), (122, 3), (284, 4)):
        for row in range(rows):
            for k in range(rows - row + 1):
                sack(base + (k - (rows - row) / 2) * 15, 124 - row * 12.5, 15)
    for x, size in ((82, 26), (98, 20), (176, 30), (200, 24), (220, 28), (240, 18)):
        _jar(b, x, 124, size, rng.choice(((112, 84, 62), (84, 104, 104), (146, 92, 60))))
    b.rect(shade(WOOD, 1.0), 120, 34, 40, 3)                          # the hoist, a sack in its sling
    b.disc(shade(BRONZE, 0.8), 128, 38, 4, 1.2)
    b.line(shade(PAPER, 0.7), (128, 41), (128, 62), 0.7)
    sack(128, 76, 13)
    b.path(shade(PAPER, 0.7), [(121, 72), (128, 60), (135, 72)], 0.6)
    b.veil(p, 0.24)
    for x in (30, 108, 212, 290):                                     # the sun comes in slantwise
        b.beam((255, 226, 160), 24, [(x - 10, 20), (x + 10, 20), (x + 52, 130), (x + 20, 130)])
    return Interior()


def sleeping_quarters(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Bunks with rolled bedding behind half-drawn curtains, robes on pegs, the moon at the window."""
    b.fade((48, 34, 44), (90, 58, 50))
    _wainscot(b, (104, 64, 48))
    night = (34, 44, 84)
    quilts = ((150, 62, 52), (64, 98, 112), (176, 138, 74), (94, 112, 72), (124, 78, 110))
    for x0 in (12, 94, 226):
        w = 74
        b.rect(shade(WOOD, 0.42), x0, 20, w, 108)
        for level in range(3):
            y = 50 + level * 34
            b.rect(shade((64, 42, 40), 0.6), x0 + 3, y - 28, w - 6, 28)
            tone = rng.choice(quilts)
            b.rect(shade(PAPER, 0.62), x0 + 5, y - 6, w - 10, 4)      # the mattress, the quilt, the pillow
            b.poly(shade(tone, 0.85), [(x0 + 22, y - 3), (x0 + 24, y - 10), (x0 + w - 8, y - 9), (x0 + w - 5, y - 2)])
            for k in range(4):
                b.line(shade(tone, 0.6), (x0 + 30 + k * 10, y - 9.4), (x0 + 28 + k * 10, y - 2.4), 0.6)
            b.oval(shade(PAPER, 0.86), x0 + 14, y - 8, 7, 3)
            if rng.random() < 0.6:                                    # a curtain drawn half across
                side = x0 + 3 if rng.random() < 0.5 else x0 + w - 25
                curtain = shade(rng.choice(quilts), 0.7)
                for k in range(6):
                    b.poly(shade(curtain, 0.8 + 0.12 * (k % 2)),
                           [(side + k * 3.7, y - 28), (side + k * 3.7 + 3.8, y - 28),
                                                                  (side + k * 3.6 + 3.4, y - 3),
                                                                  (side + k * 3.6, y - 3)])
            b.rect(shade(WOOD, 0.95), x0, y - 1, w, 3)
        for x in (x0, x0 + w - 3):
            b.rect(shade(WOOD, 0.85), x, 16, 3, 112)
        b.rect(shade(WOOD, 1.05), x0 - 2, 15, w + 4, 4)
    b.disc(shade(WOOD, 0.85), 197, 48, 22)                            # the window, and robes on their pegs
    b.disc(night, 197, 48, 19.4)
    b.disc((240, 232, 200), 203, 42, 6.4)
    for x, y in ((186, 38), (190, 56), (208, 58), (184, 50), (198, 34)):
        b.disc((226, 226, 240), x, y, 0.5)
    for dx in (-7, 7):
        b.line(shade(WOOD, 0.7), (197 + dx, 30), (197 + dx, 66), 0.8)
    b.line(shade(WOOD, 0.7), (178, 48), (216, 48), 0.8)
    b.rect(shade(WOOD, 0.9), 174, 76, 46, 2)
    for x, tone in ((181, (176, 118, 60)), (196, (140, 60, 48)), (211, (176, 118, 60))):
        b.poly(shade(tone, 0.85), [(x - 3, 78), (x + 3, 78), (x + 7, 86), (x + 5, 108), (x - 5, 108), (x - 7, 86)])
        b.line(shade(tone, 0.55), (x, 79), (x + 1.4, 107), 0.8)
        b.line(shade(tone, 0.5), (x - 5, 94), (x + 5, 94), 1)
    b.veil(p, 0.26)
    b.beam((170, 190, 240), 22, [(182, 40), (212, 40), (182, 130), (134, 130)])
    lamps = ((90, 40, 18), (222, 92, 18))
    for x, y, _ in lamps:
        _lantern(b, x, y, 0.7, (222, 150, 70), 20)
    return Interior(lamps=lamps)


def bath_hall(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The baths: a tiled wall of waves and cranes, round cedar tubs, folding screens, steam over it all."""
    b.fade((38, 72, 84), (76, 112, 116))
    for i in range(54):                                               # glazed tiles
        for k in range(17):
            b.rect(shade((58, 108, 120), rng.uniform(0.74, 0.9)), i * 6, 8 + k * 6, 5.6, 5.6)
    for row in (4, 3, 2, 1, 0):                                       # waves rising towards the right
        y = 98 - row * 13
        tone = mix((36, 78, 108), (150, 200, 200), row / 6)
        crest = [(x, y - 5 * math.sin(x * 0.045 + row * 1.3) - x * 0.03) for x in range(0, 325, 5)]
        b.poly(shade(tone, 0.86), [(0, 130), *crest, (WIDTH, 130)])
        b.path((208, 230, 226), crest, 1)
        for x, yy in crest[2::9]:
            for k in range(3):
                b.disc((196, 222, 220), x + k * 2.2, yy + 1.6 + k, 2.4 - k * 0.5, 0.7)
    b.disc((222, 118, 84), 246, 34, 13)                               # a red sun and two cranes
    for x, y, s in ((84, 34, 1.2), (124, 24, 0.9)):
        white = (232, 234, 226)
        b.poly(white, [(x - 14 * s, y - 8 * s), (x, y - 1.5 * s), (x + 12 * s, y - 10 * s), (x + 3 * s, y + 2 * s),
                       (x - 3 * s, y + 2 * s)])
        b.path(white, [(x, y), (x + 9 * s, y + 1), (x + 15 * s, y - 2 * s)], 1.2)
        b.disc((206, 60, 46), x + 15.4 * s, y - 2.4 * s, 1)
        b.line((50, 50, 56), (x - 2 * s, y + 1), (x - 13 * s, y + 4 * s), 0.8)
        b.poly((50, 50, 56), [(x - 14 * s, y - 8 * s), (x - 9 * s, y - 6 * s), (x - 8 * s, y - 3 * s)])
    _columns(b, p, (4, 108, 212, 316), 7)
    _beams(b)
    steam, water = [], []
    cedar = (162, 106, 66)
    for x, half in ((56, 30), (160, 38), (264, 30)):
        b.poly(shade(cedar, 0.7), [(x - half, 100), (x + half, 100), (x + half * 0.92, 128), (x - half * 0.92, 128)])
        for k in range(int(half / 3)):
            px = x - half + k * 6 + 3
            b.line(shade(cedar, 0.48), (px, 101), (x + (px - x) * 0.93, 128), 0.6)
        for y in (107, 121):
            b.rect(shade(GOLD, 0.7), x - half * 0.98, y, half * 1.96, 1.8)
        b.oval(shade(cedar, 1.1), x, 100, half, 4.6)
        b.oval((120, 190, 196), x, 100, half - 3, 3.4)
        water.append((x - half * 0.7, 98.4, half * 1.4, 3.2))
        steam += [(x - half * 0.4, 98, 5.0), (x + half * 0.4, 98, 5.0)]
    for x0 in (92, 206):                                              # folding screens
        for k in range(3):
            lean = 3 if k % 2 else 0
            b.poly(shade(WOOD, 0.8), [(x0 + k * 9, 80 + lean), (x0 + 9 + k * 9, 83 - lean), (x0 + 9 + k * 9, 128),
                                      (x0 + k * 9, 128)])
            b.poly(shade(PAPER, 0.84), [(x0 + 1 + k * 9, 82 + lean), (x0 + 8 + k * 9, 84.4 - lean),
                                        (x0 + 8 + k * 9, 120), (x0 + 1 + k * 9, 120)])
            b.path((70, 110, 78), [(x0 + 4 + k * 9, 119), (x0 + 5 + k * 9, 102), (x0 + 3.4 + k * 9, 90)], 0.8)
    b.veil(p, 0.22)
    return Interior(steam=tuple(steam), water=tuple(water))


def moon_windows(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """High in the pagoda: three great round windows over a sea of clouds, with peaks like islands."""
    b.fade((70, 30, 28), (112, 52, 40))
    for y in (8, 68):                                                 # two storeys, each with its gallery
        b.rect(shade(RED, 0.5), 0, y, WIDTH, 5)
        b.rect(shade(GOLD, 0.65), 0, y + 4.4, WIDTH, 0.9)
    for x, y, r in ((62, 40, 23), (160, 41, 25), (258, 40, 23), (110, 98, 21), (210, 98, 21), (14, 98, 17),
                    (306, 98, 17)):
        b.disc(shade(GOLD, 0.6), x, y, r + 4)
        b.disc(shade(RED, 0.7), x, y, r + 3)
        d = b.d
        size = round(2 * r * d)
        view = Brush(pygame.Surface((size, size), pygame.SRCALPHA), d)          # the view, cut to a circle below
        view.fade((104, 150, 214), (250, 214, 180), 0, 0, 2 * r, 2 * r)
        if r > 22:
            view.disc((255, 244, 210), r * (0.6 if x != 160 else 1.35), r * 0.62, r * 0.2)
        for _ in range(3):
            px, height = rng.uniform(0.1, 1.9) * r, rng.uniform(0.6, 1.15) * r
            tone = mix((92, 112, 146), (214, 190, 190), rng.uniform(0.1, 0.5))
            view.poly(tone, [(px - r * 0.42, 2 * r), (px - r * 0.14, 2 * r - height * 0.86), (px, 2 * r - height),
                             (px + r * 0.1, 2 * r - height * 0.8), (px + r * 0.4, 2 * r)])
            if rng.random() < 0.6:                                    # a pavilion on a peak
                view.rect((158, 60, 48), px - 1.4, 2 * r - height - 1.6, 2.8, 2.4)
                view.poly((64, 70, 84), [(px - 3, 2 * r - height - 1.4), (px, 2 * r - height - 4),
                                         (px + 3, 2 * r - height - 1.4)])
        for _ in range(26):
            view.oval(mix((255, 236, 222), WHITE, rng.random() * 0.6), rng.uniform(0, 2 * r),
                      2 * r - rng.uniform(0, 0.34) * r,
                      rng.uniform(3, 7), rng.uniform(1.6, 3))
        mask = pygame.Surface((size, size), pygame.SRCALPHA)
        pygame.draw.circle(mask, WHITE, (size / 2, size / 2), size / 2)
        view.s.blit(mask, (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
        b.s.blit(view.s, (round((x - r) * d), round((y - r) * d)))
        wood = shade(WOOD, 0.5)
        for k in range(8):                                            # lattice like a spider's web
            a = k * math.tau / 8 + math.tau / 16
            b.line(wood, (x + math.cos(a) * r * 0.42, y + math.sin(a) * r * 0.42),
                   (x + math.cos(a) * r, y + math.sin(a) * r), 0.8)
        b.disc(wood, x, y, r * 0.42, 0.9)
        b.disc(wood, x, y, r + 0.4, 1.4)
    _columns(b, p, (36, 112 - 1, 209, 284), 6, top=8)
    for y in (62, 122):                                               # carved railings
        b.rect(shade(RED, 0.95), 0, y - 4, WIDTH, 1.6)
        b.rect(shade(RED, 0.7), 0, y + 4, WIDTH, 1.4)
        for x in range(0, 320, 12):
            b.rect(shade(RED, 0.8), x, y - 4, 1.8, 9)
            b.line(shade(RED, 0.7), (x + 2, y - 2), (x + 12, y + 4), 0.8)
            b.line(shade(RED, 0.7), (x + 12, y - 2), (x + 2, y + 4), 0.8)
    b.veil(p, 0.2)
    lamps = ((111, 30, 16), (209, 30, 16), (160, 84, 18), (62, 84, 16), (258, 84, 16))
    for x, y, _ in lamps:
        _lantern(b, x, y, 0.8)
    return Interior(lamps=lamps)


def quiet_cells(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Arched cells cut in the stone, each with a mat, a candle and one brushed circle on the wall."""
    b.fade((52, 52, 66), (86, 78, 82))
    stone = (104, 98, 108)
    for k in range(14):
        for i in range(24):
            b.rect(shade(stone, rng.uniform(0.66, 0.8)), i * 14 - 7 * (k % 2), 8 + k * 9, 13.4, 8.4)
    lamps = []
    for row, y in enumerate((62, 122)):
        for k in range(5):
            x = 34 + k * 63 + (0 if row else -1)
            half, rise = 22, 20
            curve = (math.pi * step / 14 for step in range(15))
            arch = [(x - half, y), (x - half, y - 24),
                    *((x - math.cos(a) * half, y - 24 - math.sin(a) * rise) for a in curve), (x + half, y)]
            b.poly(shade(stone, 1.05), [(px + (3 if px > x else -3), py - (3 if py < y else 0)) for px, py in arch])
            b.poly((44, 38, 50), arch)
            b.poly((70, 56, 60), [(x + (px - x) * 0.86, y + (py - y) * 0.9) for px, py in arch])
            what = (k + row * 2) % 4
            b.rect(shade(PAPER, 0.8), x - 6.5, y - 37, 13, 20)        # the hanging scroll
            for dy in (-38, -17):
                b.rect(shade(WOOD, 0.8), x - 7.5, y + dy, 15, 1.2)
            if what in (0, 3):
                turn = (0.5 + 5.6 * step / 20 for step in range(21))
                circle = [(x + math.cos(a) * 4, y - 28 + math.sin(a) * 4) for a in turn]
                b.path((44, 36, 40), circle, 1.2)
            elif what == 1:
                b.poly((70, 76, 90), [(x - 5, y - 21), (x - 1, y - 32), (x + 1, y - 29), (x + 5, y - 21)])
            else:
                for j in range(3):
                    b.path((62, 84, 62), [(x - 3 + j * 3, y - 19), (x - 2.4 + j * 3, y - 26), (x - 3 + j * 3, y - 34)],
                           0.8)
            b.oval((150, 70, 54), x, y - 3, 10, 3)                    # the cushion, and a low table
            b.oval((184, 98, 72), x, y - 4, 8.6, 2.2)
            b.rect(shade(WOOD, 0.9), x + 10, y - 9, 8, 1.4)
            b.rect(shade(WOOD, 0.6), x + 11, y - 8, 1.2, 8)
            b.rect(shade(WOOD, 0.6), x + 16, y - 8, 1.2, 8)
            if what != 3:
                _candle(b, x + 14, y - 9, 4)
                lamps.append((x + 14, y - 15, 15))
            else:
                _jar(b, x - 15, y - 1, 8, (84, 110, 112))
        b.rect(shade(stone, 0.95), 0, y, WIDTH, 4)
        b.rect(shade(stone, 0.5), 0, y + 4, WIDTH, 1)
    b.veil(p, 0.2)
    return Interior(lamps=tuple(lamps))


def audience_hall(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The great hall in depth: columns marching away to a golden screen and an empty seat, lanterns in rows."""
    b.fade((44, 18, 20), (126, 54, 38))
    vx, vy = 160.0, 72.0                                              # where the lines of the hall meet

    def toward(x: float, y: float, depth: float) -> Point:
        return vx + (x - vx) * depth, vy + (y - vy) * depth

    for side in (-1, 1):                                              # side walls, ceiling and floor
        wall = [(160 + side * 160, 0), toward(160 + side * 160, 0, 0.34), toward(160 + side * 160, 134, 0.34),
                (160 + side * 160, 134)]
        b.poly(shade(RED, 0.42), wall)
    b.poly(shade(WOOD, 0.36), [(0, 0), (320, 0), toward(320, 0, 0.34), toward(0, 0, 0.34)])
    b.poly(shade((120, 62, 48), 0.8), [(0, 134), (320, 134), toward(320, 134, 0.34), toward(0, 134, 0.34)])
    for k in range(9):
        depth = 0.34 + 0.66 * (k / 8) ** 1.6
        b.line(shade(GOLD, 0.35), toward(0, 2, depth), toward(320, 2, depth), 0.5 + depth)
    b.poly((168, 48, 40), [(124, 134), (196, 134), toward(196, 134, 0.34), toward(124, 134, 0.34)])    # the carpet
    for x in (128, 192):
        b.line(shade(GOLD, 0.9), (x, 134), toward(x, 134, 0.34), 1)
    # the far wall: a gilded screen with a rising sun over clouds, the seat before it
    left, top = toward(0, 0, 0.34)
    right, foot = toward(320, 134, 0.34)
    b.rect(shade(RED, 0.6), left, top, right - left, foot - top)
    b.rect(shade(GOLD, 0.9), 128, 54, 64, 36)
    b.rect((70, 110, 108), 130, 56, 60, 32)
    b.disc((240, 196, 96), 160, 70, 8)
    for _ in range(30):
        b.oval(shade((232, 210, 150), rng.uniform(0.75, 1)), rng.uniform(132, 188), rng.uniform(78, 87),
               rng.uniform(3, 6), 1.8)
    for k in range(1, 4):
        b.line(shade(GOLD, 0.7), (130 + k * 15, 56), (130 + k * 15, 88), 0.5)
    b.rect(shade(RED, 1.0), 146, 80, 28, 13)
    b.rect(shade(GOLD, 0.95), 148, 72, 24, 3)
    for x in (148, 170):
        b.rect(shade(GOLD, 0.8), x, 72, 2, 18)
    b.rect((86, 60, 52), 138, 92, 44, 3)
    lamps = []
    for depth in (0.42, 0.56, 0.75, 1.0):                             # columns and lanterns, far to near
        for side in (-1, 1):
            x, y0 = toward(160 + side * 106, 4, depth)
            _, y1 = toward(0, 134, depth)
            w = 13 * depth
            for k in range(6):
                u = (k + 0.5) / 6
                b.rect(shade(RED, (0.36 + 0.66 * math.sin(math.pi * u)) * (0.62 + 0.4 * depth)), x - w / 2 + k * w / 6,
                       y0, w / 6 + 0.3, y1 - y0)
            for y in (4 + 20, 134 - 18):
                b.rect(shade(GOLD, 0.8 * (0.6 + 0.4 * depth)), x - w * 0.54, toward(0, y, depth)[1], w * 1.08,
                       2.4 * depth)
            # a dragon
            coil = [(x + math.sin(k * 0.9) * w * 0.46, toward(0, 30 + k * 4.2, depth)[1]) for k in range(20)]
            b.path(shade(GOLD, 0.95 * (0.6 + 0.4 * depth)), coil, 2.2 * depth)
            b.disc(shade(GOLD, 1.05 * (0.6 + 0.4 * depth)), *coil[0], 2.6 * depth)
            b.rect(mix((126, 120, 124), p.bottom, 0.3), x - w * 0.8, y1 - 5 * depth, w * 1.6, 7 * depth)
            lx, ly = toward(160 + side * 56, 30, depth)
            lamps.append((lx, ly, 24 * depth, 1.25 * depth))
    b.veil(p, 0.22)
    for x, y, _, size in lamps:
        _lantern(b, x, y, size, cord=14 * size)
    return Interior(lamps=tuple((x, y, r) for x, y, r, _ in lamps), glows=((160, 70, 26),), glow=(226, 170, 84))


def incense_hall(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Coils of incense hanging from the ceiling like bells, and a bronze burner as big as a boat."""
    b.fade((52, 26, 34), (116, 60, 44))
    _beams(b)
    _lattice(b, 20, 34, 40, 44, (232, 170, 96), shade(WOOD, 0.45), 5)
    _lattice(b, 260, 34, 40, 44, (232, 170, 96), shade(WOOD, 0.45), 5)
    b.disc(shade(GOLD, 0.6), 160, 56, 32)                             # a round carved panel of clouds
    b.disc(shade((54, 88, 86), 0.8), 160, 56, 29)
    for _ in range(13):
        a, r = rng.uniform(0, math.tau), rng.uniform(4, 22)
        b.disc(shade((120, 160, 148), rng.uniform(0.6, 0.9)), 160 + math.cos(a) * r, 56 + math.sin(a) * r,
               rng.uniform(2.4, 4.6), 0.9)
    _columns(b, p, (6, 82, 238, 314), 8)
    _wainscot(b, (116, 58, 46))
    steam = []
    # the coils
    for x, y, size in ((104, 40, 13), (216, 40, 13), (44, 54, 10), (276, 54, 10), (132, 26, 8), (188, 26, 8)):
        b.line(shade(GOLD, 0.6), (x, 12), (x, y - size), 0.5)
        for k in range(7):
            half = size * (0.2 + 0.8 * k / 6)
            b.oval(shade((206, 148, 62), 0.65 + 0.06 * k), x, y - size + k * size * 0.34, half, half * 0.26, 1.3)
        b.rect(shade((200, 52, 40), 0.95), x - 1.6, y + size * 1.1, 3.2, 8)
        b.disc(EMBER, x + size, y + size * 1.04, 0.8)
        steam.append((x + size, y + size, 2.0))
    bronze, light, dark = shade(BRONZE, 0.85), (204, 166, 96), shade(BRONZE, 0.42)             # the burner
    for dx in (-30, 0, 30):
        b.poly(shade(bronze, 0.7), [(160 + dx - 5, 108), (160 + dx + 5, 108), (160 + dx * 1.16 + 3, 129),
                                    (160 + dx * 1.16 - 3, 129)])
    b.poly(bronze, [(112, 90), (208, 90), (200, 110), (186, 116), (134, 116), (120, 110)])
    b.poly(mix(bronze, light, 0.4), [(116, 92), (150, 92), (148, 112), (136, 113), (124, 108)])
    for k in range(8):
        b.disc(shade(bronze, 1.35), 125 + k * 10, 102, 3.6, 0.9)
    b.rect(shade(light, 0.85), 108, 87, 104, 4)
    b.rect(dark, 112, 86, 96, 1.6)
    for side in (-1, 1):
        b.path(bronze, [(160 + side * 50, 88), (160 + side * 58, 78), (160 + side * 50, 70), (160 + side * 47, 76)], 3)
    for k in range(17):                                               # sticks of incense in the ash
        x, height = 120 + k * 5 + rng.uniform(-1, 1), rng.uniform(8, 18)
        b.line((150, 58, 44), (x, 87), (x + rng.uniform(-1.4, 1.4), 87 - height), 0.7)
        b.disc(EMBER, x, 87 - height, 0.8)
    steam += [(x, 74, 3.0) for x in (128, 146, 164, 182, 196)]
    b.veil(p, 0.22)
    return Interior(steam=tuple(steam), lamps=((160, 84, 40), (40, 56, 30), (280, 56, 30)))


def weapon_hall(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Racks of spears and swords, painted shields, suits of lamellar armour, a war drum and banners."""
    b.fade((46, 40, 46), (92, 64, 56))
    _wainscot(b, (92, 58, 50))
    steel, shaft = (170, 178, 190), shade(WOOD, 0.9)
    for x, tone in ((36, RED), (284, RED), (108, (42, 88, 96)), (212, (42, 88, 96))):        # banners
        b.poly(shade(tone, 0.82), [(x - 10, 14), (x + 10, 14), (x + 10, 58), (x, 66), (x - 10, 58)])
        b.frame(shade(GOLD, 0.7), x - 8, 18, 16, 34, 0.8)
        b.poly(shade(GOLD, 0.9), [(x - 6, 44), (x, 26), (x + 6, 44)])
        b.disc(shade(GOLD, 0.9), x + 4, 28, 2)
        b.rect(shade(WOOD, 0.9), x - 12, 12, 24, 2)
    b.disc(shade(RED, 0.8), 160, 48, 30)                              # the war drum
    b.disc((216, 190, 146), 160, 48, 26)
    b.disc((190, 160, 118), 160, 48, 26, 1.6)
    for k in range(20):
        a = k * math.tau / 20
        b.disc(shade(GOLD, 0.9), 160 + math.cos(a) * 28, 48 + math.sin(a) * 28, 1.2)
    b.poly((70, 46, 42), [(146, 60), (156, 38), (160, 34), (165, 42), (175, 60)])             # the peak painted on it
    b.path((70, 46, 42), [(144, 64), (152, 62), (160, 65), (168, 62), (176, 64)], 1.4)
    for side in (-1, 1):
        b.line(shade(WOOD, 0.7), (160 + side * 20, 74), (160 + side * 27, 128), 4)
        b.line(shade(WOOD, 1.1), (160 + side * 40, 30), (160 + side * 34, 60), 1.6)
        b.disc((206, 70, 52), 160 + side * 40, 29, 3)
    for x0 in (14, 236):                                              # racks of pole arms
        for k in range(8):
            x, top = x0 + 4 + k * 8.6, 72 + rng.uniform(-2, 2)
            b.line(shaft, (x, top), (x, 126), 1.3)
            kind = k % 4
            if kind == 0:
                b.poly(steel, [(x - 2, top), (x, top - 11), (x + 2, top)])
            elif kind == 1:
                b.poly(steel, [(x - 1, top + 2), (x - 1, top - 12), (x + 4, top - 8), (x + 4.4, top - 1)])
            elif kind == 2:
                b.poly(steel, [(x - 1.2, top), (x, top - 10), (x + 1.2, top)])
                b.path(steel, [(x - 4.6, top - 7), (x - 4, top - 1), (x, top + 1), (x + 4, top - 1),
                               (x + 4.6, top - 7)], 1.2)
            else:
                b.poly(steel, [(x - 1.6, top), (x - 2.4, top - 8), (x, top - 12), (x + 2.4, top - 8), (x + 1.6, top)])
            b.poly((196, 52, 42), [(x - 1.8, top + 1), (x + 1.8, top + 1), (x + 2.6, top + 6), (x - 2.6, top + 6)])
        for y in (88, 116):
            b.rect(shade(WOOD, 0.8), x0, y, 70, 3)
            b.rect(shade(WOOD, 1.1), x0, y, 70, 0.8)
    for x, tone in ((104, (158, 52, 42)), (216, (58, 92, 104))):      # suits of armour on their stands
        b.line(shade(WOOD, 0.8), (x, 84), (x, 128), 2.4)
        b.poly(shade(tone, 0.8), [(x - 11, 84), (x + 11, 84), (x + 9, 106), (x - 9, 106)])
        for side in (-1, 1):
            b.oval(shade(tone, 0.95), x + side * 12, 88, 5, 6)
            b.poly(shade(tone, 0.7), [(x + side * 1, 106), (x + side * 10, 106), (x + side * 12, 122),
                                      (x + side * 2, 122)])
        for row in range(7):
            for k in range(6 if row < 4 else 7):
                b.rect(shade(tone, 1.15), x - 9 + k * 3.1, 86 + row * 5, 2.4, 3.2)
        b.oval(shade(steel, 0.8), x, 76, 6, 6.4)
        b.rect(shade(tone, 0.5), x - 5, 76, 10, 6)
        b.line(shade(GOLD, 0.9), (x, 70), (x, 62), 1)
        b.oval((206, 60, 48), x + 1.4, 62, 1.8, 4)
    for x in (132, 188):                                              # round shields leaning on the wall
        b.disc(shade(BRONZE, 0.6), x, 114, 11)
        b.disc(shade((54, 96, 90), 0.95), x, 114, 9)
        b.disc(shade(GOLD, 0.85), x, 114, 5, 1.2)
        b.disc(shade(GOLD, 0.95), x, 114, 2.2)
    b.veil(p, 0.26)
    lamps = ((72, 36, 20), (248, 36, 20))
    for x, y, _ in lamps:
        _lantern(b, x, y, 0.9, (222, 120, 56))
    return Interior(lamps=lamps)


Painter = Callable[[Brush, Palette, random.Random], Interior]

CAVES: dict[str, Painter] = {
    "crystal-cave": crystal_cave,
    "sunken-lake": sunken_lake,
    "hot-springs": hot_springs,
    "quarry-works": quarry_works,
    "smelter": smelter,
    "frozen-fall": frozen_fall,
}
HALLS: dict[str, Painter] = {
    "scroll-library": scroll_library,
    "sealed-archive": sealed_archive,
    "kitchen": kitchen,
    "founders-shrine": founders_shrine,
    "great-bell": great_bell,
    "granary": granary,
    "sleeping-quarters": sleeping_quarters,
    "bath-hall": bath_hall,
    "moon-windows": moon_windows,
    "quiet-cells": quiet_cells,
    "audience-hall": audience_hall,
    "incense-hall": incense_hall,
    "weapon-hall": weapon_hall,
}
