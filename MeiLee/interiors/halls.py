"""The monastery's halls: where the monks read, meet, train and pray."""

from __future__ import annotations

import math
import random

import pygame

from ..palette import Palette, mix, shade
from ..raster import Point
from .brush import BRONZE, EMBER, FLOOR, GOLD, PAPER, RED, WHITE, WIDTH, WOOD, Brush, Interior
from .fittings import beams, candle, colonnade, lantern, lattice, scroll_shelf, wainscot


def scroll_library(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Shelves of scrolls and books to the ceiling, a reader's round window."""
    b.fade((52, 36, 32), (84, 54, 40))
    for x, w in ((10, 58), (76, 58), (202, 58), (268, 46)):
        for k in range(8):
            scroll_shelf(b, x, 17 + k * 12.6, w, rng, WOOD)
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
    candle(b, 187, 100, 6)
    b.veil(p, 0.28)
    lamps = ((72, 38, 22), (265, 38, 22), (168, 20, 18))
    for x, y, _ in lamps:
        lantern(b, x, y, 0.85, (214, 128, 60))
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
        lantern(b, x, y, 0.85, (120, 178, 150))
    return Interior(lamps=lamps, glows=((160, 76, 34),), glow=(96, 220, 168))


def founders_shrine(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """The nun Lan Yue in stone, the first block of the monastery on her back, over tiers of candles."""
    b.fade((58, 24, 30), (112, 46, 36))
    beams(b)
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
    colonnade(b, p, (106, 214), 8)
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
            candle(b, x, y, 3.5 + rng.uniform(0, 3))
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
    wainscot(b, (116, 56, 44))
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
    colonnade(b, p, (36, 112 - 1, 209, 284), 6, top=8)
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
        lantern(b, x, y, 0.8)
    return Interior(lamps=lamps)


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
        lantern(b, x, y, size, cord=14 * size)
    return Interior(lamps=tuple((x, y, r) for x, y, r, _ in lamps), glows=((160, 70, 26),), glow=(226, 170, 84))


def incense_hall(b: Brush, p: Palette, rng: random.Random) -> Interior:
    """Coils of incense hanging from the ceiling like bells, and a bronze burner as big as a boat."""
    b.fade((52, 26, 34), (116, 60, 44))
    beams(b)
    lattice(b, 20, 34, 40, 44, (232, 170, 96), shade(WOOD, 0.45), 5)
    lattice(b, 260, 34, 40, 44, (232, 170, 96), shade(WOOD, 0.45), 5)
    b.disc(shade(GOLD, 0.6), 160, 56, 32)                             # a round carved panel of clouds
    b.disc(shade((54, 88, 86), 0.8), 160, 56, 29)
    for _ in range(13):
        a, r = rng.uniform(0, math.tau), rng.uniform(4, 22)
        b.disc(shade((120, 160, 148), rng.uniform(0.6, 0.9)), 160 + math.cos(a) * r, 56 + math.sin(a) * r,
               rng.uniform(2.4, 4.6), 0.9)
    colonnade(b, p, (6, 82, 238, 314), 8)
    wainscot(b, (116, 58, 46))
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
    wainscot(b, (92, 58, 50))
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
        lantern(b, x, y, 0.9, (222, 120, 56))
    return Interior(lamps=lamps)
