"""The great jade seal, whole and in shards."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
import pygame

from ..palette import shade
from .stage import GOLD_LIGHT


@dataclass(frozen=True, slots=True)
class Shard:
    """One piece of the great seal and the way it flies home."""

    sprite: pygame.Surface
    home: tuple[float, float]        # its centre, pixels from the seal's centre
    start: tuple[float, float]       # where it comes from, pixels from its home
    spin: float                      # degrees it is turned by when it sets out
    swirl: float                     # how far round the seal it curves (radians)


def paint_seal(radius: int) -> pygame.Surface:
    """The great seal of the Jade Peak: a disc of carved jade, a peak over a river in a ring of studs."""
    k = 3                                                             # painted larger, then smoothed
    r = radius * k
    size = 2 * r + 2 * k
    c = size / 2
    big = pygame.Surface((size, size), pygame.SRCALPHA)
    deep, dark, body, pale = (14, 74, 56), (28, 118, 86), (66, 178, 128), (158, 236, 190)
    pygame.draw.circle(big, deep, (c, c), r)
    pygame.draw.circle(big, body, (c, c), r * 0.975)

    def groove(at: float, width: float) -> None:
        pygame.draw.circle(big, pale, (c + r * 0.008, c + r * 0.012), r * at, max(1, round(r * width)))
        pygame.draw.circle(big, dark, (c, c), r * at, max(1, round(r * width)))

    groove(0.95, 0.018)
    groove(0.74, 0.022)
    for i in range(16):                                               # a ring of studs
        a = i * math.tau / 16
        x, y = c + math.cos(a) * r * 0.84, c + math.sin(a) * r * 0.84
        pygame.draw.circle(big, deep, (x + r * 0.008, y + r * 0.012), r * 0.058)
        pygame.draw.circle(big, body, (x, y), r * 0.05)
        pygame.draw.circle(big, pale, (x - r * 0.014, y - r * 0.016), r * 0.022)
    pygame.draw.circle(big, shade(body, 0.86), (c, c), r * 0.7)
    pygame.draw.circle(big, dark, (c + r * 0.3, c - r * 0.34), r * 0.125)                 # the sun beside the peak
    pygame.draw.circle(big, pale, (c + r * 0.29, c - r * 0.35), r * 0.105)
    foot = c + r * 0.2
    for dx, height, half, tone in ((-0.3, 0.42, 0.3, dark), (0.32, 0.34, 0.28, dark), (0.0, 0.72, 0.4, deep)):
        outline = ((dx - half, 0.0), (dx - half * 0.35, 0.52), (dx - half * 0.18, 0.5), (dx, 1.0),
                   (dx + half * 0.28, 0.46), (dx + half * 0.4, 0.5), (dx + half, 0.0))
        pts = [(c + px * r, foot - up * height * r) for px, up in outline]
        pygame.draw.polygon(big, tone, pts)
        pygame.draw.lines(big, pale, False, pts[:4], max(1, round(r * 0.016)))
    for row in range(3):                                              # the river in three carved waves
        down = 0.31 + 0.11 * row
        half = math.sqrt(max(0.0, 0.64 ** 2 - down ** 2))
        wave = [(c + x * r, c + r * down + math.sin(x * 21 + row * 1.6) * r * 0.026)
                for x in np.linspace(-half, half, 60)]
        pygame.draw.lines(big, pale, False, [(x, y + r * 0.012) for x, y in wave], max(1, round(r * 0.024)))
        pygame.draw.lines(big, deep, False, wave, max(1, round(r * 0.026)))
    seal = pygame.transform.smoothscale(big, (size // k, size // k))
    n = seal.get_width()                                              # polished: lit from the upper left, cloudy
    ys, xs = np.mgrid[0:n, 0:n]
    u, v = (xs - n / 2) / radius, (ys - n / 2) / radius
    light = 1.04 - 0.2 * (u + v) / 1.4 + 0.26 * np.exp(-((u + 0.42) ** 2 + (v + 0.5) ** 2) * 9)
    light += 0.05 * np.sin(u * 7 + 3 * np.sin(v * 5)) * np.sin(v * 6 + 2 * np.sin(u * 4))
    rgb = pygame.surfarray.pixels3d(seal)
    rgb[:] = np.clip(rgb * light.T[..., None], 0, 255).astype(np.uint8)
    del rgb
    return seal


def break_seal(seal: pygame.Surface, count: int, reach: float, seed: int = 9) -> tuple[list[Shard], pygame.Surface]:
    """Break the seal into ``count`` shards (in landing order) and light its seams gold, where it is mended."""
    n = seal.get_width()
    radius = n / 2 - 1
    rng = np.random.default_rng(seed)
    ys, xs = np.mgrid[0:n, 0:n].astype(np.float32)
    inside = np.hypot(xs - n / 2, ys - n / 2) <= radius + 1
    angle, dist = rng.uniform(0, math.tau, count), np.sqrt(rng.random(count)) * radius
    sites = np.stack([n / 2 + np.cos(angle) * dist, n / 2 + np.sin(angle) * dist], axis=1)

    def nearest() -> tuple[np.ndarray, np.ndarray]:
        """For every pixel the closest site, and how much further the next one is."""
        away = np.stack([np.hypot(xs - x, ys - y) for x, y in sites])
        closest = np.partition(away, 1, axis=0)
        return away.argmin(axis=0), closest[1] - closest[0]

    for _ in range(2):                                                # even the pieces out a little
        owner, _ = nearest()
        for i in range(count):
            mine = inside & (owner == i)
            if mine.any():
                sites[i] = 0.5 * sites[i] + 0.5 * np.array([xs[mine].mean(), ys[mine].mean()])
    owner, gap = nearest()
    # the rim first, round and round towards the middle; the piece nearest the middle lands last
    far = np.hypot(sites[:, 0] - n / 2, sites[:, 1] - n / 2) / radius
    turn = np.arctan2(sites[:, 1] - n / 2, sites[:, 0] - n / 2)
    order = sorted(range(count), key=lambda i: (-round(far[i] * 2.4), turn[i]))
    order.append(order.pop(order.index(int(far.argmin()))))
    rgb, alpha = pygame.surfarray.array3d(seal), pygame.surfarray.array_alpha(seal)
    edge = np.clip(gap / max(1.0, radius * 0.035), 0, 1)
    shards = []
    for i in order:
        mask = inside & (owner == i)
        x0, x1 = int(xs[mask].min()), int(xs[mask].max()) + 1
        y0, y1 = int(ys[mask].min()), int(ys[mask].max()) + 1
        sprite = pygame.Surface((x1 - x0, y1 - y0), pygame.SRCALPHA)
        part = rgb[x0:x1, y0:y1] * (0.62 + 0.38 * edge.T[x0:x1, y0:y1, None])
        pygame.surfarray.blit_array(sprite, part.astype(np.uint8))
        pixels = pygame.surfarray.pixels_alpha(sprite)
        pixels[:] = np.where(mask.T[x0:x1, y0:y1], alpha[x0:x1, y0:y1], 0)
        del pixels
        a = float(rng.uniform(0, math.tau))
        shards.append(Shard(sprite, ((x0 + x1) / 2 - n / 2, (y0 + y1) / 2 - n / 2),
                            (math.cos(a) * reach, math.sin(a) * reach * 0.75),
                            float(rng.uniform(200, 620) * rng.choice((-1, 1))), float(rng.uniform(0.8, 1.9))))
    glow = np.where(inside, np.clip(1 - gap / max(1.0, radius * 0.03), 0, 1), 0)[..., None]
    seams = pygame.surfarray.make_surface((np.array(GOLD_LIGHT, np.float32) * glow).astype(np.uint8).swapaxes(0, 1))
    return shards, seams
