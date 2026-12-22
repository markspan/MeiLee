"""Art of the river in the foreground: living water, the punt, hiding places and pieces of jade.

:class:`Water` draws a room's river every frame over everything that stands
above it: it mirrors the picture as it is at that moment (Mei Lee, the punt and
the banks included), bends the mirror with travelling ripples, tints it with
the theme's light and lays the crests, glints, rain rings and the punt's wake
on top. The rest is painted once at three times its size and smoothed down
(:class:`RiverArt`). Units are world units, as everywhere.
"""

from __future__ import annotations

import math
import random
from collections.abc import Callable

import numpy as np
import pygame

from .level import COLUMNS, FIELD_H, ROWS, TILE, Room, Tile
from .palette import PALETTES, Colour, mix, shade
from .raster import soft_light
from .river import PUNT_HALF, surface_row

FINE = 3                               # painted this much larger, then smoothed down
JADE_TONES = ((18, 84, 62), (46, 158, 112), (112, 222, 168), (226, 255, 240))
TIMBER, OLD_WOOD, STRAW, CLAY = (126, 84, 52), (104, 86, 68), (214, 180, 102), (168, 92, 62)
OUTLINE = (40, 28, 24)
PUNT_SIZE = (54, 24)                   # the punt's picture (units); its deck is PUNT_DECK rows down
PUNT_DECK = 15
HIDE_SIZE = (18, 18)                   # a hiding place's picture; it stands on the bottom edge


def fine(width: float, height: float, d: int, paint: Callable[[pygame.Surface, float], None]) -> pygame.Surface:
    """A clear picture ``width`` x ``height`` units, painted large by ``paint(surface, pixels per unit)``."""
    u = d * FINE
    big = pygame.Surface((round(width * u), round(height * u)), pygame.SRCALPHA)
    paint(big, u)
    return pygame.transform.smoothscale(big, (round(width * d), round(height * d)))


