"""The monastery's living quarters: where the monks cook, eat, sleep and wash."""

from __future__ import annotations

import math
import random

from ..palette import Palette, mix, shade
from .brush import BRONZE, EMBER, GOLD, PAPER, WIDTH, WOOD, Brush, Interior
from .fittings import beams, candle, colonnade, jar, lantern, lattice, wainscot


def kitchen(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The monks' kitchen: a long brick stove with steaming woks, shelves of crocks, everything hung from the beams."""
    b.fade((74, 50, 38), (124, 88, 60))
    wainscot(b, (116, 78, 52))
    brick, iron = (150, 88, 64), (52, 50, 56)
    # shelves of jars and bowls
    for x0, w in ((14, 78), (236, 72)):
        for y in (34, 54):
            at = x0 + 5
            while at < x0 + w - 4:
                if rng.random() < 0.6:
                    jar(b, at + 2, y, rng.uniform(8, 13),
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
    lattice(b, 254, 70, 40, 20, (238, 208, 150), shade(WOOD, 0.6), 5)
    b.veil(p, 0.22)
    return Interior(lamps=tuple((x, 117, 22) for x in woks), steam=tuple((x, 78, 4.0) for x in (*woks, 134)),
                    sparks=((160, 112, 12),))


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
        jar(b, x, 124, size, rng.choice(((112, 84, 62), (84, 104, 104), (146, 92, 60))))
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
    wainscot(b, (104, 64, 48))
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
        lantern(b, x, y, 0.7, (222, 150, 70), 20)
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
    colonnade(b, p, (4, 108, 212, 316), 7)
    beams(b)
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
                candle(b, x + 14, y - 9, 4)
                lamps.append((x + 14, y - 15, 15))
            else:
                jar(b, x - 15, y - 1, 8, (84, 110, 112))
        b.rect(shade(stone, 0.95), 0, y, WIDTH, 4)
        b.rect(shade(stone, 0.5), 0, y + 4, WIDTH, 1)
    b.veil(p, 0.2)
    return Interior(lamps=tuple(lamps))
