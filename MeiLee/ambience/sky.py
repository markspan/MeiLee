"""In the sky: clouds, smoke, stars and birds."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

import numpy as np
import pygame

from ..config import BackdropConfig
from ..palette import Colour, Palette, mix
from ..scenery import VOLCANO_GLOW
from .part import TAU, scaled


class Clouds:
    """Clouds drifting with the wind, the bigger (nearer) ones faster, round and round the sky."""

    def __init__(self, clouds: tuple[tuple[pygame.Surface, float, float], ...], width: int, speed: float) -> None:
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
                 seed: int) -> None:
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

    def __init__(self, size: tuple[int, int], d: int, p: Palette, seed: int, count: int = 18) -> None:
        w, h = size
        rng = random.Random(seed)
        self.stars = [(rng.uniform(0, w), rng.uniform(0, 0.6 * h), rng.uniform(0.15, 0.5), rng.uniform(0, TAU))
                      for _ in range(count)]
        self.sprites = [self._cross(max(2, round(3.5 * d * (k + 1) / self.LEVELS)), scaled(p.light, (k + 1) / 5))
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

    def __init__(self, size: tuple[int, int], d: int, p: Palette, seed: int, every: float) -> None:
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
                 bats: bool = False) -> None:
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
