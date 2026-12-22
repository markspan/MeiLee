"""What is behind a room: sky, mountains, cave walls or temple halls, in layers."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np
import pygame

from ..interiors import CAVES, HALLS, Brush, Interior
from ..level import Room
from ..palette import PALETTES, Colour, Palette, mix, shade
from ..riverside import RIVERSIDE
from ..vistas import VISTAS, Vista
from .texture import gradient, noise, ridge_line, surface_from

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
    vista: Vista | None = None                                     # a close backdrop's moving water
    interior: Interior | None = None                               # what moves in an inside scene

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
    complex standing close behind the room. The names in
    :mod:`MeiLee.interiors` paint whole scenes behind caves and halls.
    """
    p = PALETTES[theme]
    nrng = np.random.default_rng(seed)
    rng = random.Random(seed)
    k = SOFT_SHRINK
    sw, sh, sd = max(1, w // k), max(1, h // k), detail / k
    rgb = gradient(sw, sh, p.top, p.bottom)
    sun = None
    if p.kind == "sky":
        sun = _sky_glow(rgb, p, rng, sd)
    elif p.kind == "cave":
        texture = noise(sw, sh, max(2, round(24 * sd)), nrng) * 0.6 + noise(sw, sh, max(2, round(6 * sd)), nrng) * 0.4
        rgb *= (0.7 + 0.6 * texture)[..., None]
        ys, xs = np.mgrid[0:sh, 0:sw]
        for cx, cy in _crystal_spots(w, h, seed):
            falloff = np.exp(-((xs - cx / k) ** 2 + (ys - cy / k) ** 2) / (2 * (14 * sd) ** 2))[..., None]
            rgb += (np.array(p.light, np.float32) - rgb) * falloff * 0.35
    else:
        texture = noise(sw, sh, max(2, round(3 * sd)), nrng)
        rgb *= (0.9 + 0.16 * texture)[..., None]
    soft = surface_from(np.clip(rgb, 0, 255).astype(np.uint8))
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
    scenes = {"cave": CAVES, "hall": HALLS}[p.kind]
    if backdrop in scenes:
        return Layers(surface, interior=scenes[backdrop](Brush(surface, detail), p, rng))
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
        ridge = ridge_line(w, base, h * (0.16 - 0.04 * k), rng, 4 * d)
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
    painter = {**VISTAS, **RIVERSIDE}.get(backdrop)
    vista = painter(land, p, rng, d) if painter else None
    return Layers(sky, land, tuple(clouds), crater, vista=vista)


def _temple(land: pygame.Surface, ridge: list[tuple[float, float]], colour: Colour, lit: Colour, p: Palette,
            d: int) -> float:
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
        halo = surface_from((np.array(shade(VOLCANO_GLOW, 0.5), np.float32) * falloff).astype(np.uint8))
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
