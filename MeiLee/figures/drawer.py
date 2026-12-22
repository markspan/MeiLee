"""From rig to sprite: figures rendered once, kept, and drawn where they stand."""

from __future__ import annotations

import time

import pygame

from ..animation import Pose
from ..raster import Canvas
from .cast import CHARACTERS, Character, frame_count
from .terracotta import ARCHER_MATERIALS, bolt_shape
from .warden import WARDEN_MATERIALS, fireball

Sprite = tuple[pygame.Surface, tuple[int, int]]


def together(*sprites: Sprite) -> Sprite:
    """One sprite of several with their feet at the same place, the first at the back."""
    left, top = max(a[0] for _, a in sprites), max(a[1] for _, a in sprites)
    size = (left + max(s.get_width() - a[0] for s, a in sprites), top + max(s.get_height() - a[1] for s, a in sprites))
    out = pygame.Surface(size, pygame.SRCALPHA)
    for surface, (ax, ay) in sprites:
        out.blit(surface, (left - ax, top - ay))
    return out, (left, top)


class FigureDrawer:
    """Renders figures on demand and keeps them."""

    def __init__(self, detail: int = 1, cast: dict[str, Character] | None = None) -> None:
        """``cast`` is who can be drawn: the game's characters unless told otherwise."""
        self.detail = detail
        self.cast = CHARACTERS if cast is None else cast
        self._cache: dict[tuple[str, str, int, int, bool], tuple[pygame.Surface, tuple[int, int]]] = {}
        self._pending = [(style, name, k) for style, c in self.cast.items() for name, rigs in c.moves.items()
                         for k in range(len(rigs))]
        self._discs: list[tuple[pygame.Surface, tuple[int, int]]] = []
        self._bolts: list[tuple[pygame.Surface, tuple[int, int]]] = []

    def figure(self, style: str, pose: Pose, flash: bool = False) -> tuple[pygame.Surface, tuple[int, int]]:
        """The sprite for a pose and the pixel of its feet's centre."""
        frame = pose.frame % frame_count(style, pose.name, self.cast)
        key = (style, pose.name, frame, pose.facing, flash)
        if key not in self._cache:
            if flash:
                surface, anchor = self.figure(style, Pose(pose.name, frame, pose.facing))
                surface = surface.copy()
                surface.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
            elif pose.facing < 0:
                surface, anchor = self.figure(style, Pose(pose.name, frame, 1))
                surface = pygame.transform.flip(surface, True, False)
                anchor = (surface.get_width() - anchor[0], anchor[1])
            else:
                surface, anchor = self.cast[style].render(pose.name, frame, self.detail)
            self._cache[key] = (surface, anchor)
        return self._cache[key]

    def blit(self, target: pygame.Surface, style: str, pose: Pose, x: float, y: float, flash: bool = False) -> None:
        surface, (ax, ay) = self.figure(style, pose, flash)
        target.blit(surface, (round(x - ax), round(y - ay)))

    def squeezed(self, target: pygame.Surface, style: str, pose: Pose, x: float, y: float, width: float,
                 flash: bool = False) -> None:
        """Like ``blit``, with the figure only ``width`` (0-1) of its own width: half turned away."""
        surface, (ax, ay) = self.figure(style, pose, flash)
        narrow = pygame.transform.smoothscale(surface, (max(1, round(surface.get_width() * width)),
                                                        surface.get_height()))
        target.blit(narrow, (round(x - ax * width), round(y - ay)))

    def disc(self, spin: int, turn: int = 0) -> tuple[pygame.Surface, tuple[int, int]]:
        """A ball of dragon fire, in four flickering steps, flying to the right or ``turn`` quarters clockwise of it."""
        if not self._discs:
            half = 9 * self.detail                                   # square, so that it turns about the ball
            for quarter in range(4):
                for flicker in (0.0, 0.5, 0.9, 0.4):
                    canvas = Canvas(18, 18, (9, 9), WARDEN_MATERIALS, self.detail)
                    fireball(canvas, (0.0, 0.0), flicker, 0)
                    self._discs.append((pygame.transform.rotate(canvas.to_surface(), -90 * quarter), (half, half)))
        return self._discs[turn % 4 * 4 + spin % 4]

    def bolt(self, left: bool) -> tuple[pygame.Surface, tuple[int, int]]:
        """A crossbow bolt in flight."""
        if not self._bolts:
            canvas = Canvas(12, 4, (6, 2), ARCHER_MATERIALS, self.detail)
            bolt_shape(canvas, 0)
            right = canvas.to_surface()
            self._bolts = [(right, (6 * self.detail, 2 * self.detail)),
                           (pygame.transform.flip(right, True, False), (6 * self.detail, 2 * self.detail))]
        return self._bolts[1 if left else 0]

    def warm(self, budget: float) -> bool:
        """Render waiting sprites for up to ``budget`` seconds; True once all are ready."""
        end = time.perf_counter() + budget
        while self._pending and time.perf_counter() < end:
            style, name, k = self._pending.pop()
            self.figure(style, Pose(name, k, 1))
        return not self._pending
