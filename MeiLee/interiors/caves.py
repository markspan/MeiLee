"""The caves: crystals, springs, the quarry and the forge."""

from __future__ import annotations

import math
import random

from ..palette import Palette, mix, shade
from .brush import BRONZE, FLAME, FLOOR, HEIGHT, HOLE, PAPER, WHITE, WIDTH, WOOD, Brush, Interior
from .fittings import cluster, crystal, ground, mushroom, pool, rock


def crystal_cave(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Giant crystals standing and hanging in a cavern, lighting the rock around them."""
    rock(b, p, rng, 3, 14)
    glows = []
    for x, y, size, hang in ((62, 122, 46, False), (112, 124, 30, False), (168, 124, 74, False), (224, 123, 38, False),
                             (272, 122, 58, False), (138, 22, 34, True), (240, 18, 42, True), (30, 14, 28, True)):
        middle = y + (size if hang else -size) * 0.45
        b.halo(x, middle, size * 1.1, shade(p.light, 0.34))
        cluster(b, x, y, size, p, rng, 0.95 if size > 40 else 0.75, hang)
        glows.append((x, middle, size * 0.9))
    ground(b, mix(p.far, p.near, 0.4), rng)
    for _ in range(16):
        crystal(b, rng.uniform(6, 314), 121, rng.uniform(4, 10), rng.uniform(-35, 35), p, 0.8)
    b.veil(p, 0.26)
    return Interior(glows=tuple(glows), glow=p.light)


def sunken_lake(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """An underground lake: daylight falling through a hole in the roof, vines, a thin waterfall."""
    rock(b, p, rng, 3, 20)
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
    pool(b, p, rng, water_y, mix(p.top, p.light, 0.14))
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
    rock(b, p, rng, 3, 10)
    caps = [(*mushroom(b, x, y, height, p, rng), height * 0.8) for x, y, height in (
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
    ground(b, mix(p.far, p.near, 0.4), rng, 122)
    b.veil(p, 0.22)
    return Interior(glows=tuple(caps), steam=tuple(steam), water=tuple(pools), glow=p.light)


def quarry_works(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The old diggings: a guardian half carved out of the rock, props and planks, a cart on its rails, lamps."""
    rock(b, p, rng, 2, 26)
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
    rock(b, p, rng, 2, 26)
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
    rock(b, p, rng, 3, 18)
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
    ground(b, mix(ice, WHITE, 0.25), rng, 121)
    for x in (84, 262, 130):
        cluster(b, x, 121, 16, p, rng, 0.8)
    b.veil(p, 0.28)
    return Interior(glows=((170, 60, 60), (148, 96, 40), (210, 92, 44)), glow=p.light)
