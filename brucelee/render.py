"""Turning rooms, text and figures into pygame surfaces.

Rooms are drawn from the tape's own character sets with numpy: every glyph is
converted once to a palette-index array, and a room is assembled from those
tiles. Figures are *original placeholders* (simple jointed mannequins), drawn
procedurally; they stand in until sprite decoding is done and are meant to be
replaced when the graphics are reworked.
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import cache

import numpy as np
import pygame

from . import font
from .assets import ROOM_COLUMNS, ROOM_ROWS, Charset, Room
from .config import Config
from .sprites import PIXEL_STRETCH, SpriteImage

SCREEN_W, SCREEN_H = 320, 200
CELL_W, CELL_H = 8, 16                 # double-height room cells

#: The usual measured C64 palette ("Pepto"), index = C64 colour number.
PALETTE: tuple[tuple[int, int, int], ...] = (
    (0, 0, 0), (255, 255, 255), (136, 57, 50), (103, 182, 189),
    (139, 63, 150), (85, 160, 73), (64, 49, 141), (191, 206, 114),
    (139, 84, 41), (87, 66, 0), (184, 105, 98), (80, 80, 80),
    (120, 120, 120), (148, 224, 137), (120, 105, 196), (159, 159, 159),
)
_PALETTE_ARRAY = np.array(PALETTE, dtype=np.uint8)


@cache
def _glyph_pixels(data: bytes) -> np.ndarray:
    """8x8 array of multicolour bit pairs (0-3), each pixel doubled horizontally."""
    rows = np.frombuffer(data, dtype=np.uint8)[:, None]
    pairs = (rows >> np.array([6, 4, 2, 0], dtype=np.uint8)) & 3
    return np.repeat(pairs, 2, axis=1)


def render_room(room: Room, charset: Charset, colours: tuple[int, int, int]) -> pygame.Surface:
    """Draw a room (320 x 176) with background colours (bg, mc1, mc2)."""
    indices = np.zeros((ROOM_ROWS * CELL_H, ROOM_COLUMNS * CELL_W), dtype=np.uint8)
    for row in range(ROOM_ROWS):
        for col in range(ROOM_COLUMNS):
            cell = room.cell(col, row)
            own = cell.colour_ram & 7
            lookup = np.array([*colours, own], dtype=np.uint8)
            for half, code in enumerate((cell.char, cell.char | 0x80)):
                y = row * CELL_H + half * 8
                indices[y:y + 8, col * CELL_W:(col + 1) * CELL_W] = lookup[_glyph_pixels(charset.glyph(code))]
    rgb = _PALETTE_ARRAY[indices]
    return pygame.surfarray.make_surface(rgb.swapaxes(0, 1))


def draw_text(target: pygame.Surface, text: str, x: int, y: int, colour: int) -> None:
    """Draw ``text`` with the port's own font at (x, y)."""
    rgb = PALETTE[colour]
    for i, char in enumerate(text):
        for gy, row in enumerate(font.glyph(char)):
            for gx, ink in enumerate(row):
                if ink:
                    target.set_at((x + i * font.ADVANCE + gx, y + gy), rgb)


def centred_text(target: pygame.Surface, text: str, y: int, colour: int) -> None:
    draw_text(target, text, (SCREEN_W - font.text_width(text)) // 2, y, colour)


@dataclass(frozen=True, slots=True)
class Pose:
    """What a placeholder figure is doing; drives its limb angles."""

    facing: int = 1           # +1 right, -1 left
    stride: float = 0.0       # 0..1 phase of the run cycle
    airborne: bool = False
    climbing: bool = False
    ducking: bool = False
    striking: str = ""        # "", "punch" or "kick"
    down: bool = False        # knocked down
    bulk: float = 1.0         # width factor (heavier figures are wider)


def draw_figure(target: pygame.Surface, x: float, y: float, height: int, colour: int, pose: Pose) -> None:
    """Draw an original mannequin figure standing on (x, y) (feet centre)."""
    rgb = PALETTE[colour]
    if pose.down:
        pygame.draw.rect(target, rgb, (x - height // 2, y - 6, height, 5))
        pygame.draw.circle(target, rgb, (int(x + pose.facing * height // 2), int(y - 5)), 4)
        return
    h = height * (0.65 if pose.ducking else 1.0)
    hip = (x, y - h * 0.45)
    neck = (x, y - h * 0.82)
    w = max(1, round(2 * pose.bulk))
    pygame.draw.line(target, rgb, hip, neck, w + 1)
    pygame.draw.circle(target, rgb, (int(neck[0]), int(neck[1] - h * 0.08)), max(3, round(h * 0.09)))

    swing = np.sin(pose.stride * 2 * np.pi)
    leg = h * 0.45
    if pose.striking == "kick":
        legs = [(hip[0] + pose.facing * leg, hip[1] - 2), (hip[0] - pose.facing * 3, y)]
    elif pose.climbing:
        legs = [(hip[0] - 3, y - 2 * swing), (hip[0] + 3, y + 2 * swing)]
    elif pose.airborne:
        legs = [(hip[0] - 5, y - 6), (hip[0] + 5, y - 3)]
    else:
        legs = [(hip[0] + 5 * swing, y), (hip[0] - 5 * swing, y)]
    for foot in legs:
        pygame.draw.line(target, rgb, hip, foot, w)

    sx, sy = x, y - h * 0.75
    shoulder = (sx, sy)
    arm = h * 0.35
    f = pose.facing
    if pose.striking == "punch":
        hands = [(sx + f * (arm + 4), sy), (sx + f * 3, sy + 6)]
    elif pose.climbing:
        reach = arm * 0.6
        hands = [(sx - 4, sy - reach * (1 + swing) / 2), (sx + 4, sy - reach * (1 - swing) / 2)]
    else:
        hands = [(sx + 4 * swing * f, sy + arm), (sx - 4 * swing * f, sy + arm)]
    for hand in hands:
        pygame.draw.line(target, rgb, shoulder, hand, w)


def pose_surface(images: tuple[SpriteImage, ...], pose: int, flip: bool = False,
                 layers: int = 2) -> pygame.Surface:
    """A figure from the tape: images ``pose`` (and ``pose + 1``) overlaid, stretched.

    The surface is transparent outside the figure; its bottom edge is the
    sprite's bottom row.
    """
    parts = images[pose:pose + layers]
    width = max(part.width for part in parts) * PIXEL_STRETCH
    surface = pygame.Surface((width, 21), pygame.SRCALPHA)
    for layer in parts:
        rgb = PALETTE[layer.colour]
        for x, y in layer.pixels():
            surface.fill(rgb, (x * PIXEL_STRETCH, y, PIXEL_STRETCH, 1))
    return pygame.transform.flip(surface, True, False) if flip else surface


def background_colours(cfg: Config) -> tuple[int, int, int]:
    c = cfg.colours
    return (c.background, c.multicolour_1, c.multicolour_2)
