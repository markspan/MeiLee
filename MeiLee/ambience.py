"""Life in the backdrops: clouds, birds, volcano smoke, snow, stars, motes, water, lamps, steam and sparks.

A room's picture is kept as a :class:`Scene` of layers: the sky, the land in
front of it (mountains and haze, open-air themes only) and the tiles. What
moves is drawn between them every frame: clouds and smoke behind the
mountains; birds, bats, snow, motes and lamplight in front of them but
behind the tiles, so nothing ever covers the playfield.

Everything that moves is a pure function of the time and the room's seed:
a frame can be drawn for any moment without keeping state, and a room always
looks the same at the same moment. Positions are pixels; speeds in the
configuration are world units per second.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field
from typing import Protocol

import numpy as np
import pygame

from .config import BackdropConfig
from .interiors import Interior
from .level import COLUMNS, ROWS, TILE, Room
from .scenery import (
    PALETTES,
    VOLCANO_GLOW,
    Colour,
    Layers,
    Palette,
    backdrop_layers,
    mix,
    paint_tiles,
    room_seed,
    shade,
)

TAU = math.tau


class Part(Protocol):
    """Something that moves in a backdrop: it draws itself as it is ``t`` seconds in."""

    def draw(self, surface: pygame.Surface, t: float) -> None:
        ...


def _scaled(colour: Colour, f: float) -> Colour:
    return tuple(max(0, min(255, round(c * f))) for c in colour)         # type: ignore[return-value]


def _light(width: int, height: int, colour: Colour) -> pygame.Surface:
    """A soft glow for additive blending: ``colour`` in the middle, black at the edges."""
    ys, xs = np.mgrid[0:height, 0:width]
    r2 = ((xs - width / 2) / (width / 2)) ** 2 + ((ys - height / 2) / (height / 2)) ** 2
    rgb = (np.array(colour, np.float32) * np.exp(-r2 * 3.0)[..., None]).astype(np.uint8)
    return pygame.surfarray.make_surface(rgb.swapaxes(0, 1))


# ------------------------------------------------------------------ the sky
class Clouds:
    """Clouds drifting with the wind, the bigger (nearer) ones faster, round and round the sky."""

    def __init__(self, clouds: tuple[tuple[pygame.Surface, float, float], ...], width: int, speed: float):
        biggest = max(sprite.get_width() for sprite, _, _ in clouds)
        self.width = width
        self.clouds = [(sprite, x, y, speed * (0.4 + 0.6 * sprite.get_width() / biggest))
                       for sprite, x, y in clouds]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for sprite, x0, y, v in self.clouds:
            span = sprite.get_width()
            x = (x0 + span + v * t) % (self.width + span) - span
            surface.blit(sprite, (round(x), round(y)))


class Smoke:
    """Puffs rising from a volcano's crater, swelling, leaning with the wind and thinning out."""

    PUFFS_PER_SECOND = 4.0
    JITTER = 64

    def __init__(self, crater: tuple[float, float], d: int, cfg: BackdropConfig, wind: float, p: Palette,
                 seed: int):
        self.x, self.y = crater
        self.d, self.wind = d, wind
        self.rise, self.life = cfg.smoke_rise * d, max(cfg.smoke_life, 0.5)
        dark = sum(p.top) < 250
        self.colour = mix(p.far, (60, 52, 62) if dark else (150, 144, 148), 0.55)
        self.glow = VOLCANO_GLOW if dark else None
        rng = random.Random(seed)
        self.jitter = [(rng.uniform(-1, 1), rng.uniform(0.8, 1.25), rng.uniform(0.8, 1.2))
                       for _ in range(self.JITTER)]
        self.step = max(1, d // 2)
        self._sprites: dict[tuple[int, int], pygame.Surface] = {}

    def _puff(self, radius: int, warmth: int) -> pygame.Surface:
        """A round puff, lit from above and darker underneath; ``warmth`` 0-3 tints it with the crater's glow."""
        key = (radius, warmth)
        if key not in self._sprites:
            colour = self.colour if self.glow is None else mix(self.colour, self.glow, warmth * 0.18)
            size = 2 * radius + 1
            ys, xs = np.mgrid[0:size, 0:size]
            r2 = ((xs - radius) ** 2 + (ys - radius) ** 2) / max(radius, 1) ** 2
            light = 1.18 - 0.4 * ys / max(size - 1, 1)
            rgb = np.clip(np.array(colour, np.float32) * light[..., None], 0, 255).astype(np.uint8)
            puff = pygame.Surface((size, size), pygame.SRCALPHA)
            pygame.surfarray.blit_array(puff, rgb.swapaxes(0, 1))
            alpha = pygame.surfarray.pixels_alpha(puff)
            alpha[:, :] = (np.clip(1 - r2, 0, 1) ** 1.2 * 255).astype(np.uint8).T
            del alpha
            self._sprites[key] = puff
        return self._sprites[key]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        every = 1 / self.PUFFS_PER_SECOND
        d = self.d
        for i in range(math.floor((t - self.life) / every) + 1, math.floor(t / every) + 1):
            age = t - i * every
            if age < 0:
                continue
            sway, grow, lift = self.jitter[i % self.JITTER]
            k = age / self.life
            x = self.x + self.wind * 3.2 * d * age * k + sway * 1.2 * d * math.sqrt(age)
            y = self.y - self.rise * lift * age * (1 - 0.4 * k)
            radius = round((1.6 + 0.9 * age * grow) * d / self.step) * self.step
            warmth = max(0, 3 - int(age / 0.7)) if self.glow else 0
            alpha = 215 * min(1.0, age / 0.4) * (1 - k) ** 1.1
            sprite = self._puff(radius, warmth)
            sprite.set_alpha(round(alpha))
            surface.blit(sprite, (round(x - radius), round(y - radius)))


class Twinkles:
    """Bright stars that flare and fade."""

    LEVELS = 4

    def __init__(self, size: tuple[int, int], d: int, p: Palette, seed: int, count: int = 18):
        w, h = size
        rng = random.Random(seed)
        self.stars = [(rng.uniform(0, w), rng.uniform(0, 0.6 * h), rng.uniform(0.15, 0.5), rng.uniform(0, TAU))
                      for _ in range(count)]
        self.sprites = [self._cross(max(2, round(3.5 * d * (k + 1) / self.LEVELS)), _scaled(p.light, (k + 1) / 5))
                        for k in range(self.LEVELS)]

    @staticmethod
    def _cross(arm: int, colour: Colour) -> pygame.Surface:
        size = 2 * arm + 1
        rgb = np.zeros((size, size, 3), np.float32)
        fade = (1 - np.abs(np.arange(size) - arm) / (arm + 1)) ** 2
        rgb[arm, :, :] = fade[:, None]
        rgb[:, arm, :] = np.maximum(rgb[:, arm, :], fade[:, None])
        rgb *= np.array(colour, np.float32)
        return pygame.surfarray.make_surface(rgb.astype(np.uint8))

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, rate, phase in self.stars:
            level = math.sin(TAU * rate * t + phase)
            if level < 0.35:
                continue
            sprite = self.sprites[min(self.LEVELS - 1, int((level - 0.35) / 0.65 * self.LEVELS))]
            half = sprite.get_width() // 2
            surface.blit(sprite, (round(x) - half, round(y) - half), special_flags=pygame.BLEND_RGB_ADD)


class ShootingStars:
    """Now and then a streak of light across the night sky."""

    DURATION = 0.9                    # s
    SPEED = 220                       # units/s
    TAIL = 28                         # units

    def __init__(self, size: tuple[int, int], d: int, p: Palette, seed: int, every: float):
        self.w, self.h = size
        self.d, self.p, self.seed, self.every = d, p, seed, every

    def draw(self, surface: pygame.Surface, t: float) -> None:
        if self.every <= 0:
            return
        n = math.floor(t / self.every)
        for m in (n - 1, n):
            rng = random.Random(self.seed * 31 + m)
            age = t - (m * self.every + rng.uniform(0, self.every * 0.6))
            if not 0 <= age < self.DURATION:
                continue
            x0, y0 = rng.uniform(0.1, 0.9) * self.w, rng.uniform(0.04, 0.3) * self.h
            angle = math.radians(rng.uniform(18, 36))
            heading = (math.cos(angle) * rng.choice((-1, 1)), math.sin(angle))
            travelled = self.SPEED * self.d * age
            head = (x0 + heading[0] * travelled, y0 + heading[1] * travelled)
            tail = min(travelled, self.TAIL * self.d)
            bright = math.sin(math.pi * age / self.DURATION)
            for k in range(6):
                a, b = tail * k / 6, tail * (k + 1) / 6
                sky = mix(self.p.top, self.p.bottom, min(1.0, head[1] / self.h))
                colour = mix(sky, (255, 255, 240), bright * (1 - k / 6))
                pygame.draw.line(surface, colour, (head[0] - heading[0] * a, head[1] - heading[1] * a),
                                 (head[0] - heading[0] * b, head[1] - heading[1] * b), max(1, self.d // 2))


@dataclass(frozen=True, slots=True)
class _Flock:
    start: float
    direction: int
    speed: float
    y: float
    members: tuple[tuple[float, float, float, float], ...]       # behind, below, phase, scale


class Birds:
    """Flocks of birds (or bats at night) crossing the room now and then, beating their wings."""

    def __init__(self, size: tuple[int, int], d: int, cfg: BackdropConfig, colour: Colour, seed: int,
                 bats: bool = False):
        self.w, self.h = size
        self.d, self.colour, self.seed, self.bats = d, colour, seed, bats
        self.every = cfg.bird_every
        self.speed = cfg.bird_speed * d * (1.3 if bats else 1.0)
        self.flap = cfg.flap_rate * (2.2 if bats else 1.0)
        self.margin = 20 * d
        self.longest = (self.w + 2 * self.margin + 40 * d) / (self.speed * 0.8) if self.speed > 0 else 0.0
        self._flocks: dict[int, _Flock] = {}

    def _flock(self, n: int) -> _Flock:
        if n not in self._flocks:
            if len(self._flocks) > 16:
                self._flocks.clear()
            rng = random.Random(self.seed * 1009 + n)
            count = rng.choice((1, 2) if self.bats else (1, 3, 4, 5, 6, 7))
            members = [(0.0, 0.0, rng.uniform(0, TAU), rng.uniform(0.9, 1.1))]
            for i in range(1, count):
                rank, side = (i + 1) // 2, 1 if i % 2 else -1
                members.append((rank * rng.uniform(6, 8) * self.d, side * rank * rng.uniform(2.5, 4) * self.d,
                                rng.uniform(0, TAU), rng.uniform(0.85, 1.1)))
            self._flocks[n] = _Flock(n * self.every + rng.uniform(0, self.every * 0.7), rng.choice((-1, 1)),
                                     self.speed * rng.uniform(0.8, 1.2), rng.uniform(0.1, 0.42) * self.h,
                                     tuple(members))
        return self._flocks[n]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        if self.every <= 0 or self.speed <= 0:
            return
        for n in range(math.floor((t - self.longest) / self.every), math.floor(t / self.every) + 1):
            flock = self._flock(n)
            age = t - flock.start
            if age < 0:
                continue
            travelled = flock.speed * age - self.margin
            if travelled > self.w + self.margin + 40 * self.d:
                continue
            lead = travelled if flock.direction > 0 else self.w - travelled
            for behind, below, phase, scale in flock.members:
                x = lead - flock.direction * behind
                bob = math.sin(t * (5.0 if self.bats else 1.3) + phase) * (3 if self.bats else 1.2) * self.d
                self._bird(surface, x, flock.y + below + bob, scale, phase, t)

    def _bird(self, surface: pygame.Surface, x: float, y: float, scale: float, phase: float, t: float) -> None:
        span = (4.5 if self.bats else 6.0) * scale * self.d
        beat = math.sin(TAU * self.flap * t + phase)
        if not self.bats and math.sin(TAU * 0.12 * t + phase * 3) > 0.4:
            beat = 0.45                                       # gliding, wings held up
        tip, elbow = -beat * span * 0.34, -beat * span * 0.1 - span * 0.06
        if self.bats:
            points = [(x - span / 2, y + tip), (x - span * 0.34, y + tip * 0.3 + span * 0.12),
                      (x - span * 0.18, y + span * 0.02), (x, y + span * 0.06), (x + span * 0.18, y + span * 0.02),
                      (x + span * 0.34, y + tip * 0.3 + span * 0.12), (x + span / 2, y + tip)]
        else:
            points = [(x - span / 2, y + tip), (x - span / 4, y + elbow), (x, y + span * 0.05),
                      (x + span / 4, y + elbow), (x + span / 2, y + tip)]
        pygame.draw.lines(surface, self.colour, False, points, max(1, round(self.d * scale * 0.5)))


class Snowfall:
    """Flakes falling and swaying, the nearer (bigger) ones faster."""

    def __init__(self, size: tuple[int, int], d: int, cfg: BackdropConfig, wind: float, seed: int):
        self.w, self.h = size
        self.d, self.wind = d, wind
        n = int(self.w * self.h / (700 * d))
        rng = np.random.default_rng(seed)
        self.x0, self.y0 = rng.uniform(0, self.w, n), rng.uniform(0, self.h, n)
        depth = rng.uniform(0.55, 1.4, n)
        self.speed = depth * cfg.snow_speed * d
        self.sway = rng.uniform(1.5, 5.0, n) * d
        self.rate = rng.uniform(0.25, 0.7, n) * TAU
        self.phase = rng.uniform(0, TAU, n)
        small = max(1, d // 2)
        self.size = np.where(depth > 1.15, small + max(1, d // 4), small).astype(int)

    def draw(self, surface: pygame.Surface, t: float) -> None:
        pad = 4 * self.d
        y = (self.y0 + self.speed * t) % (self.h + 2 * pad) - pad
        x = (self.x0 + self.wind * self.speed * 0.3 * t + self.sway * np.sin(self.rate * t + self.phase)) % self.w
        for xi, yi, s in zip(x.astype(int).tolist(), y.astype(int).tolist(), self.size.tolist(), strict=True):
            surface.fill((245, 248, 255), (xi, yi, s, s))


# ------------------------------------------------------------ caves and halls
class Motes:
    """Specks of light drifting through the air: spores rising in caves, dust turning in temple halls."""

    def __init__(self, size: tuple[int, int], d: int, count: int, colour: Colour, rise: float, seed: int):
        self.w, self.h = size
        self.d, self.colour = d, colour
        rng = np.random.default_rng(seed)
        self.x0, self.y0 = rng.uniform(0, self.w, count), rng.uniform(0, self.h, count)
        self.vx = rng.uniform(-1.5, 1.5, count) * d
        self.vy = -rng.uniform(0.4, 1.0, count) * rise * d
        self.sway = rng.uniform(2, 6, count) * d
        self.rate = rng.uniform(0.1, 0.35, count) * TAU
        self.pulse = rng.uniform(0.2, 0.6, count) * TAU
        self.phase = rng.uniform(0, TAU, count)
        self.size = np.where(rng.random(count) < 0.25, max(1, d // 2) + 1, max(1, d // 2)).astype(int)

    def draw(self, surface: pygame.Surface, t: float) -> None:
        x = (self.x0 + self.vx * t + self.sway * np.sin(self.rate * t + self.phase)) % self.w
        y = (self.y0 + self.vy * t) % self.h
        glow = 0.55 + 0.45 * np.sin(self.pulse * t + self.phase)
        for xi, yi, g, s in zip(x.astype(int).tolist(), y.astype(int).tolist(), glow.tolist(), self.size.tolist(),
                                strict=True):
            surface.fill(_scaled(self.colour, g), (xi, yi, s, s), special_flags=pygame.BLEND_RGB_ADD)


class Glimmer:
    """Lights that breathe: crystals in a cave pulsing slowly, paper windows flickering like lamps."""

    LEVELS = 8

    def __init__(self, rects: list[pygame.Rect], colour: Colour, flicker: bool, seed: int):
        rng = random.Random(seed)
        self.rects = [(r, rng.uniform(0, TAU), rng.uniform(0.8, 1.25)) for r in rects]
        self.flicker = flicker
        sizes = {(r.w, r.h) for r in rects}
        self.sprites = {(w, h): [_light(w, h, _scaled(colour, (k + 1) / self.LEVELS)) for k in range(self.LEVELS)]
                        for w, h in sizes}

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for rect, phase, rate in self.rects:
            if self.flicker:
                level = 0.55 + 0.25 * math.sin(7.3 * rate * t + phase) + 0.2 * math.sin(13.1 * t + 2 * phase)
            else:
                level = 0.5 + 0.5 * math.sin(0.9 * rate * t + phase)
            k = min(self.LEVELS - 1, max(0, int(level * self.LEVELS)))
            surface.blit(self.sprites[(rect.w, rect.h)][k], rect.topleft, special_flags=pygame.BLEND_RGB_ADD)


class Cascade:
    """Falling water: bright streaks sliding down a waterfall, faster towards the foot."""

    def __init__(self, rects: tuple[pygame.Rect, ...], d: int, colour: Colour, speed: float, seed: int):
        rng = random.Random(seed)
        self.d, self.speed = d, speed
        self.streaks = [(rect, rng.uniform(rect.left + d, rect.right - d), rng.uniform(0, 1),
                         rng.uniform(4, 12) * d, rng.uniform(0.8, 1.3))
                        for rect in rects for _ in range(max(1, rect.w // (2 * d)))]
        self.colour = colour

    def draw(self, surface: pygame.Surface, t: float) -> None:
        width = max(1, self.d // 2)
        for rect, x, phase, length, rate in self.streaks:
            u = (phase + t * rate * self.speed / rect.h) % 1.0
            y = rect.top + rect.h * u * u ** 0.25                      # gathering speed as it falls
            pygame.draw.line(surface, self.colour, (x, y), (x, min(rect.bottom, y + length)), width)


class Ripples:
    """Glints on still water: short bright dashes that brighten and fade, and drift a little."""

    LEVELS = 6

    def __init__(self, rects: tuple[pygame.Rect, ...], d: int, colour: Colour, seed: int, density: float):
        rng = random.Random(seed)
        self.glints = [(rng.uniform(rect.left, rect.right), rng.uniform(rect.top, rect.bottom),
                        rng.uniform(0, TAU), rng.uniform(0.6, 1.4))
                       for rect in rects for _ in range(max(1, round(rect.w * rect.h * density / (d * d))))]
        self.sprites = []
        for k in range(self.LEVELS):
            dash = pygame.Surface((max(2, 6 * d), max(1, d // 2 + 1)))
            dash.fill(_scaled(colour, (k + 1) / self.LEVELS))
            self.sprites.append(dash)
        self.d = d

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, phase, rate in self.glints:
            level = math.sin(rate * t + phase)
            if level <= 0.2:
                continue
            k = min(self.LEVELS - 1, int((level - 0.2) / 0.8 * self.LEVELS))
            drift = math.sin(0.3 * t + phase) * 2 * self.d
            surface.blit(self.sprites[k], (x + drift, y), special_flags=pygame.BLEND_RGB_ADD)


# --------------------------------------------------------------- the interiors
class Steam:
    """Vapour curling up from woks, pools and incense: pale puffs that swell, sway and thin out."""

    PUFFS = 7                         # in the air over each source
    LEVELS = 10

    def __init__(self, sources: tuple[tuple[float, float, float], ...], d: int, colour: Colour, rise: float, seed: int):
        rng = random.Random(seed)
        self.d, self.rise = d, rise
        self.puffs = [(x, y, size, rng.random() / self.PUFFS + k / self.PUFFS, rng.uniform(0, TAU),
                       rng.uniform(0.85, 1.15))
                      for x, y, size in sources for k in range(self.PUFFS)]
        self.colour = colour
        self.sprites: dict[tuple[float, int], pygame.Surface] = {}

    def _puff(self, size: float, level: int) -> pygame.Surface:
        """A soft round puff, ``level`` steps into its life."""
        if (size, level) not in self.sprites:
            age = (level + 0.5) / self.LEVELS
            radius = max(2, round(size * (0.5 + 1.3 * age) * self.d))
            ys, xs = np.mgrid[0:2 * radius, 0:2 * radius]
            r2 = ((xs - radius + 0.5) ** 2 + (ys - radius + 0.5) ** 2) / radius ** 2
            puff = pygame.Surface((2 * radius, 2 * radius), pygame.SRCALPHA)
            puff.fill((*self.colour, 0))
            alpha = pygame.surfarray.pixels_alpha(puff)
            density = 92 * math.sin(math.pi * min(1.0, age * 1.1 + 0.08))
            alpha[:, :] = (np.clip(1 - r2, 0, 1) ** 1.5 * density).astype(np.uint8).T
            del alpha
            self.sprites[size, level] = puff
        return self.sprites[size, level]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, size, offset, phase, rate in self.puffs:
            height = 14 + 5 * size                                    # how far it climbs before it is gone (units)
            age = (offset + t * rate * self.rise / height) % 1.0
            puff = self._puff(size, int(age * self.LEVELS))
            sway = math.sin(age * 5 + phase + t * 0.3) * size * 0.7 * age
            half = puff.get_width() / 2
            surface.blit(puff, (round((x + sway) * self.d - half), round((y - age * height) * self.d - half)))


class Sparks:
    """Embers leaping up from a fire, winking out as they go."""

    def __init__(self, sources: tuple[tuple[float, float, float], ...], d: int, count: int, seed: int):
        rng = random.Random(seed)
        self.d = d
        self.sparks = [(x + rng.uniform(-0.5, 0.5) * width, y, rng.random(), rng.uniform(0.35, 0.8),
                        rng.uniform(22, 64),
                        rng.uniform(0, TAU)) for x, y, width in sources for _ in range(count)]

    def draw(self, surface: pygame.Surface, t: float) -> None:
        for x, y, offset, rate, height, phase in self.sparks:
            age = (offset + t * rate) % 1.0
            px, py = x + math.sin(age * 7 + phase) * 4 * age, y - height * age * (1.5 - 0.5 * age)
            size = max(1, round(self.d * 0.6 * (1.2 - age)))
            surface.fill(_scaled((255, 176, 80), 1 - age), (px * self.d, py * self.d, size, size),
                         special_flags=pygame.BLEND_RGB_ADD)


def _boxes(areas: tuple[tuple[float, float, float, float], ...], d: int) -> tuple[pygame.Rect, ...]:
    return tuple(pygame.Rect(round(x * d), round(y * d), max(1, round(w * d)), max(1, round(h * d))) for x, y, w,
                 h in areas)


def _inside(scene: Scene, inside: Interior, p: Palette, d: int, cfg: BackdropConfig, seed: int) -> None:
    """Set an interior's lights, vapour, sparks and water moving."""
    for spots, colour, flicker in ((inside.glows, _scaled(inside.glow, 0.26), False),
                                   (inside.lamps, (104, 62, 24), True)):
        if spots:
            rects = [pygame.Rect(round((x - r) * d), round((y - r) * d), max(2, round(2 * r * d)),
                                 max(2, round(2 * r * d)))
                     for x, y, r in spots]
            scene.behind.append(Glimmer(rects, colour, flicker, seed))
    if inside.water:
        scene.behind.append(Ripples(_boxes(inside.water, d), d, _scaled(p.light, 0.4), seed, cfg.glints * 2.5))
    if inside.falls:
        scene.behind.append(Cascade(_boxes(inside.falls, d), d, mix(p.light, (255, 255, 255), 0.6),
                                    cfg.waterfall_speed * d, seed))
    if inside.molten:
        scene.behind.append(Cascade(_boxes(inside.molten, d), d, (255, 244, 190), cfg.waterfall_speed * 0.8 * d, seed))
    if inside.sparks and cfg.sparks > 0:
        scene.before.append(Sparks(inside.sparks, d, cfg.sparks, seed))
    if inside.steam:
        scene.before.append(Steam(inside.steam, d, mix(p.light, (226, 226, 230), 0.8), cfg.steam_rise, seed))


# ----------------------------------------------------------------- the scene
@dataclass
class Scene:
    """A backdrop's layers, the tiles in front, and what moves between them."""

    layers: Layers
    tiles: pygame.Surface | None = None
    behind: list[Part] = field(default_factory=list)          # between the sky and the land
    before: list[Part] = field(default_factory=list)          # between the land and the tiles
    _still: pygame.Surface | None = None

    def draw(self, target: pygame.Surface, t: float) -> None:
        """The scene as it is ``t`` seconds in."""
        target.blit(self.layers.sky, (0, 0))
        for part in self.behind:
            part.draw(target, t)
        if self.layers.land is not None:
            target.blit(self.layers.land, (0, 0))
        for part in self.before:
            part.draw(target, t)
        if self.tiles is not None:
            target.blit(self.tiles, (0, 0))

    def still(self) -> pygame.Surface:
        """The scene without anything moving (kept once made)."""
        if self._still is None:
            self._still = self.layers.still()
            if self.tiles is not None:
                self._still.blit(self.tiles, (0, 0))
        return self._still


def backdrop_scene(theme: str, size: tuple[int, int], seed: int, d: int, cfg: BackdropConfig,
                   backdrop: str = "mountains") -> Scene:
    """A backdrop for a theme with its moving parts (no tiles)."""
    layers = backdrop_layers(theme, *size, seed, d, cfg.volcano_chance, backdrop)
    scene = Scene(layers)
    p = PALETTES[theme]
    wind = 1.0 if seed % 2 else -1.0
    if layers.clouds:
        scene.behind.append(Clouds(layers.clouds, size[0], cfg.cloud_speed * d * wind))
    if layers.crater is not None:
        scene.behind.append(Smoke(layers.crater, d, cfg, wind, p, seed))
    if p.stars:
        scene.behind.append(Twinkles(size, d, p, seed))
        scene.behind.append(ShootingStars(size, d, p, seed, cfg.shooting_star_every))
    if layers.vista is not None:
        if layers.vista.falls:
            scene.before.append(Cascade(layers.vista.falls, d, mix(p.light, (255, 255, 255), 0.6),
                                        cfg.waterfall_speed * d, seed))
        if layers.vista.water:
            scene.before.append(Ripples(layers.vista.water, d, _scaled(p.light, 0.3), seed, cfg.glints))
    if p.kind == "sky":
        silhouette = mix(p.near, (0, 0, 0), 0.75 if p.stars else 0.5)
        scene.before.append(Birds(size, d, cfg, silhouette, seed, bats=p.stars))
    if p.snowfall:
        scene.before.append(Snowfall(size, d, cfg, wind, seed))
    if layers.interior is not None:
        _inside(scene, layers.interior, p, d, cfg, seed)
    if p.kind == "cave":
        lights = [pygame.Rect(round(x - 9 * d), round(y - 9 * d), 18 * d, 18 * d) for x, y in layers.crystals]
        scene.behind.append(Glimmer(lights, _scaled(p.light, 0.3), False, seed))
        scene.before.append(Motes(size, d, cfg.motes, _scaled(p.light, 0.6), 3.0, seed))
    elif p.kind == "hall":
        lights = [r.inflate(8 * d, 8 * d) for r in layers.windows]
        scene.behind.append(Glimmer(lights, _scaled(p.light, 0.16), True, seed))
        scene.before.append(Motes(size, d, cfg.motes, _scaled(shade(p.light, 0.9), 0.5), 0.4, seed))
    return scene


def room_scene(room: Room, d: int, cfg: BackdropConfig) -> Scene:
    """A room's backdrop, its moving parts and its tiles."""
    t = TILE * d
    scene = backdrop_scene(room.theme, (COLUMNS * t, ROWS * t), room_seed(room), d, cfg,
                           backdrop=room.look("backdrop"))
    scene.tiles = paint_tiles(room, d)
    return scene
