"""Scenery: backdrops, tiles and hazards, drawn by code at any level of detail.

``detail`` is pixels per world unit (a tile is 8 units). Each room theme has
a :class:`Palette`; :func:`backdrop_layers` paints the sky, mountains, cave
walls or temple halls behind a room in :class:`Layers` (so clouds and smoke
can move between them, see :mod:`MeiLee.ambience`), :class:`TileArt` draws
the tiles of one theme, :func:`paint_tiles` lays out a room's tiles on a
clear layer, and :func:`render_static` flattens it all into one still
picture. Seals, flames, blades and gates are drawn every frame by the
renderer with the functions at the end of this module.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np
import pygame

from .level import CLIMB_LOOKS, COLUMNS, ROWS, SOLID, TILE, Room, Tile

Colour = tuple[int, int, int]


@dataclass(frozen=True, slots=True)
class Palette:
    kind: str                     # "sky", "cave" or "hall": what the backdrop shows
    top: Colour                   # backdrop gradient, top and bottom
    bottom: Colour
    far: Colour                   # distant scenery
    near: Colour                  # nearer scenery
    stone: Colour
    mortar: Colour
    cap: Colour                   # what grows or settles on exposed tops
    cap_kind: str                 # "grass", "snow", "moss", "frost" or "polish"
    wood: Colour
    ladder: Colour
    ladder_kind: str              # "bamboo", "rope" or "wood"
    light: Colour                 # sun, moon, crystals or window light
    stars: bool = False
    snowfall: bool = False


PALETTES = {
    "outdoor": Palette("sky", (92, 138, 206), (252, 210, 172), (138, 134, 178), (84, 98, 118), (148, 144, 152),
                       (86, 82, 96), (98, 168, 76), "grass", (178, 122, 62), (120, 174, 72), "bamboo",
                       (255, 244, 206)),
    "dusk": Palette("sky", (46, 36, 88), (252, 152, 98), (152, 96, 132), (60, 44, 74), (140, 120, 126),
                    (76, 60, 72), (94, 132, 66), "grass", (158, 102, 56), (106, 142, 64), "bamboo",
                    (255, 196, 122)),
    "snow": Palette("sky", (122, 152, 198), (234, 240, 248), (198, 212, 232), (118, 134, 166), (130, 134, 152),
                    (76, 80, 98), (246, 250, 255), "snow", (136, 100, 68), (152, 120, 86), "wood",
                    (255, 255, 242), snowfall=True),
    "cave": Palette("cave", (20, 16, 20), (64, 52, 48), (40, 32, 32), (30, 24, 26), (118, 92, 72),
                    (64, 48, 40), (74, 116, 54), "moss", (150, 104, 60), (202, 170, 118), "rope",
                    (92, 226, 204)),
    "ice": Palette("cave", (14, 28, 50), (66, 112, 146), (40, 72, 104), (26, 48, 74), (158, 196, 220),
                   (90, 122, 154), (232, 246, 255), "frost", (134, 106, 78), (198, 214, 228), "rope",
                   (166, 232, 255)),
    "temple": Palette("hall", (70, 28, 26), (108, 50, 38), (46, 20, 18), (34, 14, 14), (98, 94, 110),
                      (56, 52, 66), (150, 146, 162), "polish", (152, 54, 42), (176, 118, 64), "wood",
                      (255, 206, 136)),
    "night": Palette("sky", (6, 8, 30), (48, 48, 96), (42, 42, 80), (22, 24, 50), (108, 112, 140),
                     (60, 62, 86), (222, 230, 246), "snow", (126, 94, 62), (132, 106, 78), "wood",
                     (242, 238, 212), stars=True),
}


def mix(a: Colour, b: Colour, t: float) -> Colour:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=True))  # type: ignore[return-value]


def shade(c: Colour, f: float) -> Colour:
    return tuple(max(0, min(255, round(v * f))) for v in c)  # type: ignore[return-value]


def _surface_from(rgb: np.ndarray) -> pygame.Surface:
    return pygame.surfarray.make_surface(np.ascontiguousarray(rgb.swapaxes(0, 1)))


def _gradient(w: int, h: int, top: Colour, bottom: Colour) -> np.ndarray:
    t = np.linspace(0, 1, h, dtype=np.float32)[:, None, None]
    rgb = np.array(top, np.float32) * (1 - t) + np.array(bottom, np.float32) * t
    return np.repeat(rgb, w, axis=1)


def _noise(w: int, h: int, cell: int, rng: np.random.Generator) -> np.ndarray:
    """Smooth value noise in 0..1, features about ``cell`` pixels across."""
    gw, gh = w // cell + 2, h // cell + 2
    grid = rng.random((gh, gw), dtype=np.float32)
    ys, xs = np.linspace(0, gh - 1.001, h), np.linspace(0, gw - 1.001, w)
    y0, x0 = ys.astype(int), xs.astype(int)
    fy, fx = (ys - y0)[:, None], (xs - x0)[None, :]
    fy, fx = fy * fy * (3 - 2 * fy), fx * fx * (3 - 2 * fx)
    a, b = grid[y0][:, x0], grid[y0][:, x0 + 1]
    c, d = grid[y0 + 1][:, x0], grid[y0 + 1][:, x0 + 1]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy


def _ridge(w: int, base: float, rough: float, rng: random.Random, step: int) -> list[tuple[float, float]]:
    """A mountain skyline by midpoint displacement."""
    n = 2 ** max(2, math.ceil(math.log2(w / step)))
    heights = [base + rng.uniform(-rough, rough), base + rng.uniform(-rough, rough)]
    span, spread = n, rough
    pts = {0: heights[0], n: heights[1]}
    while span > 1:
        half = span // 2
        for x in range(half, n, span):
            pts[x] = (pts[x - half] + pts[x + half]) / 2 + rng.uniform(-spread, spread)
        span, spread = half, spread * 0.55
    return [(x * w / n, pts[x]) for x in range(n + 1)]


# ------------------------------------------------------------------ backdrops
SOFT_SHRINK = 4          # soft layers (gradients, glows, textures) are painted this much smaller
VOLCANO_GLOW = (255, 120, 60)


@dataclass(frozen=True, slots=True)
class Layers:
    """A backdrop painted in layers, and what its moving parts need to know (positions in pixels).

    ``sky`` is opaque. ``land`` (open-air themes only) is clear where the sky
    shows and holds the mountains and their haze, which pass in front of the
    clouds and the smoke.
    """

    sky: pygame.Surface
    land: pygame.Surface | None = None
    clouds: tuple[tuple[pygame.Surface, float, float], ...] = ()   # sprite, left, top
    crater: tuple[float, float] | None = None                      # mouth of a smoking volcano
    windows: tuple[pygame.Rect, ...] = ()                          # lit paper windows of a hall
    crystals: tuple[tuple[float, float], ...] = ()                 # glowing crystals in a cave

    def still(self) -> pygame.Surface:
        """The layers flattened into one picture, the clouds where they start."""
        surface = self.sky.copy()
        for sprite, x, y in self.clouds:
            surface.blit(sprite, (x, y))
        if self.land is not None:
            surface.blit(self.land, (0, 0))
        return surface


def room_seed(room: Room) -> int:
    """The seed a room's backdrop is painted (and animated) with."""
    return sum(map(ord, room.key)) * 31


