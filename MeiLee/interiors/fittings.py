"""Things that turn up in more than one scene: rocks, crystals, colonnade, lanterns, jars and shelves."""

from __future__ import annotations

import math
import random
from collections.abc import Sequence

import pygame

from ..palette import Colour, Palette, mix, shade
from ..raster import Point
from .brush import FLAME, FLOOR, GOLD, HEIGHT, PAPER, RED, WHITE, WIDTH, WOOD, Brush


# ------------------------------------------------------------ parts of caves
def rock(b: Brush, p: Palette, rng: random.Random, depth: int = 3, open_to: float = 0.0) -> None:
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


def crystal(b: Brush, x: float, y: float, length: float, lean: float, p: Palette, glow: float = 1.0) -> None:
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


def cluster(b: Brush, x: float, y: float, size: float, p: Palette, rng: random.Random, glow: float = 1.0,
             hang: bool = False) -> None:
    """A spray of crystals, the tall ones in the middle behind the short ones."""
    leans = sorted((rng.uniform(-46, 46) for _ in range(7)), key=abs)
    for lean in leans:
        length = size * (1.05 - abs(lean) / 80) * rng.uniform(0.8, 1.1)
        crystal(b, x + lean * size * 0.006, y, length, 180 - lean if hang else lean, p, glow)


def mushroom(b: Brush, x: float, y: float, height: float, p: Palette, rng: random.Random) -> Point:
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


def pool(b: Brush, p: Palette, rng: random.Random, y: float, tint: Colour) -> None:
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


def ground(b: Brush, colour: Colour, rng: random.Random, top: float = 118.0) -> None:
    """A rough cave floor rising a little above the room's own."""
    pts = [(x, top + rng.uniform(-3, 3)) for x in range(0, int(WIDTH) + 12, 12)]
    b.poly(colour, [(0, HEIGHT), *pts, (WIDTH, HEIGHT)])
    b.path(mix(colour, WHITE, 0.12), pts, 0.7)
    for _ in range(18):
        x, r = rng.uniform(0, WIDTH), rng.uniform(2, 6)
        b.oval(shade(colour, rng.uniform(0.75, 1.2)), x, top + rng.uniform(1, 7), r, r * 0.5)


# -------------------------------------------------------------- parts of halls
def colonnade(b: Brush, p: Palette, at: Sequence[float], width: float = 7, colour: Colour = RED,
              top: float = 8) -> None:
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


def beams(b: Brush, colour: Colour = RED, top: float = 8) -> None:
    """The painted beam under the ceiling: lacquer, with a band of green and gold."""
    b.rect(shade(colour, 0.5), 0, 0, WIDTH, top + 7)
    b.rect(shade((38, 84, 82), 0.8), 0, top + 1, WIDTH, 4)
    for x in range(0, 320, 10):
        b.poly(shade(GOLD, 0.62), [(x, top + 3), (x + 2.5, top + 1.6), (x + 5, top + 3), (x + 2.5, top + 4.4)])
    for y in (top + 0.4, top + 5):
        b.rect(shade(GOLD, 0.7), 0, y, WIDTH, 0.7)


def wainscot(b: Brush, colour: Colour) -> None:
    """Panelling along the foot of the wall."""
    b.rect(shade(colour, 0.62), 0, 110, WIDTH, 70)
    b.rect(shade(colour, 1.0), 0, 109, WIDTH, 1.6)
    for x in range(0, 320, 16):
        b.frame(shade(colour, 0.42), x + 2, 113, 12, 12, 0.7)


def lattice(b: Brush, x: float, y: float, w: float, h: float, light: Colour, wood: Colour, step: float = 4.0) -> None:
    """A paper window in a wooden lattice."""
    b.rect(light, x, y, w, h)
    for k in range(1, max(2, round(w / step))):
        b.rect(wood, x + k * w / max(2, round(w / step)) - 0.25, y, 0.5, h)
    for k in range(1, max(2, round(h / step))):
        b.rect(wood, x, y + k * h / max(2, round(h / step)) - 0.25, w, 0.5)
    b.frame(shade(wood, 0.8), x - 1, y - 1, w + 2, h + 2, 1.3)


def lantern(b: Brush, x: float, y: float, size: float = 1.0, colour: Colour = (226, 74, 48),
             cord: float = 12.0) -> None:
    """A hanging lantern, lit."""
    b.line(shade(GOLD, 0.6), (x, y - 4 * size - cord), (x, y - 3 * size), 0.5)
    b.oval(colour, x, y, 4.2 * size, 4 * size)
    b.oval(mix(colour, (255, 214, 130), 0.6), x, y, 2.2 * size, 3 * size)
    for dy in (-4, 3.2):
        b.rect(shade(GOLD, 0.85), x - 2 * size, y + dy * size, 4 * size, 0.9 * size)
    b.line(shade(GOLD, 0.8), (x, y + 4 * size), (x, y + 8 * size), 0.6)


def candle(b: Brush, x: float, y: float, height: float = 5.0) -> None:
    b.rect((226, 208, 176), x - 0.8, y - height, 1.6, height)
    b.oval(FLAME, x, y - height - 1.6, 0.8, 1.6)


def jar(b: Brush, x: float, y: float, size: float, colour: Colour) -> None:
    """A glazed jar with a cloth lid, standing at (x, y)."""
    side = [(0.2, 0.0), (0.3, 0.14), (0.37, 0.34), (0.38, 0.52), (0.32, 0.7), (0.2, 0.82), (0.18, 0.92)]
    for share, tone in ((1.0, 0.55), (0.72, 0.78), (0.36, 1.0)):      # dark at the edge, lit on the belly
        left = [(x - u * size * share - size * 0.06 * (1 - share), y - v * size) for u, v in side]
        right = [(x + u * size * share - size * 0.1 * (1 - share), y - v * size) for u, v in reversed(side)]
        b.poly(shade(colour, tone), [*left, *right])
    b.rect(shade((180, 60, 46), 0.72), x - size * 0.21, y - size * 0.99, size * 0.42, size * 0.12, size * 0.05)
    b.line(shade(PAPER, 0.7), (x - size * 0.19, y - size * 0.86), (x + size * 0.19, y - size * 0.86), 0.5)


def scroll_shelf(b: Brush, x: float, y: float, w: float, rng: random.Random, wood: Colour) -> None:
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
                jar(b, at + 3.5, y + 11.6, 7, rng.choice(((70, 116, 120), (160, 104, 66))))
            at += 8
    b.rect(shade(wood, 0.95), x, y + 11.4, w, 1.4)
