"""What the moving parts of a picture have in common."""

from __future__ import annotations

import math
from typing import Protocol

import numpy as np
import pygame

from ..palette import Colour

TAU = math.tau


class Part(Protocol):
    """Something that moves in a backdrop: it draws itself as it is ``t`` seconds in."""

    def draw(self, surface: pygame.Surface, t: float) -> None:
        ...


def scaled(colour: Colour, f: float) -> Colour:
    return tuple(max(0, min(255, round(c * f))) for c in colour)         # type: ignore[return-value]


def soft_spot(width: int, height: int, colour: Colour) -> pygame.Surface:
    """A soft glow for additive blending: ``colour`` in the middle, black at the edges."""
    ys, xs = np.mgrid[0:height, 0:width]
    r2 = ((xs - width / 2) / (width / 2)) ** 2 + ((ys - height / 2) / (height / 2)) ** 2
    rgb = (np.array(colour, np.float32) * np.exp(-r2 * 3.0)[..., None]).astype(np.uint8)
    return pygame.surfarray.make_surface(rgb.swapaxes(0, 1))


def boxes(areas: tuple[tuple[float, float, float, float], ...], d: int) -> tuple[pygame.Rect, ...]:
    return tuple(pygame.Rect(round(x * d), round(y * d), max(1, round(w * d)), max(1, round(h * d))) for x, y, w,
                 h in areas)
