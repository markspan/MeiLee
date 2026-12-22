"""The short flourishes when something breaks, falls or is found: pure functions of their age."""

from __future__ import annotations

import math
import random
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from .items import BURST_LIFE, Burst
from .palette import Colour, mix, shade
from .props import IRON, PAPER, RED_INK, WOOD, WOOD_DARK
from .text import Text

GRAVITY = 420.0                          # units/s^2, for the flying pieces of a burst
#: How long the star of a denied blow shows (s).
GLANCE_TIME = 0.25
#: How long the bigger star of a telling blow shows (s).
IMPACT_TIME = 0.3


def _pieces(burst: Burst, count: int) -> list[tuple[float, float, float, float]]:
    """Speeds (units/s), spin and size of the flying pieces, the same every frame."""
    rng = random.Random(f"{burst.kind}:{burst.x:.1f}:{burst.y:.1f}")
    return [(rng.uniform(-110, 110), rng.uniform(-170, -50), rng.uniform(-14, 14), rng.uniform(0.7, 1.3))
            for _ in range(count)]


@dataclass(frozen=True, slots=True)
class Debris:
    """What flies about when something breaks."""

    colours: tuple[Colour, Colour]
    length: float                   # of a piece (units)
    width: float
    lift: float = 1.0               # how hard it is thrown up
    fall: float = 0.5               # how fast it comes down


DEBRIS = {
    "splinters": Debris((WOOD, WOOD_DARK), 2.6, 0.9),
    "staves": Debris((shade(WOOD, 0.95), IRON), 4.5, 1.2),
    "charm": Debris((PAPER, RED_INK), 1.8, 1.4, lift=0.5, fall=1 / 6),                  # paper flutters
}


