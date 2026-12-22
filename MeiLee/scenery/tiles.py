"""The tiles of a room: stone, wood, ladders, grass and gates, one set per theme."""

from __future__ import annotations

import math
import random
from collections.abc import Callable, Hashable

import pygame

from ..blockart import BlockArt
from ..level import CLIMB_LOOKS, COLUMNS, ROWS, SOLID, TILE, Room, Tile
from ..palette import PALETTES, Colour, Palette, shade
from ..waterside import paint_stilts
from .backdrops import backdrop, room_seed


class TileArt:
    """The tiles of one theme at one detail, drawn once and kept."""

    VARIANTS = 4

    def __init__(self, theme: str, detail: int) -> None:
        self.theme, self.p, self.d, self.t = theme, PALETTES[theme], detail, TILE * detail
        self._cache: dict[tuple, pygame.Surface] = {}

    def _keep(self, key: tuple[Hashable, ...], make: Callable[[], pygame.Surface]) -> pygame.Surface:
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def stone(self, variant: int, bricks: str = "ashlar") -> pygame.Surface:
        v = variant % self.VARIANTS
        make = {"ashlar": self._stone, "rubble": self._rubble, "blocks": self._blocks,
                "herringbone": self._herringbone}[bricks]
        return self._keep(("stone", bricks, v), lambda: make(v))

    def _brick(self, s: pygame.Surface, r: pygame.Rect, tone: Colour, rng: random.Random) -> None:
        """One bevelled stone with a little grain."""
        d, gap = self.d, max(1, self.d // 2)
        s.fill(tone, r)
        s.fill(shade(tone, 1.16), (r.x, r.y, r.w, gap))
        s.fill(shade(tone, 1.08), (r.x, r.y, gap, r.h))
        s.fill(shade(tone, 0.76), (r.x, r.bottom - gap, r.w, gap))
        s.fill(shade(tone, 0.86), (r.right - gap, r.y, gap, r.h))
        for _ in range(r.w * r.h // (6 * d * d)):
            x, y = rng.randrange(r.x, max(r.x + 1, r.right)), rng.randrange(r.y, max(r.y + 1, r.bottom))
            s.fill(shade(tone, rng.uniform(0.84, 1.12)), (x, y, max(1, d // 2), max(1, d // 2)))

    def _rubble(self, variant: int) -> pygame.Surface:
        """Field stones of all sizes set in deep mortar."""
        t, d, p = self.t, self.d, self.p
        rng = random.Random(variant * 104729 + 3)
        s = pygame.Surface((t, t))
        s.fill(shade(p.mortar, 0.85))
        for _ in range(7):
            w, h = rng.randint(3, 5) * d, rng.randint(2, 4) * d
            x, y = rng.randrange(-d, t - w + d), rng.randrange(-d, t - h + d)
            tone = shade(p.stone, rng.uniform(0.8, 1.12))
            pygame.draw.ellipse(s, shade(tone, 0.72), (x, y + d // 2, w, h))
            pygame.draw.ellipse(s, tone, (x, y, w, h - d // 2))
            pygame.draw.ellipse(s, shade(tone, 1.2), (x + w // 4, y + d // 3, w // 2, max(1, h // 4)))
        return s

    def _blocks(self, variant: int) -> pygame.Surface:
        """Large dressed blocks: one per tile, with a chiselled margin."""
        t, d, p = self.t, self.d, self.p
        rng = random.Random(variant * 7907 + 11)
        s = pygame.Surface((t, t))
        s.fill(p.mortar)
        gap = max(1, d // 2)
        r = pygame.Rect(gap, gap, t - gap, t - gap)
        tone = shade(p.stone, rng.uniform(0.9, 1.06))
        self._brick(s, r, tone, rng)
        inner = r.inflate(-3 * d, -3 * d)
        pygame.draw.rect(s, shade(tone, 0.9), inner, max(1, d // 2))
        return s

    def _herringbone(self, variant: int) -> pygame.Surface:
        """Small bricks laid in a zigzag."""
        t, d, p = self.t, self.d, self.p
        rng = random.Random(variant * 6007 + 5)
        s = pygame.Surface((t, t))
        s.fill(p.mortar)
        long, short, gap = t // 2, t // 4, max(1, d // 2)
        for k in range(-2, 4):
            for j in range(-1, 3):
                x, y = k * short + j * short, j * long - k * short
                tone = shade(p.stone, rng.uniform(0.82, 1.1))
                self._brick(s, pygame.Rect(x + gap, y + gap, long - gap, short - gap), tone, rng)
                self._brick(s, pygame.Rect(x + long - short + gap, y + short + gap, short - gap, long - gap), tone, rng)
        return s

    def _stone(self, variant: int) -> pygame.Surface:
        t, d, p = self.t, self.d, self.p
        rng = random.Random(variant * 7919 + len(self.theme))
        s = pygame.Surface((t, t))
        s.fill(p.mortar)
        gap = max(1, d // 2)
        course = t // 2
        for row in range(2):
            split = (t // 2) if (variant + row) % 2 else (t // 4 if variant % 3 == 0 else 3 * t // 4)
            for x0, x1 in ((0, split), (split, t)):
                tone = shade(p.stone, rng.uniform(0.86, 1.08))
                r = pygame.Rect(x0 + gap, row * course + gap, x1 - x0 - gap, course - gap)
                if r.w <= 2 * gap:
                    continue
                s.fill(tone, r)
                s.fill(shade(tone, 1.16), (r.x, r.y, r.w, gap))
                s.fill(shade(tone, 1.08), (r.x, r.y, gap, r.h))
                s.fill(shade(tone, 0.76), (r.x, r.bottom - gap, r.w, gap))
                s.fill(shade(tone, 0.86), (r.right - gap, r.y, gap, r.h))
                for _ in range(r.w * r.h // (5 * d * d)):
                    x, y = rng.randrange(r.x + gap, r.right - gap), rng.randrange(r.y + gap, r.bottom - gap)
                    s.fill(shade(tone, rng.uniform(0.84, 1.12)), (x, y, max(1, d // 2), max(1, d // 2)))
                if rng.random() < 0.25 and r.w > 6 * gap:
                    x = rng.randrange(r.x + 2 * gap, r.right - 2 * gap)
                    pygame.draw.lines(s, shade(tone, 0.7), False,
                                      [(x, r.y + gap), (x + d, r.y + r.h // 2), (x - d // 2, r.bottom - gap)],
                                      max(1, d // 2))
        return s

    def platform(self) -> pygame.Surface:
        return self._keep(("platform",), self._platform)

    def _platform(self) -> pygame.Surface:
        t, d, p = self.t, self.d, self.p
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        h = t // 2 - d // 2
        s.fill(p.wood, (0, 0, t, h))
        s.fill(shade(p.wood, 1.3), (0, 0, t, max(1, d // 2) + 1))
        s.fill(shade(p.wood, 0.55), (0, h - d, t, d))
        for k, y in enumerate((h // 3, 2 * h // 3)):
            pts = [(x, y + round(math.sin(x / (3 * d) + k) * d * 0.5)) for x in range(0, t + 1, d)]
            pygame.draw.lines(s, shade(p.wood, 0.8), False, pts, max(1, d // 2))
        s.fill(shade(p.wood, 0.6), (0, 0, max(1, d // 2), h))
        for x in (2 * d, t - 3 * d):
            s.fill((70, 64, 66), (x, h // 2 - d // 2, d, d))
            s.fill((150, 146, 140), (x, h // 2 - d // 2, max(1, d // 2), max(1, d // 2)))
        return s

    def ladder(self) -> pygame.Surface:
        return self._keep(("ladder",), self._ladder)

    def net(self) -> pygame.Surface:
        return self._keep(("net",), self._net)

    def _net(self) -> pygame.Surface:
        """A knotted rope climbing net: diagonal mesh with knots."""
        t, d = self.t, self.d
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        rope = (150, 122, 84)
        w = max(1, round(0.7 * d))
        step = t // 2
        for k in range(-1, 3):
            pygame.draw.line(s, shade(rope, 0.7), (k * step, 0), (k * step + t, t), w + 1)
            pygame.draw.line(s, rope, (k * step, 0), (k * step + t, t), w)
            pygame.draw.line(s, shade(rope, 0.7), (k * step + t, 0), (k * step, t), w + 1)
            pygame.draw.line(s, rope, (k * step + t, 0), (k * step, t), w)
        for x in (0, step, t):
            for y in (0, step, t):
                pygame.draw.circle(s, shade(rope, 0.6), (x, y), max(1, d))
                pygame.draw.circle(s, shade(rope, 1.15), (x, y), max(1, d // 2))
        return s

    def vine(self, variant: int) -> pygame.Surface:
        return self._keep(("vine", variant % 2), lambda: self._vine(variant % 2))

    def _vine(self, variant: int) -> pygame.Surface:
        """A thick hanging vine with leaves on alternating sides."""
        t, d = self.t, self.d
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        stem, leaf = (70, 92, 40), (84, 150, 60)
        pts = [(t // 2 + round(math.sin(y / (2.0 * d) + variant * 2) * 1.2 * d), y) for y in range(0, t + 1, d)]
        pygame.draw.lines(s, shade(stem, 0.6), False, pts, max(2, round(1.6 * d)))
        pygame.draw.lines(s, stem, False, pts, max(1, d))
        for k, y in enumerate((t // 4, 3 * t // 4)):
            side = 1 if (k + variant) % 2 else -1
            cx = t // 2 + side * 2 * d
            pygame.draw.ellipse(s, shade(leaf, 0.7), (cx - 2 * d, y - d, 4 * d, 2 * d + d // 2))
            pygame.draw.ellipse(s, leaf, (cx - 2 * d, y - d, 4 * d, 2 * d))
            pygame.draw.line(s, shade(leaf, 1.3), (t // 2, y), (cx + side * d, y), max(1, d // 3))
        return s

    def _ladder(self) -> pygame.Surface:
        t, d, p = self.t, self.d, self.p
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        rail_w = max(2, round(1.4 * d))
        rails = (round(t * 0.16), round(t * 0.84) - rail_w)
        for y in (t // 4, 3 * t // 4):
            rung = pygame.Rect(rails[0], y - d // 2, rails[1] + rail_w - rails[0], max(2, d))
            s.fill(shade(p.ladder, 0.9), rung)
            s.fill(shade(p.ladder, 1.25), (rung.x, rung.y, rung.w, max(1, d // 3)))
            s.fill(shade(p.ladder, 0.6), (rung.x, rung.bottom - max(1, d // 3), rung.w, max(1, d // 3)))
        for x in rails:
            for k in range(rail_w):
                f = 0.65 + 0.7 * math.sin(math.pi * (k + 0.5) / rail_w)
                s.fill(shade(p.ladder, f), (x + k, 0, 1, t))
            if p.ladder_kind == "bamboo":
                for y in (0, t // 2):
                    s.fill(shade(p.ladder, 0.6), (x - 1, y, rail_w + 2, max(1, d // 2)))
            elif p.ladder_kind == "rope":
                for y in range(0, t, 2 * d):
                    pygame.draw.line(s, shade(p.ladder, 0.6), (x, y), (x + rail_w, y + d), max(1, d // 3))
        if p.ladder_kind != "wood":
            tie = (140, 104, 64) if p.ladder_kind == "bamboo" else shade(p.ladder, 0.7)
            for y in (t // 4, 3 * t // 4):
                for x in rails:
                    pygame.draw.line(s, tie, (x - 1, y - d), (x + rail_w + 1, y + d), max(1, d // 2))
        return s

    def spikes(self) -> pygame.Surface:
        return self._keep(("spikes",), self._spikes)

    def _spikes(self) -> pygame.Surface:
        t, d = self.t, self.d
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        base = round(1.5 * d)
        s.fill((54, 54, 62), (0, t - base, t, base))
        s.fill((96, 96, 108), (0, t - base, t, max(1, d // 2)))
        n = 3
        for k in range(n):
            x0, x1 = k * t / n + d * 0.4, (k + 1) * t / n - d * 0.4
            tip = ((x0 + x1) / 2, t * 0.28)
            pygame.draw.polygon(s, (214, 218, 228), [(x0, t - base), tip, ((x0 + x1) / 2, t - base)])
            pygame.draw.polygon(s, (120, 124, 140), [((x0 + x1) / 2, t - base), tip, (x1, t - base)])
            s.fill((255, 255, 255), (round(tip[0]) - max(1, d // 4), round(tip[1]), max(1, d // 2), d))
        return s

    def vent(self) -> pygame.Surface:
        return self._keep(("vent",), self._vent)

    def _vent(self) -> pygame.Surface:
        t, d = self.t, self.d
        s = self.stone(1).copy()
        grate = pygame.Rect(d, 0, t - 2 * d, 3 * d)
        s.fill((40, 40, 48), grate)
        for k in range(4):
            slot = pygame.Rect(grate.x + d + k * (grate.w - 2 * d) // 4, grate.y + d // 2, max(2, d), grate.h - d)
            s.fill((255, 132, 40), slot)
            s.fill((255, 212, 120), (slot.x, slot.bottom - max(1, d // 2), slot.w, max(1, d // 2)))
        for x in (grate.x, grate.right - d):
            s.fill((120, 120, 132), (x, grate.y + d, max(1, d // 2) + 1, max(1, d // 2) + 1))
        return s

    def gate(self) -> pygame.Surface:
        return self._keep(("gate",), self._gate)

    def _gate(self) -> pygame.Surface:
        t, d = self.t, self.d
        s = pygame.Surface((t, t), pygame.SRCALPHA)
        s.fill((84, 12, 18), (0, 0, t, t))
        bar_w = 2 * d
        for x in (d, t // 2 - d, t - 3 * d):
            for k in range(bar_w):
                f = 0.6 + 0.8 * math.sin(math.pi * (k + 0.5) / bar_w)
                s.fill(shade((176, 34, 38), f), (x + k, 0, 1, t))
        band = pygame.Rect(0, t // 2 - d, t, 2 * d)
        s.fill((236, 190, 74), band)
        s.fill((255, 238, 160), (0, band.y, t, max(1, d // 2)))
        s.fill((150, 104, 30), (0, band.bottom - max(1, d // 2), t, max(1, d // 2)))
        for x in (2 * d, t // 2, t - 2 * d):
            pygame.draw.circle(s, (255, 232, 150), (x, t // 2), max(1, d // 2) + 1)
        return s


def _exposed(room: Room, col: int, row: int) -> bool:
    return row == 0 or room.tile(col, row - 1) not in SOLID | {Tile.WATER}


def render_static(room: Room, detail: int, volcano_chance: float = 0.0) -> pygame.Surface:
    """Backdrop and the tiles that never change, flattened into one still picture."""
    t = TILE * detail
    surface = backdrop(room.theme, COLUMNS * t, ROWS * t, room_seed(room), detail, volcano_chance,
                       room.look("backdrop"))
    surface.blit(paint_tiles(room, detail), (0, 0))
    return surface


def paint_tiles(room: Room, detail: int) -> pygame.Surface:
    """The tiles that never change, with soft shadows under ledges, on a clear layer."""
    art = TileArt(room.theme, detail)
    t, d = art.t, detail
    w, h = COLUMNS * t, ROWS * t
    surface = shadow = pygame.Surface((w, h), pygame.SRCALPHA)
    walls_behind = art.p.kind != "sky"          # under-ledge shadows need a wall behind to fall on
    for row in range(ROWS):
        for col in range(COLUMNS):
            tile = room.tile(col, row)
            if walls_behind and tile in (Tile.STONE, Tile.VENT, Tile.PLATFORM) and row + 1 < ROWS and \
                    room.tile(col, row + 1) not in SOLID:
                for k in range(4):
                    shadow.fill((0, 0, 0, 46 - 10 * k), ((col * t), (row + 1) * t - (t // 2 if tile is
                                Tile.PLATFORM else 0) + k * 2 * d, t, 2 * d))
            if tile in SOLID and tile is not Tile.GATE:
                for side in (-1, 1):
                    c = col + side
                    if 0 <= c < COLUMNS and room.tile(c, row) not in SOLID:
                        x = c * t if side > 0 else c * t + t - 3 * d
                        for k in range(3):
                            shadow.fill((0, 0, 0, 34 - 10 * k),
                                        (x + (k * d if side > 0 else (2 - k) * d), row * t, d, t))
    paint_stilts(surface, room, d)
    blocks = BlockArt(room.theme, d)
    rng = random.Random(room.key)
    for row in range(ROWS):
        for col in range(COLUMNS):
            tile, x, y = room.tile(col, row), col * t, row * t
            if tile is Tile.STONE:
                surface.blit(art.stone(rng.randrange(TileArt.VARIANTS), room.look("bricks")), (x, y))
            elif tile is Tile.PLATFORM:
                surface.blit(art.platform(), (x, y))
            elif tile is Tile.LADDER:
                look = CLIMB_LOOKS.get(room.char(col, row), "ladder")
                surface.blit(art.net() if look == "net" else art.vine(row) if look == "vine" else art.ladder(), (x, y))
            elif tile is Tile.SPIKES:
                surface.blit(art.spikes(), (x, y))
            elif tile is Tile.ICE:
                surface.blit(blocks.ice(rng.randrange(TileArt.VARIANTS)), (x, y))
            elif tile is Tile.DRUM:
                ends = [not 0 <= c < COLUMNS or room.tile(c, row) is not Tile.DRUM for c in (col - 1, col + 1)]
                surface.blit(blocks.drum(*ends), (x, y))
            elif tile is Tile.VENT:
                surface.blit(art.vent(), (x, y))
    for row in range(ROWS):
        for col in range(COLUMNS):
            if room.tile(col, row) in (Tile.STONE, Tile.VENT) and _exposed(room, col, row):
                draw_cap(surface, art.p, col * t, row * t, t, d, rng, room.look("grass"))
    return surface


FLOWER_COLOURS = ((236, 92, 96), (250, 214, 92), (240, 240, 250), (196, 120, 220))


def draw_cap(surface: pygame.Surface, p: Palette, x: int, y: int, t: int, d: int, rng: random.Random,
         grass: str = "tufts") -> None:
    """Grass (tufts, flowers, reeds or clover), snow, moss, frost or a polished lip on an exposed stone."""
    if p.cap_kind == "grass" and grass != "tufts":
        surface.fill(shade(p.cap, 0.7), (x, y, t, 2 * d))
        surface.fill(p.cap, (x, y, t, d + d // 2))
        if grass == "flowers":
            for _ in range(4):
                bx = x + rng.randrange(t)
                top = y - rng.randint(1, 3) * d
                pygame.draw.line(surface, shade(p.cap, 0.8), (bx, y + d), (bx, top), max(1, d // 2))
                pygame.draw.circle(surface, rng.choice(FLOWER_COLOURS), (bx, top), max(1, d))
        elif grass == "reeds":
            for _ in range(4):
                bx = x + rng.randrange(t)
                top = y - rng.randint(4, 7) * d
                pygame.draw.line(surface, shade(p.cap, rng.uniform(0.75, 1.1)), (bx, y + d),
                                 (bx + rng.randint(-d, d), top), max(1, d // 2))
                if rng.random() < 0.4:
                    surface.fill((120, 84, 50), (bx - d // 2, top, max(1, d), 2 * d))     # a seed head
        else:                                                                            # clover: dense, low, round
            for _ in range(6):
                pygame.draw.circle(surface, shade(p.cap, rng.uniform(0.85, 1.25)),
                                   (x + rng.randrange(t), y - rng.randint(0, 1) * d), max(1, d))
        return
    if p.cap_kind == "grass":
        surface.fill(shade(p.cap, 0.7), (x, y, t, 2 * d))
        surface.fill(p.cap, (x, y, t, d + d // 2))
        for _ in range(5):
            bx = x + rng.randrange(t)
            height = rng.randint(1, 3) * d
            pygame.draw.line(surface, shade(p.cap, rng.uniform(0.9, 1.3)), (bx, y + d), (bx + rng.randint(-d, d),
                             y - height), max(1, d // 2))
    elif p.cap_kind == "snow":
        surface.fill(shade(p.cap, 0.82), (x, y + d, t, 2 * d))
        surface.fill(p.cap, (x, y - d // 2, t, 2 * d))
        for _ in range(2):
            ix = x + rng.randrange(d, t - d)
            pygame.draw.polygon(surface, shade(p.cap, 0.9), [(ix - d // 2, y + 2 * d), (ix + d // 2, y + 2 * d),
                                                             (ix, y + rng.randint(3, 5) * d)])
    elif p.cap_kind == "moss":
        surface.fill(p.cap, (x, y, t, d))
        for _ in range(3):
            mx = x + rng.randrange(t)
            pygame.draw.line(surface, shade(p.cap, 0.8), (mx, y), (mx, y + rng.randint(2, 6) * d), max(1, d // 2))
    elif p.cap_kind == "frost":
        surface.fill(p.cap, (x, y, t, max(1, d // 2) + 1))
        surface.fill(shade(p.cap, 0.85), (x, y + d, t, max(1, d // 2)))
    else:
        surface.fill(shade(p.cap, 1.2), (x, y, t, max(1, d // 2)))
        surface.fill(shade(p.stone, 0.7), (x, y + d, t, max(1, d // 2)))
