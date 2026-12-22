"""The picture the ending is played on, and its lights."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace

import pygame

from ..ambience import Scene, backdrop_scene, scaled
from ..config import BackdropConfig
from ..palette import Colour
from ..raster import soft_light
from ..scenery import SOFT_SHRINK

WIDTH, HEIGHT = 320, 200                 # units
JADE_LIGHT, GOLD_LIGHT = (150, 255, 206), (255, 214, 120)


def ease(t: float) -> float:
    """0 to 1 with a soft start and end."""
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


class Stage:
    """The picture and its lights, for whatever is played on it."""

    def __init__(self, detail: int, life: BackdropConfig) -> None:
        self.d, self.life = detail, life
        self.size = (WIDTH * detail, HEIGHT * detail)
        self.layer = pygame.Surface(self.size)
        self._lights: dict[tuple[int, int, Colour], pygame.Surface] = {}

    def u(self, v: float) -> int:
        return round(v * self.d)

    def glow(self, target: pygame.Surface, x: float, y: float, rx: float, ry: float, colour: Colour,
              strength: float = 1.0) -> None:
        """A soft light at (x, y) units, added to what is there; its strength goes in sixteen steps."""
        level = max(0, min(16, round(strength * 16)))
        if not level:
            return
        size = (max(2, 2 * self.u(rx)), max(2, 2 * self.u(ry)))
        key = (*size, scaled(colour, level / 16))
        if key not in self._lights:
            if len(self._lights) > 300:
                self._lights.clear()
            small = soft_light(max(2, size[0] // SOFT_SHRINK), max(2, size[1] // SOFT_SHRINK), key[2])
            self._lights[key] = pygame.transform.smoothscale(small, size)
        target.blit(self._lights[key], (round(x * self.d - size[0] / 2), round(y * self.d - size[1] / 2)),
                    special_flags=pygame.BLEND_RGB_ADD)

    def spark(self, target: pygame.Surface, x: float, y: float, size: int, colour: Colour) -> None:
        """A dot of light at (x, y) units."""
        target.fill(colour, (self.u(x), self.u(y), size, size), special_flags=pygame.BLEND_RGB_ADD)

    def blend(self, frame: pygame.Surface, share: float, draw: Callable[[pygame.Surface], object]) -> None:
        """Draw another picture over the frame, ``share`` opaque."""
        if share <= 0:
            return
        self.layer.set_alpha(None)
        draw(self.layer)
        self.layer.set_alpha(round(255 * min(1.0, share)))
        frame.blit(self.layer, (0, 0))
        self.layer.set_alpha(None)

    def play(self, target: pygame.Surface, scene: Scene, time: float) -> None:
        """A backdrop as it is at ``time``, or still when the backdrops do not move."""
        if self.life.animate:
            scene.draw(target, time)
        else:
            target.blit(scene.still(), (0, 0))

    def scene(self, theme: str, seed: int, backdrop: str = "mountains") -> Scene:
        """A backdrop for the whole picture (calm: no volcano)."""
        return backdrop_scene(theme, self.size, seed, self.d, replace(self.life, volcano_chance=0.0), backdrop)

    @staticmethod
    def lighten(frame: pygame.Surface, share: float) -> None:
        """Wash the picture with white."""
        white = round(255 * max(0.0, min(1.0, share)))
        if white:
            frame.fill((white, white, white), special_flags=pygame.BLEND_RGB_ADD)