def backdrop(theme: str, w: int, h: int, seed: int, detail: int, volcano_chance: float = 0.0,
             backdrop: str = "mountains") -> pygame.Surface:
    """The painted background of a room (or a title screen) as one still picture."""
    return backdrop_layers(theme, w, h, seed, detail, volcano_chance, backdrop).still()


def backdrop_layers(theme: str, w: int, h: int, seed: int, detail: int, volcano_chance: float = 0.0,
                    backdrop: str = "mountains") -> Layers:
    """The painted background of a room (or a title screen), in layers.

    Soft light and texture are painted small and smoothed up; the crisp shapes
    (sun and moon, mountains, stars, pillars, windows) are drawn full size.
    ``volcano_chance`` is the chance that an open-air backdrop has a smoking
    volcano among its far mountains (the seed decides). ``backdrop`` adds a
    temple: ``"temple"`` far off on a peak, ``"great-temple"`` a large temple
    complex standing close behind the room.
    """
    p = PALETTES[theme]
    nrng = np.random.default_rng(seed)
    rng = random.Random(seed)
    k = SOFT_SHRINK
    sw, sh, sd = max(1, w // k), max(1, h // k), detail / k
    rgb = _gradient(sw, sh, p.top, p.bottom)
    sun = None
    if p.kind == "sky":
        sun = _sky_glow(rgb, p, rng, sd)
    elif p.kind == "cave":
        texture = _noise(sw, sh, max(2, round(24 * sd)), nrng) * 0.6 + _noise(sw, sh, max(2, round(6 * sd)), nrng) * 0.4
        rgb *= (0.7 + 0.6 * texture)[..., None]
        ys, xs = np.mgrid[0:sh, 0:sw]
        for cx, cy in _crystal_spots(w, h, seed):
            falloff = np.exp(-((xs - cx / k) ** 2 + (ys - cy / k) ** 2) / (2 * (14 * sd) ** 2))[..., None]
            rgb += (np.array(p.light, np.float32) - rgb) * falloff * 0.35
    else:
        texture = _noise(sw, sh, max(2, round(3 * sd)), nrng)
        rgb *= (0.9 + 0.16 * texture)[..., None]
    soft = _surface_from(np.clip(rgb, 0, 255).astype(np.uint8))
    surface = pygame.transform.smoothscale(soft, (w, h))
    if sun is not None:
        (cx, cy), radius = (sun[0] * k, sun[1] * k), sun[2] * k
        pygame.draw.circle(surface, p.light, (cx, cy), radius)
        if p.stars:
            pygame.draw.circle(surface, shade(p.light, 0.86), (cx + radius * 0.35, cy - radius * 0.2), radius * 0.3)
            pygame.draw.circle(surface, shade(p.light, 0.9), (cx - radius * 0.3, cy + radius * 0.35), radius * 0.2)
    if p.kind == "sky":
        volcano = random.Random(seed * 7 + 3)
        return _sky_layers(surface, p, rng, detail, volcano if volcano.random() < volcano_chance else None,
                           backdrop)
    if p.kind == "cave":
        crystals = _crystal_spots(w, h, seed)
        _cave_scenery(surface, p, rng, detail, crystals)
        return Layers(surface, crystals=tuple(crystals))
    return Layers(surface, windows=tuple(_hall_scenery(surface, p, rng, detail)))


def _crystal_spots(w: int, h: int, seed: int) -> list[tuple[float, float]]:
    rng = random.Random(seed * 3 + 1)
    return [(rng.uniform(0, w), rng.uniform(0.35, 0.95) * h) for _ in range(6)]


def _sky_glow(rgb: np.ndarray, p: Palette, rng: random.Random, d: float) -> tuple[float, float, float]:
    """Light the sky around the sun or moon; returns its centre and radius (in ``rgb`` pixels)."""
    h, w, _ = rgb.shape
    cx, cy = rng.uniform(0.15, 0.85) * w, rng.uniform(0.12, 0.3) * h
    ys, xs = np.mgrid[0:h, 0:w]
    dist = np.hypot(xs - cx, ys - cy) / (40 * d)
    glow = np.exp(-dist * dist * 0.9)[..., None] * (0.55 if p.stars else 0.75)
    rgb += (np.array(p.light, np.float32) - rgb) * glow
    return cx, cy, (0.16 if p.stars else 0.2) * 40 * d


def _sky_layers(sky: pygame.Surface, p: Palette, rng: random.Random, d: int,
                volcano: random.Random | None, backdrop: str = "mountains") -> Layers:
    """Stars or clouds on the sky; mountains, haze and pines on a clear land layer in front."""
    w, h = sky.get_size()
    clouds = []
    if p.stars:
        for _ in range(int(w * h / (900 * d))):
            x, y = rng.randrange(w), rng.randrange(int(h * 0.7))
            size = rng.choice((1, 1, 1, 2)) * max(1, d // 2)
            sky.fill(mix(p.light, (255, 255, 255), rng.random()), (x, y, size, size))
            if size > 1 and rng.random() < 0.15:
                c = shade(p.light, 0.7)
                sky.fill(c, (x - 2 * size, y + size // 2, 5 * size, max(1, size // 2)))
                sky.fill(c, (x + size // 2, y - 2 * size, max(1, size // 2), 5 * size))
    else:
        for _ in range(5):
            x, y, size = rng.uniform(0, w), rng.uniform(0.06, 0.34) * h, rng.uniform(16, 34) * d
            clouds.append((_cloud(size, p, rng), x - size * 1.5, y - size * 0.7))
    land = pygame.Surface((w, h), pygame.SRCALPHA)
    crater = None
    layers = 3
    for k in range(layers):
        depth = k / (layers - 1)
        colour = mix(mix(p.far, p.near, depth), p.bottom, 0.35 * (1 - depth))
        base = h * (0.46 + 0.17 * k)
        ridge = _ridge(w, base, h * (0.16 - 0.04 * k), rng, 4 * d)
        pygame.draw.polygon(land, colour, [(0, h), *ridge, (w, h)])
        snowy = p.cap_kind == "snow"
        lit = mix(colour, (250, 252, 255) if snowy else p.light, 0.55 if snowy else 0.2)
        pygame.draw.lines(land, lit, False, ridge, max(1, d // 2) * (2 if snowy else 1))
        top = min(y for _, y in ridge)
        if k == 0 and volcano is not None:
            crater = _volcano(sky, land, ridge, colour, lit, p, volcano, d)
            top = min(top, crater[1])
        if k == 0 and backdrop == "temple":
            top = min(top, _temple(land, ridge, colour, lit, p, d))
        _haze(land, int(top), h, p.bottom, 0.5 - 0.15 * k)
        if k == layers - 1 and p.cap_kind in ("grass", "snow"):
            _pines(land, ridge, shade(colour, 0.8), rng, d)
    if backdrop == "great-temple":
        _great_temple(land, p, d)
    return Layers(sky, land, tuple(clouds), crater)


TEMPLE_RED, TEMPLE_GOLD, TEMPLE_ROOF, TEMPLE_STONE = (150, 36, 30), (214, 168, 64), (38, 52, 58), (150, 140, 128)


def _eaves(surface: pygame.Surface, cx: float, y: float, half: float, depth: float, colour, edge, d: int) -> None:
    """A sweeping tiled roof: broad, sagging in the middle, its four corners turned up."""
    curl = depth * 0.9
    pts = [(cx - half - curl, y - curl * 0.9), (cx - half + depth * 0.6, y), (cx - half * 0.5, y + depth * 0.15),
           (cx + half * 0.5, y + depth * 0.15), (cx + half - depth * 0.6, y), (cx + half + curl, y - curl * 0.9),
           (cx + half * 0.62, y - depth * 1.35), (cx - half * 0.62, y - depth * 1.35)]
    pygame.draw.polygon(surface, colour, pts)
    for k in range(1, 9):                                        # rows of roof tiles
        x = cx - half * 0.62 + k * half * 1.24 / 9
        pygame.draw.line(surface, shade(colour, 0.75), (x, y - depth * 1.3), (x + (x - cx) * 0.15, y), max(1, d // 2))
    pygame.draw.lines(surface, edge, False, pts[:6], max(1, d))  # gilded eave line
    ridge_y = y - depth * 1.35
    pygame.draw.line(surface, edge, (cx - half * 0.62, ridge_y), (cx + half * 0.62, ridge_y), max(2, d + d // 2))
    for side in (-1, 1):                                         # ridge ornaments
        x = cx + side * half * 0.62
        pygame.draw.polygon(surface, edge, [(x, ridge_y), (x + side * depth * 0.5, ridge_y - depth * 0.9),
                                            (x - side * depth * 0.2, ridge_y - depth * 0.3)])


def _great_temple(land: pygame.Surface, p: Palette, d: int) -> None:
    """A large temple close behind the room: terrace and stair, a double-eaved hall, two pagodas."""
    w, h = land.get_size()
    night = p.stars
    dusk = mix(p.bottom, p.top, 0.4)
    tint = 0.55 if night else 0.85                               # backdrop light: dimmer by night

    def col(c):
        return mix(shade(c, tint), dusk, 0.25)

    red, gold, roof, stone = col(TEMPLE_RED), col(TEMPLE_GOLD), col(TEMPLE_ROOF), col(TEMPLE_STONE)
    glow = (255, 196, 110) if night else mix(gold, (255, 240, 200), 0.3)
    cx, ground = w * 0.5, h * 0.74
    # terrace with a central stair
    terrace_top = ground - h * 0.07
    pygame.draw.rect(land, stone, (cx - w * 0.36, terrace_top, w * 0.72, ground - terrace_top + h * 0.3))
    pygame.draw.line(land, shade(stone, 1.15), (cx - w * 0.36, terrace_top), (cx + w * 0.36, terrace_top), max(1, d))
    for k in range(9):                                            # balustrade posts
        x = cx - w * 0.34 + k * w * 0.085
        pygame.draw.rect(land, shade(stone, 0.85), (x, terrace_top - 3 * d, 2 * d, 3 * d))
    stair_w = w * 0.1
    for k in range(8):
        y = terrace_top + k * (ground - terrace_top) / 8
        pygame.draw.line(land, shade(stone, 0.8 + 0.03 * k), (cx - stair_w / 2, y), (cx + stair_w / 2, y), max(1, d))
    # the main hall: a row of red columns under a double-eaved roof
    hall_half, hall_h = w * 0.22, h * 0.17
    hall_top = terrace_top - hall_h
    pygame.draw.rect(land, shade(red, 0.7), (cx - hall_half, hall_top, 2 * hall_half, hall_h))
    for k in range(9):
        x = cx - hall_half + (k + 0.5) * 2 * hall_half / 9
        pygame.draw.rect(land, red, (x - 1.5 * d, hall_top, 3 * d, hall_h))
        if k not in (0, 8):                                       # lattice doors and windows between columns
            door = pygame.Rect(x + 2 * d, hall_top + hall_h * 0.25, 2 * hall_half / 9 - 4 * d, hall_h * 0.7)
            pygame.draw.rect(land, glow if night and k % 2 else shade(red, 0.55), door)
            for j in range(1, 4):
                pygame.draw.line(land, shade(red, 0.4), (door.x, door.y + j * door.h / 4),
                                 (door.right, door.y + j * door.h / 4), max(1, d // 2))
    pygame.draw.rect(land, gold, (cx - hall_half, hall_top, 2 * hall_half, 2 * d))   # gilded lintel
    _eaves(land, cx, hall_top, hall_half * 1.15, h * 0.05, roof, gold, d)
    upper_y = hall_top - h * 0.075
    pygame.draw.rect(land, shade(red, 0.8), (cx - hall_half * 0.62, upper_y, hall_half * 1.24, h * 0.03))
    _eaves(land, cx, upper_y, hall_half * 0.8, h * 0.045, roof, gold, d)
    # name board under the upper eaves
    pygame.draw.rect(land, gold, (cx - 7 * d, upper_y + d, 14 * d, 5 * d))
    pygame.draw.rect(land, shade(red, 0.6), (cx - 6 * d, upper_y + 2 * d, 12 * d, 3 * d))
    # red lanterns hanging from the lower eaves
    for side in (-1, 1):
        for k in (0.35, 0.75):
            x = cx + side * hall_half * k
            pygame.draw.line(land, gold, (x, hall_top + d), (x, hall_top + 4 * d), max(1, d // 2))
            lantern = (230, 70, 50) if night else col((210, 50, 40))
            pygame.draw.ellipse(land, lantern, (x - 2 * d, hall_top + 4 * d, 4 * d, 5 * d))
            pygame.draw.line(land, gold, (x - 2 * d, hall_top + 6 * d), (x + 2 * d, hall_top + 6 * d), max(1, d // 2))
    # a pagoda on each side
    for side in (-1, 1):
        px, y, half = cx + side * w * 0.33, terrace_top, w * 0.05
        for storey in range(5):
            height = h * (0.07 - 0.008 * storey)
            pygame.draw.rect(land, shade(red, 0.75), (px - half * 0.55, y - height, half * 1.1, height))
            if night and storey % 2 == 0:
                pygame.draw.rect(land, glow, (px - d, y - height * 0.7, 2 * d, height * 0.4))
            y -= height
            _eaves(land, px, y, half, h * 0.022, roof, gold, d)
            half *= 0.85
        pygame.draw.line(land, gold, (px, y - h * 0.03), (px, y - h * 0.09), max(1, d))
        for k in range(3):
            pygame.draw.circle(land, gold, (px, y - h * (0.045 + 0.016 * k)), max(1, round(1.3 * d - 0.3 * d * k)))


def _temple(land: pygame.Surface, ridge: list[tuple[float, float]], colour, lit, p: Palette, d: int) -> float:
    """A temple on the highest far peak: a walled hall and a five-tiered pagoda; returns its top."""
    w, _ = land.get_size()
    peak_x, peak_y = min(((x, y) for x, y in ridge if 0.25 * w < x < 0.85 * w), key=lambda q: q[1])
    body, roof = shade(colour, 0.82), shade(colour, 0.68)
    u = 1.6 * d                                                    # one temple unit
    glow = mix(p.light, (255, 200, 120), 0.6) if p.stars else None

    def eave(cx: float, y: float, half: float) -> None:
        """A sweeping roof: broad, its corners turned up."""
        pts = [(cx - half - 1.2 * u, y - 0.9 * u), (cx - half * 0.55, y - 0.2 * u), (cx - half * 0.35, y - 1.6 * u),
               (cx + half * 0.35, y - 1.6 * u), (cx + half * 0.55, y - 0.2 * u), (cx + half + 1.2 * u, y - 0.9 * u),
               (cx + half * 0.7, y + 0.5 * u), (cx - half * 0.7, y + 0.5 * u)]
        pygame.draw.polygon(land, roof, pts)
        pygame.draw.line(land, lit, pts[0], pts[1], max(1, d // 2))
        pygame.draw.line(land, lit, pts[4], pts[5], max(1, d // 2))

    # terrace wall and the main hall to the left of the pagoda
    ground = peak_y + 1.5 * u
    pygame.draw.rect(land, body, (peak_x - 16 * u, ground - 2 * u, 26 * u, 3 * u))
    hall_x = peak_x - 9 * u
    pygame.draw.rect(land, body, (hall_x - 5 * u, ground - 6 * u, 10 * u, 4 * u))
    eave(hall_x, ground - 6 * u, 6 * u)
    eave(hall_x, ground - 8.6 * u, 3.6 * u)
    if glow:
        for k in range(3):
            land.fill(glow, (hall_x - 3.5 * u + 2.6 * u * k, ground - 4.6 * u, u, 1.4 * u))
    # the pagoda: five storeys, each narrower, then a spire
    y, half = ground - 2 * u, 3.6 * u
    for storey in range(5):
        height = 3.2 * u - 0.25 * u * storey
        pygame.draw.rect(land, body, (peak_x - half * 0.6, y - height, half * 1.2, height))
        if glow and storey % 2 == 0:
            land.fill(glow, (peak_x - 0.4 * u, y - height * 0.7, 0.8 * u, 1.0 * u))
        y -= height
        eave(peak_x, y, half)
        half *= 0.84
    spire = y - 1.6 * u
    pygame.draw.line(land, roof, (peak_x, y), (peak_x, spire - 3 * u), max(1, d))
    for k in range(3):
        pygame.draw.circle(land, roof, (peak_x, spire - k * u), max(1, round(0.55 * u - 0.1 * u * k)))
    return spire - 3 * u


def _height_at(ridge: list[tuple[float, float]], x: float) -> float:
    """The skyline's height at ``x``."""
    for (x0, y0), (x1, y1) in zip(ridge, ridge[1:], strict=False):
        if x0 <= x <= x1:
            return y0 + (y1 - y0) * (x - x0) / max(x1 - x0, 1e-9)
    return ridge[-1][1]


def _volcano(sky: pygame.Surface, land: pygame.Surface, ridge: list[tuple[float, float]], colour: Colour,
             lit: Colour, p: Palette, rng: random.Random, d: int) -> tuple[float, float]:
    """A cone with a crater among the far mountains; returns the crater's mouth.

    At dusk and at night the crater glows; the glow goes on the sky, so the
    cone hides its lower half.
    """
    w, h = land.get_size()
    cx = rng.uniform(0.2, 0.8) * w
    height = rng.uniform(26, 36) * d
    top = _height_at(ridge, cx) - height * 0.75
    half = rng.uniform(1.6, 2.1) * height
    mouth = rng.uniform(3.0, 4.5) * d
    flank = []
    for i in range(13):
        s = i / 12
        flank.append((mouth + (half - mouth) * s, top + height * (1 - (1 - s) ** 2) + rng.uniform(-0.6, 0.6) * d))
    sx, sy = flank[-1]
    flank += [(sx + (h - sy) * 3 * j / 8, sy + (h - sy) * j / 8) for j in range(1, 9)]   # a gentle foot
    left = [(cx - dx, y) for dx, y in reversed(flank)]
    right = [(cx + dx, y) for dx, y in flank]
    dip = top + mouth * 0.4
    if sum(p.top) < 250:                                    # a dark sky (dusk or night): the crater glows
        size = round(14 * d)
        ys, xs = np.mgrid[0:2 * size, 0:2 * size]
        falloff = np.exp(-(((xs - size) ** 2 + (ys - size) ** 2) / size ** 2) * 4.0)[..., None]
        halo = _surface_from((np.array(shade(VOLCANO_GLOW, 0.5), np.float32) * falloff).astype(np.uint8))
        sky.blit(halo, (cx - size, top - size), special_flags=pygame.BLEND_RGB_ADD)
    pygame.draw.polygon(land, colour, [*left, (cx - mouth * 0.45, dip), (cx + mouth * 0.45, dip), *right])
    width = max(1, d // 2)
    for side in (left, right):                              # outline only where the cone stands above the range
        for a, b in zip(side, side[1:], strict=False):
            if max(a[1], b[1]) < _height_at(ridge, (a[0] + b[0]) / 2):
                pygame.draw.line(land, lit, a, b, width)
    return cx, top + mouth * 0.2


def _haze(surface: pygame.Surface, top: int, bottom: int, colour: Colour, strength: float) -> None:
    """Mist that thickens towards the foot of a mountain layer: a smooth vertical fade."""
    w = surface.get_width()
    rows = max(1, bottom - top)
    alpha = (np.linspace(0, 1, rows) ** 1.6 * 255 * strength).astype(np.uint8)
    layer = pygame.Surface((w, rows), pygame.SRCALPHA)
    layer.fill((*colour, 0))
    pixels = pygame.surfarray.pixels_alpha(layer)
    pixels[:, :] = alpha[None, :]
    del pixels
    surface.blit(layer, (0, top))


def _cloud(size: float, p: Palette, rng: random.Random) -> pygame.Surface:
    """A cloud of overlapping puffs, lit from above, on a clear sprite 3 x 1.4 ``size`` big."""
    layer = pygame.Surface((int(size * 3), int(size * 1.4)), pygame.SRCALPHA)
    lit, dark = mix(p.light, (255, 255, 255), 0.5), mix(p.bottom, p.top, 0.25)
    for _ in range(9):
        rx, ry = rng.uniform(0.3, 0.6) * size, rng.uniform(0.2, 0.36) * size
        cx, cy = rng.uniform(rx, size * 3 - rx), rng.uniform(size * 0.5, size * 0.9)
        pygame.draw.ellipse(layer, (*dark, 110), (cx - rx, cy - ry + size * 0.08, 2 * rx, 2 * ry))
        pygame.draw.ellipse(layer, (*lit, 150), (cx - rx, cy - ry, 2 * rx, 2 * ry * 0.9))
    return layer


def _pines(surface: pygame.Surface, ridge: list[tuple[float, float]], colour: Colour, rng: random.Random,
           d: int) -> None:
    for x, y in ridge[::2]:
        if rng.random() < 0.55:
            height = rng.uniform(7, 13) * d
            for tier in range(3):
                top = y - height + tier * height * 0.28
                half = height * (0.16 + 0.08 * tier)
                pygame.draw.polygon(surface, colour, [(x, top), (x - half, top + height * 0.42),
                                                      (x + half, top + height * 0.42)])


def _cave_scenery(surface: pygame.Surface, p: Palette, rng: random.Random, d: int,
                  crystals: list[tuple[float, float]]) -> None:
    w, h = surface.get_size()
    for _ in range(7):
        x, width = rng.uniform(0, w), rng.uniform(10, 26) * d
        pts = [(x - width / 2, h)]
        for k in range(1, 8):
            pts.append((x + rng.uniform(-0.5, 0.5) * width * 0.6, h - h * k / 7))
        pts.append((x + width / 2, h))
        pygame.draw.polygon(surface, mix(p.far, p.top, 0.3), [(x - width / 2, h), (x - width * 0.35, 0),
                                                               (x + width * 0.35, 0), (x + width / 2, h)])
    for _ in range(int(w / (14 * d))):
        x, length = rng.uniform(0, w), rng.uniform(6, 26) * d
        width = rng.uniform(2, 5) * d
        pygame.draw.polygon(surface, p.near, [(x - width, 0), (x + width, 0), (x, length)])
        pygame.draw.line(surface, shade(p.near, 1.4), (x - width * 0.4, 0), (x, length * 0.9), max(1, d // 2))
    for cx, cy in crystals:
        for _ in range(rng.randint(2, 4)):
            a = rng.uniform(-0.6, 0.6)
            length = rng.uniform(4, 9) * d
            tip = (cx + math.sin(a) * length, cy - math.cos(a) * length)
            side = (math.cos(a) * 1.6 * d, math.sin(a) * 1.6 * d)
            pygame.draw.polygon(surface, mix(p.light, (20, 40, 50), 0.35), [(cx - side[0], cy - side[1]), tip,
                                                                           (cx + side[0], cy + side[1])])
            pygame.draw.line(surface, mix(p.light, (255, 255, 255), 0.5), (cx, cy), tip, max(1, d // 2))


def _hall_scenery(surface: pygame.Surface, p: Palette, rng: random.Random, d: int) -> list[pygame.Rect]:
    """Pillars, beams, banners and lit paper windows; returns the windows."""
    w, h = surface.get_size()
    bay = 40 * d
    beam = shade(p.far, 0.9)
    windows = []
    for x in range(0, w + bay, bay):
        for i in range(2):
            px = x + bay // 2
            py = int(h * (0.12 + i * 0.4))
            panel = pygame.Rect(px - 9 * d, py, 18 * d, 24 * d)
            windows.append(panel)
            glow = pygame.Surface((panel.w + 12 * d, panel.h + 12 * d), pygame.SRCALPHA)
            for r in range(5):
                pygame.draw.rect(glow, (*p.light, 12), glow.get_rect().inflate(-r * 2 * d, -r * 2 * d),
                                 border_radius=4 * d)
            surface.blit(glow, (panel.x - 6 * d, panel.y - 6 * d))
            surface.fill(mix(p.light, p.bottom, 0.45), panel)
            surface.fill(mix(p.light, (255, 255, 255), 0.3), panel.inflate(-4 * d, -4 * d))
            for k in range(1, 4):
                surface.fill(beam, (panel.x + k * panel.w // 4, panel.y, max(1, d // 2) + 1, panel.h))
            for k in range(1, 5):
                surface.fill(beam, (panel.x, panel.y + k * panel.h // 5, panel.w, max(1, d // 2) + 1))
            pygame.draw.rect(surface, shade(beam, 0.8), panel, max(2, d))
        pillar = pygame.Rect(x - 3 * d, 0, 6 * d, h)
        for k in range(pillar.w):
            t = k / pillar.w
            surface.fill(shade(p.far, 0.7 + 0.8 * math.sin(math.pi * t) ** 0.6), (pillar.x + k, 0, 1, h))
    for y in (int(h * 0.06), int(h * 0.48)):
        surface.fill(shade(beam, 1.2), (0, y, w, 3 * d))
        surface.fill(shade(beam, 0.7), (0, y + 3 * d, w, d))
    for _ in range(3):
        x = rng.randrange(bay // 2, w, bay)
        banner = pygame.Rect(x + bay // 4 - 4 * d, int(h * 0.09), 8 * d, 22 * d)
        surface.fill(shade(p.wood, 0.8), banner)
        surface.fill(shade(p.wood, 1.1), banner.inflate(-2 * d, -2 * d))
        pygame.draw.circle(surface, (74, 190, 136), banner.center, 3 * d)
        pygame.draw.circle(surface, (30, 90, 64), banner.center, d)
    return windows


# ---------------------------------------------------------------------- tiles
class TileArt:
    """The tiles of one theme at one detail, drawn once and kept."""

    VARIANTS = 4

    def __init__(self, theme: str, detail: int):
        self.theme, self.p, self.d, self.t = theme, PALETTES[theme], detail, TILE * detail
        self._cache: dict[tuple, pygame.Surface] = {}

    def _keep(self, key: tuple, make) -> pygame.Surface:
        if key not in self._cache:
            self._cache[key] = make()
        return self._cache[key]

    def stone(self, variant: int, bricks: str = "ashlar") -> pygame.Surface:
        v = variant % self.VARIANTS
        make = {"ashlar": self._stone, "rubble": self._rubble, "blocks": self._blocks,
                "herringbone": self._herringbone}[bricks]
        return self._keep(("stone", bricks, v), lambda: make(v))

    def _brick(self, s: pygame.Surface, r: pygame.Rect, tone, rng: random.Random) -> None:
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
    return row == 0 or room.tile(col, row - 1) not in SOLID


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
            elif tile is Tile.VENT:
                surface.blit(art.vent(), (x, y))
    for row in range(ROWS):
        for col in range(COLUMNS):
            if room.tile(col, row) in (Tile.STONE, Tile.VENT) and _exposed(room, col, row):
                _cap(surface, art.p, col * t, row * t, t, d, rng, room.look("grass"))
    return surface


FLOWER_COLOURS = ((236, 92, 96), (250, 214, 92), (240, 240, 250), (196, 120, 220))


def _cap(surface: pygame.Surface, p: Palette, x: int, y: int, t: int, d: int, rng: random.Random,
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


# ---------------------------------------------------------------- moving art
def draw_seal(surface: pygame.Surface, cx: float, cy: float, time: float, d: int) -> None:
    """A jade disc with a carved ring, bobbing, with a gold cord and a glint."""
    cy += math.sin(time * 3 + cx * 0.01) * 1.5 * d
    r = 3.3 * d
    pygame.draw.line(surface, (222, 176, 60), (cx, cy + r * 0.6), (cx, cy + r * 1.5), max(1, d // 2))
    pygame.draw.circle(surface, (210, 160, 50), (cx, cy + r * 1.6), max(1, d // 2) + 1)
    pygame.draw.circle(surface, (16, 70, 50), (cx, cy), r + max(1, d // 2))
    pygame.draw.circle(surface, (52, 168, 118), (cx, cy), r)
    pygame.draw.circle(surface, (120, 222, 170), (cx - r * 0.25, cy - r * 0.25), r * 0.7)
    pygame.draw.circle(surface, (70, 192, 138), (cx, cy), r * 0.68)
    pygame.draw.circle(surface, (30, 110, 80), (cx, cy), r * 0.62, max(1, d // 2))
    pygame.draw.circle(surface, (18, 60, 44), (cx, cy), r * 0.26)
    if int(time * 1.5 + cx) % 4 == 0:
        g = (cx - r * 0.45, cy - r * 0.5)
        pygame.draw.line(surface, (255, 255, 255), (g[0] - d, g[1]), (g[0] + d, g[1]), max(1, d // 2))
        pygame.draw.line(surface, (255, 255, 255), (g[0], g[1] - d), (g[0], g[1] + d), max(1, d // 2))


def draw_flame(surface: pygame.Surface, x: float, bottom: float, height: float, width: float, time: float,
               d: int) -> None:
    """A jet of fire from a vent: flickering tongues, a hot core, sparks and a glow."""
    x, width = x - width * 0.2, width * 1.4
    glow = _glow(int(width * 3.2), int(height * 1.3), (150, 60, 14))
    gw, gh = glow.get_size()
    flicker = 0.85 + 0.15 * math.sin(time * 13 + x)
    if flicker < 1:
        glow = glow.copy()
        glow.fill((round(255 * flicker),) * 3, special_flags=pygame.BLEND_MULT)
    surface.blit(glow, (x + width / 2 - gw / 2, bottom - gh * 0.8), special_flags=pygame.BLEND_ADD)
    layers = (((200, 52, 20), 1.0, 1.0), ((246, 128, 34), 0.78, 0.86), ((255, 204, 90), 0.52, 0.66),
              ((255, 246, 212), 0.26, 0.4))
    centre = x + width / 2
    for i, (colour, wide, tall) in enumerate(layers):
        half = width / 2 * wide
        tongues = 3
        pts = [(centre - half, bottom)]
        for k in range(tongues):
            f0, f1 = k / tongues, (k + 0.5) / tongues
            flick = 0.75 + 0.25 * math.sin(time * (17 + 3 * k) + i * 1.3 + x * 0.1 + k * 2.1)
            tip_height = height * tall * flick * (0.7 + 0.3 * math.sin(math.pi * f1))
            sway = math.sin(time * 11 + k + i) * width * 0.08
            pts.append((centre - half + 2 * half * f0 + sway * 0.5, bottom - tip_height * 0.45))
            pts.append((centre - half + 2 * half * f1 + sway, bottom - tip_height))
        pts.append((centre + half, bottom - height * tall * 0.3))
        pts.append((centre + half, bottom))
        pygame.draw.polygon(surface, colour, pts)
    for k in range(4):
        rise = (time * 1.6 + k * 0.27) % 1
        sx = centre + math.sin(time * 7 + k * 2.4) * width * 0.4 * rise
        sy = bottom - rise * height * 1.15
        size = max(1, round(d * (1 - rise))) + 1
        surface.fill((255, 226, 140), (sx, sy, size, size))


_GLOWS: dict[tuple[int, int, Colour], pygame.Surface] = {}


def _glow(w: int, h: int, colour: Colour) -> pygame.Surface:
    """A soft elliptical light for additive blending, kept once made."""
    key = (w, h, colour)
    if key not in _GLOWS:
        ys, xs = np.mgrid[0:h, 0:w]
        r2 = ((xs - w / 2) / (w / 2)) ** 2 + ((ys - h * 0.8) / (h * 0.8)) ** 2
        falloff = np.exp(-r2 * 3.2)[..., None]
        rgb = (np.array(colour, np.float32) * falloff).astype(np.uint8)
        _GLOWS[key] = _surface_from(rgb)
    return _GLOWS[key]


class BladeArt:
    """A spinning saw blade, drawn in a few turning steps."""

    STEPS = 6

    def __init__(self, detail: int):
        self.d = detail
        self.frames = [self._frame(k) for k in range(self.STEPS)]

    def _frame(self, k: int) -> pygame.Surface:
        d = self.d
        r = 4.2 * d
        size = int(2 * r + 2 * d)
        s = pygame.Surface((size, size), pygame.SRCALPHA)
        c = size / 2
        angle = k * (2 * math.pi / 8) / self.STEPS
        teeth = 8
        pts = []
        for i in range(teeth * 2):
            a = angle + i * math.pi / teeth
            rr = r if i % 2 == 0 else r * 0.74
            pts.append((c + math.cos(a) * rr, c + math.sin(a) * rr))
        pygame.draw.polygon(s, (60, 62, 72), [(c + (x - c) * 1.08, c + (y - c) * 1.08) for x, y in pts])
        pygame.draw.polygon(s, (178, 182, 196), pts)
        pygame.draw.circle(s, (210, 214, 226), (c - r * 0.15, c - r * 0.15), r * 0.6)
        pygame.draw.circle(s, (150, 154, 170), (c, c), r * 0.6, max(1, d // 2))
        pygame.draw.arc(s, (255, 255, 255), (c - r * 0.5, c - r * 0.5, r, r), 2.2 + angle, 3.4 + angle, max(1, d // 2))
        pygame.draw.circle(s, (60, 62, 72), (c, c), r * 0.22)
        pygame.draw.circle(s, (120, 124, 140), (c, c), r * 0.12)
        return s

    def blit(self, surface: pygame.Surface, cx: float, cy: float, time: float) -> None:
        frame = self.frames[int(time * 30) % self.STEPS]
        surface.blit(frame, (round(cx - frame.get_width() / 2), round(cy - frame.get_height() / 2)))