# ------------------------------------------------------------------- the water
class Water:
    """One room's river, drawn afresh every frame."""

    STRIP = 1.0                        # height of the strips the mirror is cut into (units)

    def __init__(self, room: Room, d: int, seed: int) -> None:
        row = surface_row(room)
        assert row is not None
        self.d, self.top = d, row * TILE
        p = PALETTES[room.theme]
        self.rain = p.rain
        wet = [c for c in range(COLUMNS) if room.tile(c, row) is Tile.WATER]
        self.left, self.right = min(wet) * TILE, (max(wet) + 1) * TILE
        w, h = round((self.right - self.left) * d), round((FIELD_H - self.top) * d)
        deep = mix(mix(p.top, (20, 62, 74), 0.62), (0, 0, 0), 0.25)
        clear = mix(mix(p.bottom, (66, 132, 138), 0.5), p.light, 0.08)
        self.tint = pygame.Surface((w, h), pygame.SRCALPHA)               # clear at the surface, deep below
        for y in range(h):
            t = y / max(1, h - 1)
            self.tint.fill((*mix(clear, deep, min(1.0, t * 1.25)), round(96 + 130 * t ** 0.7)), (0, y, w, 1))
        self.crest = mix(p.light, (255, 255, 255), 0.45)
        self.foam = mix(p.light, clear, 0.35)
        rng = random.Random(seed)
        self.glints = [(rng.uniform(0, w), rng.uniform(0.06, 1) ** 1.3 * h, rng.uniform(0, math.tau),
                        rng.uniform(0.5, 1.5), rng.uniform(3, 11)) for _ in range(round(w / d / 3.2))]
        self.rings = [(rng.uniform(0, w), rng.uniform(0.05, 0.95) * h, rng.random(), rng.uniform(0.7, 1.4))
                      for _ in range(26 if self.rain else 0)]
        self.layer = pygame.Surface((w, h), pygame.SRCALPHA)

    def draw(self, field: pygame.Surface, t: float, punt: tuple[float, float] | None = None) -> None:
        """Water over the picture so far; ``punt`` is its middle and speed, for the wake."""
        d, (w, h) = self.d, self.tint.get_size()
        x0, y0 = round(self.left * d), round(self.top * d)
        above = field.subsurface((x0, max(0, y0 - 2 * h), w, min(2 * h, y0)))
        mirror = pygame.transform.flip(pygame.transform.scale(above, (w, h)), False, True)   # squeezed, upside down
        strip = max(1, round(self.STRIP * d))
        for y in range(0, h, strip):
            depth = y / h
            bend = (math.sin(t * 2.1 + y / d * 0.95) + 0.6 * math.sin(t * 3.3 - y / d * 1.7)) * (0.35 + 2.2 * depth) * d
            x = round(bend)
            field.blit(mirror, (x0 + max(0, x), y0 + y), (max(0, -x), y, w - abs(x), strip))
        field.blit(self.tint, (x0, y0))
        clip = field.get_clip()
        field.set_clip((x0, y0 - d, w, h + d))
        self._glints(field, t, x0, y0)
        if punt is not None:
            self._wake(field, t, y0, *punt)
        for x, y, phase, rate in self.rings:
            self._ring(field, x0 + x, y0 + y, (phase + t * rate) % 1.0)
        self._crest(field, t, x0, y0, w)
        field.set_clip(clip)

    def _glints(self, field: pygame.Surface, t: float, x0: int, y0: int) -> None:
        d, h = self.d, self.tint.get_height()
        for x, y, phase, rate, length in self.glints:
            level = math.sin(t * rate + phase)
            if level < 0.1:
                continue
            half = length * d * (0.35 + y / h) * level / 2
            gx = x0 + (x - t * 5 * d * rate) % self.tint.get_width()     # they drift with the current
            colour = mix(self.foam, self.crest, level)
            pygame.draw.line(field, colour, (gx - half, y0 + y), (gx + half, y0 + y), max(1, d // 3))

    def _ring(self, field: pygame.Surface, x: float, y: float, age: float) -> None:
        """A raindrop's ring opening on the water."""
        if age > 0.55:
            return
        k, d = age / 0.55, self.d
        rx, ry = (0.6 + 4.2 * k) * d, (0.25 + 1.2 * k) * d
        colour = mix(self.crest, self.foam, k)
        pygame.draw.ellipse(field, colour, (x - rx, y - ry, 2 * rx, 2 * ry), max(1, d // 4))

    def _wake(self, field: pygame.Surface, t: float, y0: int, x: float, speed: float) -> None:
        """Ripples fanning out behind the punt, stronger the faster it goes; a little lapping when it lies still."""
        d, push = self.d, min(1.0, abs(speed) / 60)
        for k in range(7):
            back = (k + (t * 1.8) % 1.0) * 6.5
            fade = max(0.0, 1 - back / 46) * push
            if fade > 0.05:
                cx, half = (x + PUNT_HALF - 4 + back) * d, (3 + back * 0.16) * d
                y = y0 + (1.4 + back * 0.15) * d
                pygame.draw.line(field, mix(self.foam, (255, 255, 255), 0.7 * fade), (cx - half, y), (cx + half, y),
                                 max(1, round(d * 0.5 * fade)))
        for side in (-1, 1):                                             # foam where the hull meets the water
            reach = PUNT_HALF - 3 + math.sin(t * 2 + side) * 0.8 + 2 * push
            pygame.draw.line(field, self.crest, ((x + side * reach) * d, y0 + 0.9 * d),
                             ((x + side * (reach - 6 - 5 * push)) * d, y0 + 1.5 * d), max(1, d // 3))

    def _crest(self, field: pygame.Surface, t: float, x0: int, y0: int, w: int) -> None:
        """The bright, uneven line where air meets water."""
        d, step = self.d, 3 * self.d
        pts = [(x0 + x, y0 + (math.sin(x / d * 0.13 + t * 1.7) + 0.6 * math.sin(x / d * 0.31 - t * 2.3)) * 0.35 * d)
               for x in range(0, w + step, step)]
        pygame.draw.lines(field, mix(self.crest, self.foam, 0.35), False, pts, max(1, d // 2))
        pygame.draw.lines(field, self.foam, False, [(x, y + d * 0.9) for x, y in pts], max(1, d // 4))


# ------------------------------------------------------------ stilts and rails
def paint_stilts(surface: pygame.Surface, room: Room, d: int) -> None:
    """Bamboo legs under every wooden stage over the river, and a rope rail along the high path."""
    row = surface_row(room)
    if row is None:
        return
    p = PALETTES[room.theme]
    haze = mix(p.bottom, p.top, 0.4)
    t = TILE * d
    for r in range(ROWS):
        c = 0
        while c < COLUMNS:
            if room.tile(c, r) is not Tile.PLATFORM:
                c += 1
                continue
            first = c
            while c < COLUMNS and room.tile(c, r) is Tile.PLATFORM:
                c += 1
            last, high = c - 1, row - r > 6
            wood = mix(mix(p.wood, (0, 0, 0), 0.3), haze, 0.42 if high else 0.1)
            feet = [x for x in range(first, last + 1) if (x - first) % (7 if high else 3) == (3 if high else 0)]
            for x in sorted({*feet, *(() if high else (last,))}):
                end = next((k for k in range(r + 1, ROWS) if room.tile(x, k) is not Tile.AIR), ROWS)
                if end >= ROWS or room.tile(x, end) not in (Tile.WATER, Tile.STONE):
                    continue                                              # another stage below: no leg through it
                _stilt(surface, (x + 0.5) * t, (r + 0.5) * t, (end + (1.5 if end == row else 0)) * t,
                       (1.0 if high else 1.5) * d, wood)
            if high:
                _rail(surface, first * t, (last + 1) * t, r * t, d, mix(p.wood, haze, 0.25), mix(p.ladder, haze, 0.3),
                      open_ends=(first > 0, last < COLUMNS - 1))


def _stilt(surface: pygame.Surface, x: float, top: float, bottom: float, width: float, colour: Colour) -> None:
    left = round(x - width / 2)
    for k in range(max(1, round(width))):
        lit = 0.75 + 0.55 * math.sin(math.pi * (k + 0.6) / max(1.0, width))
        surface.fill(shade(colour, lit), (left + k, round(top), 1, round(bottom - top)))
    y = top + 5 * width
    while y < bottom:                                                     # the joints of the bamboo
        surface.fill(shade(colour, 0.6), (left - 1, round(y), round(width) + 2, max(1, round(width / 4))))
        y += 9 * width


def _rail(surface: pygame.Surface, x0: float, x1: float, y: float, d: int, wood: Colour, rope: Colour,
          open_ends: tuple[bool, bool]) -> None:
    """Posts with a sagging rope behind the walkway."""
    gap, posts = 5 * TILE * d, []
    x = x0 + (2 * d if open_ends[0] else 2.5 * TILE * d)
    while x <= x1 - d:
        posts.append(x)
        x += gap
    if open_ends[1] and x1 - 2 * d - posts[-1] > TILE * d:
        posts.append(x1 - 2 * d)
    ends = ([] if open_ends[0] else [x0 - gap / 2]) + posts + ([] if open_ends[1] else [x1 + gap / 2])
    for height in (9.0, 5.0):
        for a, b in zip(ends, ends[1:], strict=False):
            sag = 1.8 * d * (b - a) / gap
            pts = [(a + (b - a) * k / 10, y - height * d + sag * (1 - (k / 5 - 1) ** 2)) for k in range(11)]
            pygame.draw.lines(surface, rope, False, pts, max(1, d // 2))
    for post in posts:
        surface.fill(shade(wood, 0.7), (round(post - 0.8 * d), round(y - 10.5 * d), round(1.6 * d), round(11 * d)))
        surface.fill(shade(wood, 1.15), (round(post - 0.8 * d), round(y - 10.5 * d), max(1, d // 2), round(11 * d)))


# ------------------------------------------------------------- things to find
def draw_jade(surface: pygame.Surface, x: float, y: float, r: float, time: float) -> None:
    """A piece of cut jade: an eight-sided stone, its facets catching the light in turn."""
    dark, mid, light, white = JADE_TONES
    rim = [(x + math.cos(a) * r, y + math.sin(a) * r * 1.12) for a in (math.tau * (k + 0.5) / 8 for k in range(8))]
    table = [(x + (px - x) * 0.52, y + (py - y) * 0.52) for px, py in rim]
    pygame.draw.polygon(surface, dark, [(x + (px - x) * 1.16, y + (py - y) * 1.14) for px, py in rim])
    for k in range(8):
        facing = math.cos(math.tau * (k + 1) / 8 - 3.9 + 0.7 * math.sin(time * 1.6))
        tone = mix(mid, light, facing) if facing > 0 else mix(mid, dark, -facing * 0.8)
        pygame.draw.polygon(surface, tone, [rim[k], rim[(k + 1) % 8], table[(k + 1) % 8], table[k]])
    pygame.draw.polygon(surface, mix(mid, light, 0.55 + 0.3 * math.sin(time * 1.6 + 1)), table)
    pygame.draw.polygon(surface, white, [(x - r * 0.34, y - r * 0.4), (x + r * 0.08, y - r * 0.46),
                                         (x - r * 0.22, y - r * 0.05)])


def draw_glint(surface: pygame.Surface, x: float, y: float, level: float, d: int) -> None:
    """A four-pointed star of light, ``level`` 0 to 1."""
    arm, thin = (1.5 + 4.5 * level) * d, max(1.0, 0.45 * d * level)
    colour = mix((130, 230, 180), (255, 255, 250), level)
    for reach, half in ((arm, thin), (arm * 0.55, thin * 1.7)):
        pygame.draw.polygon(surface, colour, [(x - reach, y), (x, y - half), (x + reach, y), (x, y + half)])
        pygame.draw.polygon(surface, colour, [(x, y - reach), (x + half, y), (x, y + reach), (x - half, y)])


def _spring(age: float) -> float:
    """From 0 to 1: up, a little too far, and back."""
    k = min(1.0, age / 0.28)
    return 1 + 2.70158 * (k - 1) ** 3 + 1.70158 * (k - 1) ** 2


def draw_glory(surface: pygame.Surface, x: float, y: float, age: float, length: float, d: int) -> None:
    """The light behind Mei Lee while she holds up her find: a halo and turning rays of gold and jade."""
    cx, cy = x * d, (y - 9 * _spring(age)) * d
    power = min(1.0, age / 0.2) * min(1.0, max(0.0, (length - age) / 0.25))
    size = round(58 * d)                                                  # half size: it is only light
    rays = pygame.Surface((size, size))
    for n in range(12):                                                   # gold and jade rays, turning
        a, wide = math.tau * n / 12 + age * 0.9, 0.12 if n % 2 else 0.075
        reach = size / 2 * (0.95 if n % 2 else 0.72) * power
        colour = shade((96, 74, 30) if n % 2 else (30, 92, 66), power)
        middle = size / 2
        pygame.draw.polygon(rays, colour, [(middle, middle),
                                           (middle + math.cos(a - wide) * reach, middle + math.sin(a - wide) * reach),
                                           (middle + math.cos(a + wide) * reach, middle + math.sin(a + wide) * reach)])
    rays.fill(shade((44, 82, 62), power), special_flags=pygame.BLEND_RGB_ADD)
    rays.blit(_ray_fade(size), (0, 0), special_flags=pygame.BLEND_RGB_MULT)
    surface.blit(pygame.transform.scale(rays, (2 * size, 2 * size)), (cx - size, cy - size),
                 special_flags=pygame.BLEND_RGB_ADD)


def draw_trophy(surface: pygame.Surface, x: float, y: float, age: float, d: int) -> None:
    """Jade held up like a cup: it springs from Mei Lee's hands in a flash and a shower of sparks."""
    cx, cy = x * d, (y - 9 * _spring(age)) * d
    if age < 0.5:                                                         # the ring of the first flash
        q = age / 0.5
        pygame.draw.circle(surface, mix((255, 255, 240), JADE_TONES[1], q), (cx, cy), (4 + 44 * q ** 0.6) * d,
                           max(1, round(2.2 * d * (1 - q))))
    rng = random.Random(7)
    for n in range(34):                                                   # sparks flung up, falling back
        a, v = rng.uniform(-math.pi * 0.95, -math.pi * 0.05), rng.uniform(34, 92)
        born, life = rng.uniform(0, 0.35), rng.uniform(0.6, 1.2)
        s = age - born
        if not 0 <= s < life:
            continue
        px, py = cx + math.cos(a) * v * s * d, cy + (math.sin(a) * v * s + 70 * s * s) * d
        colour = ((255, 226, 130), (150, 240, 190), (255, 250, 236), (240, 110, 90))[n % 4]
        half = max(1.0, 1.1 * d * (1 - s / life))
        turn = math.cos(s * 14 + n)                                       # they flutter as they fall
        pygame.draw.polygon(surface, colour, [(px - half, py), (px, py - half * turn), (px + half, py),
                                              (px, py + half * turn)])
    draw_jade(surface, cx, cy, (3.2 + 2.6 * min(1.0, age / 0.28)) * d, age * 2)
    twinkle = max(0.0, math.sin(age * 7))
    if twinkle > 0.3:
        draw_glint(surface, cx - 2.6 * d, cy - 3 * d, twinkle, d)


_FADES: dict[int, pygame.Surface] = {}


def _ray_fade(size: int) -> pygame.Surface:
    """Grey that dies away from the middle: rays multiplied with it have no hard ends."""
    if size not in _FADES:
        ys, xs = np.mgrid[0:size, 0:size]
        r = np.hypot(xs - size / 2, ys - size / 2) / (size / 2)
        grey = (np.clip(1 - r, 0, 1) ** 1.3 * 255).astype(np.uint8)
        _FADES[size] = pygame.surfarray.make_surface(np.repeat(grey.T[..., None], 3, axis=2))
    return _FADES[size]


class RiverArt:
    """The punt and the hiding places at one detail, painted once and kept."""

    def __init__(self, detail: int) -> None:
        self.d = detail
        self._cache: dict[tuple, pygame.Surface] = {}

    def _keep(self, key: tuple, make: Callable[[], pygame.Surface]) -> pygame.Surface:
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def punt(self) -> pygame.Surface:
        """Seen from the side, bow to the left: PUNT_SIZE units, the deck PUNT_DECK units from the top."""
        return self._keep(("punt",), lambda: fine(*PUNT_SIZE, self.d, _punt))

    def lamplight(self, level: int) -> pygame.Surface:
        """The bow lantern's glow in one of eight strengths, for additive blending."""
        size = round(40 * self.d)
        return self._keep(("lamp", level), lambda: soft_light(size, size, shade((120, 78, 34), 0.7 + level * 0.06)))

    def hide(self, look: str, searched: bool) -> pygame.Surface:
        """A hiding place, untouched or searched: HIDE_SIZE units, standing on the bottom edge."""
        def paint(s: pygame.Surface, u: float) -> None:
            HIDES[look](s, u, searched, random.Random(look))
        return self._keep(("hide", look, searched), lambda: fine(*HIDE_SIZE, self.d, paint))


def _poly(s: pygame.Surface, u: float, colour: Colour, points: list[tuple[float, float]], edge: float = 0.0) -> None:
    pts = [(x * u, y * u) for x, y in points]
    pygame.draw.polygon(s, colour, pts)
    if edge:
        pygame.draw.lines(s, OUTLINE, True, pts, max(1, round(edge * u)))


def _stroke(s: pygame.Surface, u: float, colour: Colour, a: tuple[float, float], b: tuple[float, float],
            width: float) -> None:
    pygame.draw.line(s, colour, (a[0] * u, a[1] * u), (b[0] * u, b[1] * u), max(1, round(width * u)))


def _punt(s: pygame.Surface, u: float) -> None:
    deck = PUNT_DECK
    hull = (122, 76, 50)
    far = [(2.5, deck - 3.6), (9, deck - 1.4), (45, deck - 1.4), (51, deck - 3.4), (47, deck + 1), (8, deck + 1)]
    _poly(s, u, shade(hull, 0.55), far)                                   # the inside of the far board
    for x in range(12, 45, 4):
        _stroke(s, u, shade(hull, 0.42), (x, deck - 1.2), (x + 0.6, deck + 0.8), 0.35)
    # what a ferryman's daughter takes along: a rolled mat, a basket with a cloth
    _poly(s, u, (150, 60, 52), [(15, deck - 4.2), (24, deck - 4.6), (24.6, deck), (15, deck)], 0.35)
    for x in (16.8, 19.6, 22.4):
        _stroke(s, u, (214, 178, 96), (x, deck - 4.4), (x + 0.2, deck), 0.7)
    pygame.draw.ellipse(s, (232, 214, 178), (13.4 * u, (deck - 4.4) * u, 3.4 * u, 4.4 * u))
    pygame.draw.ellipse(s, (150, 60, 52), (14.3 * u, (deck - 3.2) * u, 1.6 * u, 2 * u))
    near = [(0.8, deck - 4.6), (7.5, deck - 0.7), (46.5, deck - 0.7), (53.2, deck - 4.4), (50.2, deck + 3.4),
            (45, deck + 7), (9, deck + 7), (3.6, deck + 3)]
    _poly(s, u, hull, near)
    _poly(s, u, shade(hull, 0.72), [(3.0, deck + 2.6), (50.6, deck + 2.6), (45, deck + 7), (9, deck + 7)])
    for y, tone in ((deck + 1.0, 0.78), (deck + 2.8, 0.6), (deck + 4.9, 0.55)):      # the seams between the boards
        _stroke(s, u, shade(hull, tone), (3, y), (51, y), 0.35)
    for x in (13.5, 24, 35.5, 44):                                        # ribs and their pegs
        _stroke(s, u, shade(hull, 1.22), (x, deck - 0.4), (x, deck + 6.4), 0.55)
        for y in (0.4, 2.0, 3.9):
            pygame.draw.circle(s, shade(hull, 0.5), ((x + 0.1) * u, (deck + y) * u), 0.28 * u)
    rail = [(0.4, deck - 5.4), (7.5, deck - 1.7), (46.5, deck - 1.7), (53.6, deck - 5.2), (53.4, deck - 4.0),
            (46.6, deck - 0.4), (7.4, deck - 0.4), (0.6, deck - 4.2)]
    _poly(s, u, shade(hull, 1.4), rail)
    pygame.draw.lines(s, shade(hull, 1.8), False, [(x * u, y * u) for x, y in rail[:4]], max(1, round(0.35 * u)))
    pygame.draw.lines(s, OUTLINE, True, [(x * u, y * u) for x, y in near], max(1, round(0.4 * u)))
    eye = (6.8, deck + 1.3)                                               # the painted eye that finds the way
    for r, colour in ((1.75, (238, 226, 198)), (1.25, (178, 44, 38)), (0.7, (24, 20, 26))):
        pygame.draw.circle(s, colour, (eye[0] * u, eye[1] * u), r * u)
    pygame.draw.circle(s, (255, 255, 255), ((eye[0] - 0.3) * u, (eye[1] - 0.35) * u), 0.26 * u)
    pygame.draw.lines(s, (88, 58, 40), False, [(x * u, y * u) for x, y in (    # a lantern on a bent cane at the bow
        (4.6, deck - 3), (4.0, 7.5), (4.6, 3.4), (6.6, 1.6), (8.8, 2.6))], max(1, round(0.7 * u)))
    pygame.draw.ellipse(s, (206, 60, 44), (6.6 * u, 3.6 * u, 4.6 * u, 5.4 * u))
    pygame.draw.ellipse(s, (255, 190, 96), (7.6 * u, 4.4 * u, 2.6 * u, 3.8 * u))
    for y in (3.3, 8.6):
        _stroke(s, u, (226, 180, 76), (7.6, y), (10.2, y), 0.6)
    _stroke(s, u, (206, 60, 44), (8.9, 9), (8.9, 11), 0.45)


def _jar(s: pygame.Surface, u: float, searched: bool, rng: random.Random) -> None:
    clay = CLAY
    for k in range(60):                                                   # a round belly, shaded turn by turn
        y = 5.2 + k * 0.205
        half = 2.6 + 4.0 * math.sin(math.pi * min(1.0, (k + 7) / 62)) ** 0.8
        for j in range(24):
            a = -1 + 2 * (j + 0.5) / 24
            light = 0.62 + 0.62 * math.exp(-((a + 0.35) ** 2) * 2.6)
            s.fill(shade(clay, light), (round((9 + a * half) * u), round(y * u), math.ceil(half / 12 * u) + 1,
                                        math.ceil(0.22 * u) + 1))
    for y in (8.6, 14.2):
        _stroke(s, u, (232, 206, 160), (3.6, y), (14.4, y), 0.5)
    for k in range(5):                                                    # waves painted round it
        pygame.draw.arc(s, (52, 74, 110), ((3.6 + k * 2.2) * u, 10 * u, 2.6 * u, 2.6 * u), 0.2, 2.9, round(0.55 * u))
    pygame.draw.ellipse(s, shade(clay, 0.8), (5.4 * u, 3.6 * u, 7.2 * u, 2.8 * u))
    if searched:
        pygame.draw.ellipse(s, (34, 20, 20), (6.1 * u, 4.1 * u, 5.8 * u, 1.9 * u))
        pygame.draw.ellipse(s, shade(STRAW, 0.8), (12.2 * u, 15.6 * u, 5.4 * u, 2.2 * u))     # its lid lies beside it
    else:
        pygame.draw.ellipse(s, (182, 60, 50), (5.2 * u, 2.2 * u, 7.6 * u, 3.6 * u))      # tied down with a cloth
        pygame.draw.ellipse(s, (222, 104, 84), (6.6 * u, 2.4 * u, 3.4 * u, 1.4 * u))
        _stroke(s, u, (236, 200, 110), (5.2, 5.3), (12.8, 5.3), 0.6)


def _basket(s: pygame.Surface, u: float, searched: bool, rng: random.Random) -> None:
    cane = (190, 140, 78)
    body = [(2.6, 8), (15.4, 8), (14, 18), (4, 18)]
    _poly(s, u, shade(cane, 0.6), body)
    for row in range(8):                                                  # the weave
        for k in range(10):
            x, y = 2.9 + k * 1.24 + (row % 2) * 0.6, 8.3 + row * 1.22
            if 2.6 + (y - 8) * 0.14 < x < 14.6 - (y - 8) * 0.14:
                pygame.draw.ellipse(s, shade(cane, 1.2 - 0.05 * k), (x * u, y * u, 1.5 * u, 0.95 * u))
    if searched:
        _poly(s, u, (30, 22, 18), [(2.6, 8.2), (15.4, 8.2), (14.4, 9.8), (3.6, 9.8)])
        _poly(s, u, shade(cane, 1.1), [(13.4, 3.2), (16.8, 7.4), (15.8, 8.2), (12.2, 4.2)], 0.3)       # lid thrown open
    else:
        pygame.draw.ellipse(s, shade(cane, 1.15), (2.0 * u, 5.0 * u, 14 * u, 4.6 * u))
        pygame.draw.ellipse(s, shade(cane, 0.85), (3.4 * u, 5.8 * u, 11.2 * u, 2.8 * u), max(1, round(0.4 * u)))
        pygame.draw.circle(s, shade(cane, 0.7), (9 * u, 5.4 * u), 1.0 * u)
    pygame.draw.arc(s, shade(cane, 0.7), (4 * u, 1.4 * u, 10 * u, 12 * u), 0.35, math.pi - 0.35, round(0.7 * u))
    _stroke(s, u, shade(cane, 1.35), (2.5, 8.2), (15.5, 8.2), 0.8)


def _hay(s: pygame.Surface, u: float, searched: bool, rng: random.Random) -> None:
    height = 8.0 if searched else 14.0
    spread = 8.4 if searched else 7.2
    for _ in range(520):                                                  # stalk upon stalk, darker below
        a, r = rng.uniform(0, math.pi), rng.random() ** 0.55
        x, y = 9 + math.cos(a) * r * spread, 18 - math.sin(a) * r * height
        lean = (x - 9) * 0.12 + rng.uniform(-0.5, 0.5)
        tone = shade(STRAW, 0.55 + 0.55 * (18 - y) / height + rng.uniform(-0.1, 0.14) - 0.1 * (x - 9) / spread)
        _stroke(s, u, tone, (x, y), (x + lean, min(18, y + rng.uniform(1.6, 3.2))), 0.32)
    if not searched:
        _stroke(s, u, (150, 96, 52), (3.2, 11.6), (14.8, 11.6), 0.7)
        _stroke(s, u, (206, 160, 86), (3.3, 11.3), (14.7, 11.3), 0.25)


def _reeds(s: pygame.Surface, u: float, searched: bool, rng: random.Random) -> None:
    for k in range(46):
        x = 9 + rng.uniform(-6.2, 6.2)
        part = (1 if x > 9 else -1) * (rng.uniform(3, 6) if searched else 0)      # pushed apart once searched
        height = rng.uniform(8, 16.5) * (0.75 if searched else 1)
        green = mix((84, 124, 66), (176, 170, 92), rng.random() * 0.7)
        pts = [(x + part * (q / 5) ** 1.5 + (x - 9) * 0.1 * q / 5, 18 - height * q / 5) for q in range(6)]
        pygame.draw.lines(s, shade(green, 0.75 + 0.4 * (k / 46)), False, [(px * u, py * u) for px, py in pts],
                          max(1, round(0.55 * u)))
        if k % 5 == 0:                                                    # a bulrush
            px, py = pts[-1]
            pygame.draw.ellipse(s, (112, 70, 42), ((px - 0.65) * u, (py - 0.6) * u, 1.3 * u, 3.6 * u))
            pygame.draw.ellipse(s, (160, 106, 64), ((px - 0.45) * u, (py - 0.4) * u, 0.5 * u, 2.8 * u))


def _stump(s: pygame.Surface, u: float, searched: bool, rng: random.Random) -> None:
    bark = OLD_WOOD
    _poly(s, u, bark, [(4.2, 6.6), (13.8, 6.6), (14.2, 14), (17.2, 18), (0.8, 18), (3.8, 14)])
    for k in range(13):
        x = 3.6 + k * 0.9
        _stroke(s, u, shade(bark, rng.choice((0.62, 0.72, 1.18))), (x, 7.4 + rng.random()),
                (x + (x - 9) * 0.22, 17.6), 0.4)
    pygame.draw.ellipse(s, (196, 158, 108), (3.8 * u, 4.6 * u, 10.4 * u, 4.2 * u))
    for r in (0.78, 0.55, 0.32):                                          # its years
        pygame.draw.ellipse(s, (150, 112, 72), ((9 - 5.2 * r) * u, (6.7 - 2.1 * r) * u, 10.4 * r * u, 4.2 * r * u),
                            max(1, round(0.3 * u)))
    hole = (30, 22, 20)
    if searched:
        pygame.draw.ellipse(s, hole, (6.2 * u, 10.2 * u, 5.8 * u, 6.8 * u))
    else:                                                                 # moss and ferns over the hollow
        pygame.draw.ellipse(s, hole, (7.4 * u, 12 * u, 3.4 * u, 4 * u))
        for _ in range(90):
            x, y = 9 + rng.gauss(0, 2.4), 12.6 + rng.gauss(0, 2.0)
            pygame.draw.circle(s, shade((92, 142, 66), rng.uniform(0.7, 1.25)), (x * u, min(17.4, y) * u), 0.6 * u)
    for x in (4.6, 12.6):
        pygame.draw.ellipse(s, (206, 122, 74), ((x - 1.4) * u, 9.2 * u, 3 * u, 1.2 * u))     # a shelf of fungus


HIDES: dict[str, Callable[[pygame.Surface, float, bool, random.Random], None]] = {
    "jar": _jar, "basket": _basket, "hay": _hay, "reeds": _reeds, "stump": _stump}