def _debris(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """Pieces of wood or paper, tumbling."""
    x0, y0, what = burst.x * d, burst.y * d, DEBRIS[burst.kind]
    fade = 1 - age / BURST_LIFE
    for k, (vx, vy, spin, size) in enumerate(_pieces(burst, 10)):
        px = x0 + vx * age * d
        py = y0 + (vy * what.lift * age + GRAVITY * age * age * what.fall) * d
        a = spin * age
        hl, hw = what.length * size * d / 2 * fade ** 0.3, what.width * size * d / 2
        ca, sa = math.cos(a), math.sin(a)
        corners = [(px + ca * ex - sa * ey, py + sa * ex + ca * ey)
                   for ex, ey in ((-hl, -hw), (hl, -hw), (hl, hw), (-hl, hw))]
        pygame.draw.polygon(surface, what.colours[k % 2], corners)


def _charm(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """A paper charm spent: scraps, and a ring running out."""
    _debris(surface, burst, age, d, text)
    if age < 0.4:
        pygame.draw.circle(surface, mix(RED_INK, (255, 230, 200), age / 0.4), (burst.x * d, burst.y * d),
                           (4 + 40 * age) * d, max(1, d // 2))


def _leaves(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """Leaves tossed up and tumbling down again."""
    x0, y0 = burst.x * d, burst.y * d
    fade = 1 - age / BURST_LIFE
    greens = ((122, 152, 74), (186, 164, 82), (92, 120, 64), (150, 112, 66))
    for k, (vx, vy, spin, size) in enumerate(_pieces(burst, 12)):
        px, py = x0 + vx * 0.32 * age * d, y0 + (vy * 0.4 * age + GRAVITY * age * age * 0.16) * d
        a, half = spin * age * 0.5, 1.3 * size * d * fade ** 0.4
        along, across = (math.cos(a) * half, math.sin(a) * half), 0.45 * math.cos(spin * age)
        pygame.draw.polygon(surface, greens[k % 4], [
            (px - along[0], py - along[1]), (px + along[1] * across, py - along[0] * across),
            (px + along[0], py + along[1]), (px - along[1] * across, py + along[0] * across)])


def _boom(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """Rings running out over the drum's hide."""
    x0, y0 = burst.x * d, burst.y * d
    for k in range(3):
        share = age / 0.45 - 0.22 * k
        if 0 < share < 1:
            colour = mix((255, 240, 196), (226, 120, 60), share)
            rx, ry = (6 + 26 * share) * d, (1.5 + 6 * share) * d
            pygame.draw.arc(surface, colour, (x0 - rx, y0 - ry, 2 * rx, 2 * ry), 0.15, math.pi - 0.15,
                            max(1, round(1.4 * d * (1 - share))))


def _shards(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """Splinters of ice."""
    x0, y0 = burst.x * d, burst.y * d
    fade = 1 - age / BURST_LIFE
    for k, (vx, vy, spin, size) in enumerate(_pieces(burst, 14)):
        px, py = x0 + vx * 0.6 * age * d, y0 + (vy * 0.6 * age + GRAVITY * age * age / 2) * d
        a, half = spin * age, 1.6 * size * d * fade ** 0.4
        pygame.draw.polygon(surface, (236, 248, 255) if k % 2 else (150, 202, 232), [
            (px + math.cos(a) * half, py + math.sin(a) * half),
            (px + math.cos(a + 2.2) * half * 0.6, py + math.sin(a + 2.2) * half * 0.6),
            (px + math.cos(a + 4.0) * half * 0.6, py + math.sin(a + 4.0) * half * 0.6)])


def _splash(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """A crown of drops."""
    x0, y0 = burst.x * d, burst.y * d
    fade = 1 - age / BURST_LIFE
    for k, (vx, vy, _, size) in enumerate(_pieces(burst, 22)):
        px, py = x0 + vx * 0.45 * age * d, y0 + (vy * 0.8 * age + GRAVITY * age * age / 2) * d
        if py <= y0 + d:
            pygame.draw.circle(surface, (236, 246, 250) if k % 3 else (170, 206, 218), (px, py),
                               max(1.0, 1.1 * size * d * fade))


def _sparkle(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """A treasure taken: short rays."""
    x0, y0 = burst.x * d, burst.y * d
    if age > 0.6:
        return
    k = age / 0.6
    colour = mix((255, 250, 220), (120, 100, 60), k)
    for ray in range(8):
        a = ray * math.pi / 4 + 0.3
        r0, r1 = (2 + 8 * k) * d, (3 + 12 * k) * d
        pygame.draw.line(surface, colour, (x0 + math.cos(a) * r0, y0 + math.sin(a) * r0),
                         (x0 + math.cos(a) * r1, y0 + math.sin(a) * r1), max(1, d // 2))


def _glance(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """A blow turned aside: a short bright star."""
    x0, y0 = burst.x * d, burst.y * d
    if age > GLANCE_TIME:
        return
    k = age / GLANCE_TIME
    colour = mix((255, 255, 240), (255, 176, 60), k)
    pygame.draw.circle(surface, colour, (x0, y0), 3.5 * (1 - k) * d)
    for ray in range(8):
        a = ray * math.pi / 4 + 0.2
        r0, r1 = (2 + 10 * k) * d, (9 if ray % 2 else 6) * (0.6 + k) * d + 2 * d
        if r1 > r0:
            pygame.draw.line(surface, colour, (x0 + math.cos(a) * r0, y0 + math.sin(a) * r0),
                             (x0 + math.cos(a) * r1, y0 + math.sin(a) * r1), max(1, round(d * 0.75)))


def _impact(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """A blow that tells: a big golden star and a ring."""
    k = age / IMPACT_TIME
    if k >= 1:
        return
    x0, y0 = burst.x * d, burst.y * d
    colour = mix((255, 246, 190), (240, 96, 40), k)
    corners = []
    for ray in range(16):
        a, r = ray * math.pi / 8 + 0.2, (15 if ray % 2 else 6) * (0.5 + 0.6 * k) * (1 - 0.7 * k) * d
        corners.append((x0 + math.cos(a) * r, y0 + math.sin(a) * r))
    pygame.draw.polygon(surface, colour, corners)
    pygame.draw.circle(surface, colour, (x0, y0), (6 + 16 * k) * d, max(1, round(d * (1 - k))))


def _embers(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """Fire splashing apart."""
    k = age / 0.5
    if k >= 1:
        return
    x0, y0 = burst.x * d, burst.y * d
    for i, (vx, vy, _, size) in enumerate(_pieces(burst, 12)):
        px, py = x0 + vx * 0.5 * age * d, y0 + (vy * 0.45 * age + GRAVITY * age * age * 0.3) * d
        colour = mix((255, 226, 130) if i % 2 else (255, 150, 50), (130, 30, 20), k)
        pygame.draw.circle(surface, colour, (px, py), max(1.0, 1.6 * size * d * (1 - k)))


def _points(surface: pygame.Surface, burst: Burst, age: float, d: int, text: Text) -> None:
    """What it was worth."""
    x0, y0 = burst.x * d, burst.y * d
    label = f"+{burst.value}"
    px = max(1, d // 2)
    colour = mix((255, 236, 150), (150, 120, 60), age / BURST_LIFE)
    text.draw(surface, label, round(x0 - text.width(label, px) / 2), round(y0 - (4 + 14 * age) * d), colour, px,
              shadow=True)


Painter = Callable[[pygame.Surface, Burst, float, int, Text], None]
PAINTERS: dict[str, Painter] = {
    "splinters": _debris,
    "staves": _debris,
    "charm": _charm,
    "leaves": _leaves,
    "boom": _boom,
    "shards": _shards,
    "splash": _splash,
    "sparkle": _sparkle,
    "glance": _glance,
    "impact": _impact,
    "embers": _embers,
    "points": _points,
}


def draw_burst(surface: pygame.Surface, burst: Burst, now: float, d: int, text: Text) -> None:
    """A burst as it is ``now`` (game time), in pixels at ``d`` per unit; ``text`` draws the points."""
    age = now - burst.born
    if 0 <= age < BURST_LIFE:
        PAINTERS[burst.kind](surface, burst, age, d, text)
