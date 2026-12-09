"""Art for the things to find and use: crates, barrels, books on lecterns, treasures and bursts.

Everything is drawn by code at any ``detail`` (pixels per world unit) and
kept once made. Round things (barrels, peaches, coins) are shaded per pixel
with numpy, drawn a few times larger and smoothed down so their edges are
soft; crates are drawn plank by plank. :func:`draw_burst` draws the short
flourishes (splinters, staves, sparkles, paper shreds) as a pure function of
their age.
"""

from __future__ import annotations

import math
import random

import numpy as np
import pygame

from .items import BURST_LIFE, Burst, Loot
from .level import TILE
from .scenery import PALETTES, Colour, mix, shade

SS = 3                                   # supersampling of the round things
WOOD = (184, 132, 76)
WOOD_DARK = (120, 78, 44)
OUTLINE = (52, 32, 20)
IRON = (82, 84, 94)
GOLD = (232, 190, 74)
PAPER = (240, 214, 112)
RED_INK = (186, 40, 32)
BARREL_STEPS = 8                         # drawings of a rolling barrel, half a turn apart in total
BARREL_LOOK = 1.45                       # barrels are drawn this much bigger than their tile
GRAVITY = 420.0                          # units/s^2, for the flying pieces of a burst


def _from_rgba(rgba: np.ndarray) -> pygame.Surface:
    """A surface from an (h, w, 4) float array in 0..255."""
    h, w, _ = rgba.shape
    surface = pygame.Surface((w, h), pygame.SRCALPHA)
    pygame.surfarray.blit_array(surface, np.clip(rgba[..., :3], 0, 255).astype(np.uint8).swapaxes(0, 1))
    alpha = pygame.surfarray.pixels_alpha(surface)
    alpha[:, :] = np.clip(rgba[..., 3], 0, 255).astype(np.uint8).T
    del alpha
    return surface


def _soften(big: pygame.Surface, size: tuple[int, int]) -> pygame.Surface:
    return pygame.transform.smoothscale(big, size)


