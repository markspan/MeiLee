"""The cast: every character with its proportions, colours, drawing function and moves."""

from __future__ import annotations

from collections.abc import Callable, Sequence
from dataclasses import dataclass

import pygame

from ..poses import Build, Joints, Point, Rig, solve
from ..raster import Canvas, Material
from .crow import CROW_BUILD, CROW_MATERIALS, CROW_MOVES, draw_crow
from .dragon import WARDEN_BODY_MOVES, WARDEN_TURN_MOVES, draw_warden_body
from .golem import GOLEM_BUILD, GOLEM_MATERIALS, GOLEM_MOVES, GOLEM_STATUE, draw_golem, weathered
from .mei_lee import MEI_BUILD, MEI_MATERIALS, MEI_MOVES, PUNTING_MOVES, draw_mei, draw_mei_punting
from .terracotta import ARCHER_BUILD, ARCHER_MATERIALS, ARCHER_MOVES, CHARIOT_MOVES, draw_archer, draw_chariot
from .warden import WARDEN_BUILD, WARDEN_MATERIALS, WARDEN_MOVES, draw_warden

SOLE = 1.6                           # units the soles reach below the feet


class Scaled:
    """A canvas seen through a uniform scale about the feet, so a figure can be drawn bigger."""

    def __init__(self, canvas: Canvas, k: float) -> None:
        self.canvas, self.k, self.detail = canvas, k, canvas.detail

    def _at(self, p: Point) -> Point:
        return p[0] * self.k, p[1] * self.k - (self.k - 1) * SOLE   # the soles stay on the ground

    def capsule(self, a: Point, b: Point, ra: float, rb: float, material: str, layer: int, dim: float = 1.0) -> None:
        self.canvas.capsule(self._at(a), self._at(b), ra * self.k, rb * self.k, material, layer, dim)

    def ellipse(self, centre: Point, rx: float, ry: float, material: str, layer: int, angle: float = 0.0,
                dim: float = 1.0) -> None:
        self.canvas.ellipse(self._at(centre), rx * self.k, ry * self.k, material, layer, angle, dim)

    def polygon(self, points: Sequence[Point], material: str, layer: int, dim: float = 1.0, soft: float = 0.75) -> None:
        self.canvas.polygon([self._at(p) for p in points], material, layer, dim, soft)

    def chain(self, points: Sequence[Point], r0: float, r1: float, material: str, layer: int, dim: float = 1.0) -> None:
        self.canvas.chain([self._at(p) for p in points], r0 * self.k, r1 * self.k, material, layer, dim)

    def pixel(self, point: Point, material: str, tone: int = 0) -> None:
        self.canvas.pixel(self._at(point), material, tone)


def crop(surface: pygame.Surface, anchor: tuple[int, int]) -> tuple[pygame.Surface, tuple[int, int]]:
    """Cut a sprite down to its visible pixels, moving the anchor with it."""
    box = surface.get_bounding_rect()
    if box.w == 0:
        return surface, anchor
    return surface.subsurface(box).copy(), (anchor[0] - box.x, anchor[1] - box.y)


@dataclass(frozen=True, slots=True)
class Character:
    """How one figure is built, coloured, drawn and moved."""

    build: Build
    materials: dict[str, Material]
    draw: Callable[[Canvas, Joints, Rig, Build], None]
    moves: dict[str, tuple[Rig, ...]]
    size: tuple[int, int]            # canvas width, height (units, after scaling)
    feet_row: int                    # canvas row just below the feet
    scale: float = 1.0               # the whole figure drawn this much bigger
    feet_column: int | None = None   # canvas column of the feet; the middle if None

    def render(self, name: str, frame: int, detail: int = 1) -> tuple[pygame.Surface, tuple[int, int]]:
        """The sprite, cropped to the figure, and the pixel of its feet's centre."""
        rigs = self.moves.get(name) or self.moves["stand"]
        rig = rigs[frame % len(rigs)]
        width, height = self.size
        anchor = (width // 2 if self.feet_column is None else self.feet_column, self.feet_row)
        canvas = Canvas(width, height, anchor, self.materials, detail)
        target = canvas if self.scale == 1.0 else Scaled(canvas, self.scale)
        self.draw(target, solve(rig, self.build), rig, self.build)  # type: ignore[arg-type]
        return crop(canvas.to_surface(), (anchor[0] * detail, anchor[1] * detail))


GOLEM_SCALE = 1.45                   # Golems tower over Mei Lee
CHARACTERS = {
    "mei": Character(MEI_BUILD, MEI_MATERIALS, draw_mei, MEI_MOVES, (80, 54), 48),
    "mei_punting": Character(MEI_BUILD, MEI_MATERIALS, draw_mei_punting, PUNTING_MOVES, (100, 86), 64),
    "crow": Character(CROW_BUILD, CROW_MATERIALS, draw_crow, CROW_MOVES, (88, 64), 56),
    "golem": Character(GOLEM_BUILD, GOLEM_MATERIALS, draw_golem, GOLEM_MOVES, (124, 82), 74, GOLEM_SCALE),
    "golem_statue": Character(GOLEM_BUILD, weathered(GOLEM_MATERIALS), draw_golem, {"stand": (GOLEM_STATUE,)},
                              (124, 82), 74, GOLEM_SCALE),
    "chariot": Character(ARCHER_BUILD, ARCHER_MATERIALS, draw_chariot, CHARIOT_MOVES, (90, 60), 50),
    "archer": Character(ARCHER_BUILD, ARCHER_MATERIALS, draw_archer, ARCHER_MOVES, (88, 60), 52),
    "warden_body": Character(WARDEN_BUILD, WARDEN_MATERIALS, draw_warden_body, WARDEN_BODY_MOVES, (128, 100), 90,
                             feet_column=114),
    "warden_turn": Character(WARDEN_BUILD, WARDEN_MATERIALS, draw_warden_body, WARDEN_TURN_MOVES, (232, 100), 90),
    "warden": Character(WARDEN_BUILD, WARDEN_MATERIALS, draw_warden, WARDEN_MOVES, (72, 72), 66),
}


def frame_count(style: str, name: str, cast: dict[str, Character] | None = None) -> int:
    character = (CHARACTERS if cast is None else cast)[style]
    return len(character.moves.get(name) or character.moves["stand"])