class PropArt:
    """The props and treasures at one detail, drawn once and kept."""

    def __init__(self, detail: int):
        self.d = detail
        self.t = TILE * detail
        self._cache: dict[tuple, pygame.Surface] = {}

    def _keep(self, key: tuple, make) -> pygame.Surface:
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    # ------------------------------------------------------------- crates
    def crate(self, theme: str, variant: int = 0) -> pygame.Surface:
        """A braced wooden crate filling one tile."""
        return self._keep(("crate", theme, variant % 2), lambda: self._crate(theme, variant % 2))

    def _crate(self, theme: str, variant: int) -> pygame.Surface:
        d, t = self.d, self.t
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        line = max(1, d // 2)
        s.fill(shade(WOOD, 0.92))
        for k, y in enumerate((0, t // 3, 2 * t // 3)):           # planks, each a little different
            s.fill(shade(WOOD, (0.96, 1.04, 0.9)[(k + variant) % 3]), (0, y, t, t // 3 + 1))
            s.fill(shade(WOOD, 0.7), (0, y, t, line))
        frame = round(1.3 * d)
        for rect in ((0, 0, t, frame), (0, t - frame, t, frame), (0, 0, frame, t), (t - frame, 0, frame, t)):
            s.fill(shade(WOOD_DARK, 1.1), rect)
        s.fill(shade(WOOD, 1.25), (frame, frame, t - 2 * frame, line))  # light along the top inside
        a, b = ((frame, t - frame), (t - frame, frame)) if variant == 0 else ((frame, frame), (t - frame, t - frame))
        pygame.draw.line(s, WOOD_DARK, a, b, round(1.5 * d))
        pygame.draw.line(s, shade(WOOD, 1.2), (a[0], a[1] - line), (b[0], b[1] - line), line)
        s.fill(shade(WOOD, 1.3), (0, 0, t, line))                     # lit top edge
        s.fill(shade(WOOD_DARK, 0.7), (t - line, 0, line, t))         # shaded right edge
        s.fill(shade(WOOD_DARK, 0.6), (0, t - line, t, line))
        for nx, ny in ((frame // 2, frame // 2), (t - frame // 2 - 1, frame // 2), (frame // 2, t - frame // 2 - 1),
                       (t - frame // 2 - 1, t - frame // 2 - 1)):
            s.fill((70, 66, 64), (nx - line // 2, ny - line // 2, line, line))
        pygame.draw.rect(s, OUTLINE, s.get_rect(), line)
        p = PALETTES[theme]
        if p.cap_kind == "snow":                                      # a pillow of snow on top
            pygame.draw.ellipse(s, p.cap, (-d, -d, t + 2 * d, 3 * d))
        elif p.cap_kind == "moss":
            s.fill(p.cap, (0, 0, t, line))
        return s

    # ------------------------------------------------------------- barrels
    def barrel(self, theme: str) -> pygame.Surface:
        """A big barrel standing on one tile, overhanging it: bulging staves, two iron hoops and a lid."""
        return self._keep(("barrel", theme), lambda: self._barrel(theme))

    def _barrel(self, theme: str) -> pygame.Surface:
        t = round(self.t * BARREL_LOOK)
        n = t * SS
        ys, xs = np.mgrid[0:n, 0:n].astype(np.float32) / n * TILE            # in tile units, scaled to the canvas
        half = 2.9 + 0.6 * np.sin(np.pi * (ys + 0.2) / TILE)
        u = (xs - TILE / 2) / half
        inside = (np.abs(u) <= 1) & (ys >= 0.6)
        light = 0.62 + 0.5 * np.clip(np.cos(np.clip(u + 0.35, -1.6, 1.6) * np.pi / 2), 0, 1) ** 0.8
        rgb = np.array(WOOD, np.float32) * light[..., None]
        seams = np.min(np.abs(u[..., None] - np.array([-0.62, -0.2, 0.22, 0.64])), axis=-1) < 0.05
        rgb[seams] *= 0.72
        for hoop in (2.0, 6.2):
            band = np.abs(ys - hoop) < 0.55
            rgb[band] = np.array(IRON, np.float32) * (0.7 + 0.6 * light[band][..., None])
        lid = ((xs - TILE / 2) / 3.1) ** 2 + ((ys - 1.0) / 0.75) ** 2 <= 1
        rgb[lid] = np.array(shade(WOOD, 1.15), np.float32)
        rim = lid & (((xs - TILE / 2) / 3.1) ** 2 + ((ys - 1.0) / 0.75) ** 2 > 0.6)
        rgb[rim] = np.array(shade(WOOD_DARK, 1.0), np.float32)
        inside |= lid
        edge = inside & ~(np.roll(inside, SS, 0) & np.roll(inside, -SS, 0) & np.roll(inside, SS, 1)
                          & np.roll(inside, -SS, 1))
        rgb[edge] = np.array(OUTLINE, np.float32)
        rgba = np.concatenate([rgb, (inside * 255.0)[..., None]], axis=-1)
        s = _soften(_from_rgba(rgba), (t, t))
        p = PALETTES[theme]
        if p.cap_kind == "snow":
            k = self.d * BARREL_LOOK
            pygame.draw.ellipse(s, p.cap, (round(1.6 * k), 0, round(4.8 * k), round(1.6 * k)))
        return s

    def rolling(self, spin: float) -> pygame.Surface:
        """A barrel on its side seen end-on, its head boards turned by ``spin`` radians."""
        step = round(spin / math.pi * BARREL_STEPS) % BARREL_STEPS
        return self._keep(("rolling", step), lambda: self._rolling(step * math.pi / BARREL_STEPS))

    def _rolling(self, angle: float) -> pygame.Surface:
        size = round(7.4 * BARREL_LOOK * self.d)
        n = size * SS
        ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
        r = n / 2
        dx, dy = (xs - r + 0.5) / r, (ys - r + 0.5) / r
        dist = np.hypot(dx, dy)
        inside = dist <= 1
        light = 0.75 + 0.35 * np.clip(-(dx + dy) * 0.7, -1, 1)
        rgb = np.array(shade(WOOD, 1.05), np.float32) * light[..., None]
        v = dx * math.cos(angle) + dy * math.sin(angle)
        boards = np.abs(((v + 1) * 1.5) % 1 - 0.5) > 0.44
        rgb[boards & (dist < 0.8)] *= 0.7
        ring = dist > 0.78
        rgb[ring] = np.array(IRON, np.float32) * (0.8 + 0.4 * light[ring][..., None])
        rgb[(dist > 0.93) & inside] = np.array(OUTLINE, np.float32)
        rgba = np.concatenate([rgb, (inside * 255.0)[..., None]], axis=-1)
        return _soften(_from_rgba(rgba), (size, size))

    # ------------------------------------------------------------- books
    def lectern(self, read: bool) -> pygame.Surface:
        """A wooden lectern with a book: open and waiting, or closed once read. 10 x 14 units, feet at the bottom."""
        return self._keep(("lectern", read), lambda: self._lectern(read))

    def _lectern(self, read: bool) -> pygame.Surface:
        d = self.d
        w, h = 10 * d, 14 * d
        s = pygame.Surface((w, h), pygame.SRCALPHA)
        line = max(1, d // 2)
        wood, dark = (150, 82, 48), (96, 50, 30)
        pygame.draw.polygon(s, dark, [(2 * d, h), (8 * d, h), (7 * d, h - 2 * d), (3 * d, h - 2 * d)])   # foot
        s.fill(wood, (4 * d, 6 * d, 2 * d, h - 8 * d))                                                  # post
        s.fill(shade(wood, 1.25), (4 * d, 6 * d, line, h - 8 * d))
        desk = [(0, 5 * d), (10 * d, 3 * d), (10 * d, 5 * d), (0, 7 * d)]
        pygame.draw.polygon(s, wood, desk)
        pygame.draw.lines(s, OUTLINE, True, desk, line)
        if read:
            cover = [(1 * d, 4 * d), (9 * d, 2.4 * d), (9 * d, 3.6 * d), (1 * d, 5.2 * d)]
            pygame.draw.polygon(s, (150, 34, 36), cover)
            pygame.draw.lines(s, (60, 16, 16), True, cover, line)
            pygame.draw.line(s, GOLD, (5 * d, 3.2 * d), (5 * d, 4.4 * d), line)
            pygame.draw.line(s, RED_INK, (6 * d, 3.3 * d), (6.4 * d, 6.5 * d), line)         # ribbon
        else:
            left = [(0.6 * d, 4.2 * d), (5 * d, 1.2 * d), (5 * d, 3.6 * d), (0.6 * d, 5.6 * d)]
            right = [(5 * d, 1.2 * d), (9.4 * d, 0.6 * d), (9.4 * d, 2.6 * d), (5 * d, 3.6 * d)]
            pygame.draw.polygon(s, (250, 240, 214), left)
            pygame.draw.polygon(s, (236, 222, 190), right)
            for k in range(3):                                         # lines of writing
                f = 0.3 + k * 0.2
                pygame.draw.line(s, (120, 100, 80), (1.3 * d, (4.4 - k * 0.5) * d - f * d),
                                 (4.4 * d, (2.4 - k * 0.5) * d + f * d * 0.3), max(1, d // 3))
            pygame.draw.lines(s, OUTLINE, True, left, line)
            pygame.draw.lines(s, OUTLINE, True, right, line)
        return s

    def glow(self, size: int, colour: Colour) -> pygame.Surface:
        """A round soft light for additive blending."""
        def make() -> pygame.Surface:
            ys, xs = np.mgrid[0:size, 0:size]
            r2 = ((xs - size / 2) ** 2 + (ys - size / 2) ** 2) / (size / 2) ** 2
            rgb = (np.array(colour, np.float32) * np.exp(-r2 * 3.5)[..., None]).astype(np.uint8)
            return pygame.surfarray.make_surface(rgb.swapaxes(0, 1))
        return self._keep(("glow", size, colour), make)

    # ------------------------------------------------------------- treasures
    def treasure(self, kind: Loot) -> pygame.Surface:
        """Coins on a cord, a peach or a paper charm, about 6 x 7 units."""
        return self._keep(("treasure", kind), {Loot.COINS: self._coins, Loot.PEACH: self._peach,
                                              Loot.CHARM: self._charm}[kind])

    def _coins(self) -> pygame.Surface:
        d = self.d
        w, h = 6 * d * SS, 8 * d * SS
        big = pygame.Surface((w, h), pygame.SRCALPHA)
        u = d * SS
        pygame.draw.line(big, (170, 30, 30), (3 * u, 0), (3 * u, 7 * u), max(1, u // 2))
        for k, cy in enumerate((1.7, 3.6, 5.5)):
            centre = (3 * u + (k - 1) * u * 0.3, cy * u)
            pygame.draw.circle(big, shade(GOLD, 0.62), centre, 1.75 * u)
            pygame.draw.circle(big, GOLD, centre, 1.5 * u)
            pygame.draw.circle(big, shade(GOLD, 1.18), (centre[0] - 0.4 * u, centre[1] - 0.4 * u), 0.8 * u)
            hole = pygame.Rect(0, 0, round(0.9 * u), round(0.9 * u))
            hole.center = (round(centre[0]), round(centre[1]))
            big.fill(shade(GOLD, 0.45), hole)
        pygame.draw.line(big, (200, 40, 36), (3 * u, 7 * u), (2.4 * u, 8 * u - 1), max(1, u // 2))   # tassel
        pygame.draw.line(big, (200, 40, 36), (3 * u, 7 * u), (3.6 * u, 8 * u - 1), max(1, u // 2))
        return _soften(big, (6 * d, 8 * d))

    def _peach(self) -> pygame.Surface:
        d = self.d
        n = 7 * d * SS
        ys, xs = np.mgrid[0:n, 0:n].astype(np.float32) / (d * SS)               # units
        cx, cy, r = 3.5, 4.2, 2.7
        dx, dy = (xs - cx) / r, (ys - cy) / r
        dist = np.hypot(dx, dy * 1.05)
        inside = dist <= 1
        blush = np.clip(0.5 + 0.6 * (dx - dy) * 0.5, 0, 1)[..., None]
        rgb = np.array((250, 196, 120), np.float32) * (1 - blush) + np.array((238, 108, 112), np.float32) * blush
        rgb *= (0.8 + 0.3 * np.clip(-(dx + dy) * 0.6 + 0.3, 0, 1))[..., None]
        cleft = (np.abs(dx + 0.12 * dy) < 0.06) & (dy < 0.2) & inside
        rgb[cleft] *= 0.78
        rgb[(dist > 0.9) & inside] = np.array((150, 60, 60), np.float32)
        rgba = np.concatenate([rgb, (inside * 255.0)[..., None]], axis=-1)
        big = _from_rgba(rgba)
        u = d * SS
        pygame.draw.line(big, (96, 64, 36), (3.5 * u, 1.6 * u), (3.8 * u, 0.4 * u), max(1, u // 2))
        pygame.draw.ellipse(big, (88, 156, 70), (3.9 * u, 0.2 * u, 2.6 * u, 1.3 * u))
        pygame.draw.line(big, (60, 116, 50), (4.0 * u, 0.85 * u), (6.3 * u, 0.85 * u), max(1, u // 3))
        return _soften(big, (7 * d, 7 * d))

    def _charm(self) -> pygame.Surface:
        d = self.d
        u = d * SS
        w, h = 5 * u, 8 * u
        big = pygame.Surface((w, h), pygame.SRCALPHA)
        paper = pygame.Rect(round(0.6 * u), round(0.4 * u), round(3.8 * u), round(7.0 * u))
        big.fill(shade(PAPER, 0.8), paper.move(round(0.3 * u), round(0.3 * u)))
        big.fill(PAPER, paper)
        pygame.draw.rect(big, RED_INK, paper.inflate(-round(0.8 * u), -round(0.8 * u)), max(1, u // 3))
        ink = max(2, u // 2)
        pygame.draw.circle(big, RED_INK, (2.5 * u, 2.3 * u), 0.9 * u, ink)       # brush marks of a ward
        pygame.draw.line(big, RED_INK, (2.5 * u, 3.4 * u), (2.5 * u, 6.4 * u), ink)
        pygame.draw.line(big, RED_INK, (1.6 * u, 4.4 * u), (3.4 * u, 4.2 * u), ink)
        pygame.draw.line(big, RED_INK, (1.8 * u, 5.6 * u), (3.2 * u, 5.4 * u), ink)
        return _soften(big, (5 * d, 8 * d))


# ----------------------------------------------------------------- bursts
def _pieces(burst: Burst, count: int) -> list[tuple[float, float, float, float]]:
    """Speeds (units/s), spin and size of the flying pieces, the same every frame."""
    rng = random.Random(f"{burst.kind}:{burst.x:.1f}:{burst.y:.1f}")
    return [(rng.uniform(-110, 110), rng.uniform(-170, -50), rng.uniform(-14, 14), rng.uniform(0.7, 1.3))
            for _ in range(count)]


def draw_burst(surface: pygame.Surface, burst: Burst, now: float, d: int, text) -> None:
    """A burst as it is ``now`` (game time), in pixels at ``d`` per unit; ``text`` draws the points."""
    age = now - burst.born
    if not 0 <= age < BURST_LIFE:
        return
    x0, y0 = burst.x * d, burst.y * d
    fade = 1 - age / BURST_LIFE
    if burst.kind in ("splinters", "staves", "charm"):
        colours = {"splinters": (WOOD, WOOD_DARK), "staves": (shade(WOOD, 0.95), IRON),
                   "charm": (PAPER, RED_INK)}[burst.kind]
        length, width = {"splinters": (2.6, 0.9), "staves": (4.5, 1.2), "charm": (1.8, 1.4)}[burst.kind]
        for k, (vx, vy, spin, size) in enumerate(_pieces(burst, 10)):
            if burst.kind == "charm":
                vy *= 0.5                                         # paper flutters
            px = x0 + vx * age * d
            py = y0 + (vy * age + GRAVITY * age * age / (2 if burst.kind != "charm" else 6)) * d
            a = spin * age
            hl, hw = length * size * d / 2 * fade ** 0.3, width * size * d / 2
            ca, sa = math.cos(a), math.sin(a)
            corners = [(px + ca * ex - sa * ey, py + sa * ex + ca * ey)
                       for ex, ey in ((-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw))]
            pygame.draw.polygon(surface, colours[k % 2], corners)
        if burst.kind == "charm" and age < 0.4:
            pygame.draw.circle(surface, mix(RED_INK, (255, 230, 200), age / 0.4), (x0, y0), (4 + 40 * age) * d,
                               max(1, d // 2))
    elif burst.kind == "sparkle":
        if age > 0.6:
            return
        k = age / 0.6
        colour = mix((255, 250, 220), (120, 100, 60), k)
        for ray in range(8):
            a = ray * math.pi / 4 + 0.3
            r0, r1 = (2 + 8 * k) * d, (3 + 12 * k) * d
            pygame.draw.line(surface, colour, (x0 + math.cos(a) * r0, y0 + math.sin(a) * r0),
                             (x0 + math.cos(a) * r1, y0 + math.sin(a) * r1), max(1, d // 2))
    elif burst.kind == "points":
        label = f"+{burst.value}"
        px = max(1, d // 2)
        colour = mix((255, 236, 150), (150, 120, 60), age / BURST_LIFE)
        text.draw(surface, label, round(x0 - text.width(label, px) / 2), round(y0 - (4 + 14 * age) * d), colour, px,
                  shadow=True)
