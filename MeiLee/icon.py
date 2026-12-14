"""The game's icon, drawn by code like everything else: a flying kick before the great jade seal.

:func:`paint_icon` draws it at any size, simpler the smaller it is: the
carved seal at 96 pixels and up, a plain jade disc down to 24, and below that
the disc with the peak alone. :func:`window_icon` is what the game's windows
wear; :func:`ico_file` and :func:`icns_file` make the files that
``packaging/build.py`` gives the Windows and macOS programs.
"""

from __future__ import annotations

import io
import math
import struct
import sys

import pygame

from .ending import paint_seal
from .figures import CHARACTERS
from .level import program_folder
from .palette import mix
from .raster import soft_light

NIGHT, DAWN = (20, 22, 62), (196, 92, 92)          # the sky, top and bottom
RIM, JADE, DEEP = (150, 240, 196), (70, 190, 138), (14, 74, 56)
CARVED_FROM = 96                                    # pixels: from here on the seal shows its carving
KICK_FROM = 24                                      # ... and from here on Mei Lee is in the picture
CORNER = 0.21                                       # radius of the rounded corners, share of the size
MAC_MARGIN = 0.0977                                 # empty border macOS expects round an app's icon
WINDOW_SIZE = 48                                    # pixels: Windows and Linux shrink it as they need
ICO_SIZES = (16, 20, 24, 32, 40, 48, 64, 128, 256)
#: The picture types of an ``.icns`` file and their sizes in pixels.
ICNS_TYPES = ((b"icp4", 16), (b"icp5", 32), (b"ic11", 32), (b"ic12", 64), (b"ic07", 128), (b"ic13", 256),
              (b"ic08", 256), (b"ic14", 512), (b"ic09", 512), (b"ic10", 1024))


def paint_icon(size: int, margin: float = 0.0) -> pygame.Surface:
    """The icon, ``size`` pixels square, with an empty border of ``margin`` (a share of the size) round it."""
    tile = max(8, round(size * (1 - 2 * margin)))
    big = tile if tile >= 256 else tile * 8                          # small ones are painted larger and smoothed
    art = _sky(big)
    if tile >= CARVED_FROM:
        _carved_seal(art, big)
        _kick(art, big, 0.9, 0.56)
    else:
        _plain_seal(art, big, peak=tile < KICK_FROM)
        if tile >= KICK_FROM:
            _kick(art, big, 1.06, 0.53)
    art.blit(_rounded(big), (0, 0), special_flags=pygame.BLEND_RGBA_MIN)
    icon = pygame.Surface((size, size), pygame.SRCALPHA)
    icon.blit(pygame.transform.smoothscale(art, (tile, tile)), ((size - tile) // 2, (size - tile) // 2))
    return icon


def _sky(n: int) -> pygame.Surface:
    surface = pygame.Surface((n, n), pygame.SRCALPHA)
    for y in range(n):
        surface.fill((*mix(NIGHT, DAWN, (y / n) ** 1.5), 255), (0, y, n, 1))
    return surface


def _rounded(n: int) -> pygame.Surface:
    """White where the icon is, clear outside its rounded corners."""
    mask = pygame.Surface((2 * n, 2 * n), pygame.SRCALPHA)
    pygame.draw.rect(mask, (255, 255, 255, 255), mask.get_rect(), border_radius=round(2 * n * CORNER))
    return pygame.transform.smoothscale(mask, (n, n))


def _carved_seal(art: pygame.Surface, n: int) -> None:
    centre, glow = (n * 0.5, n * 0.47), round(n * 1.3)
    light = pygame.transform.smoothscale(soft_light(160, 160, (70, 170, 130)), (glow, glow))
    art.blit(light, (centre[0] - glow / 2, centre[1] - glow / 2), special_flags=pygame.BLEND_RGB_ADD)
    seal = paint_seal(round(n * 0.4))
    art.blit(seal, (centre[0] - seal.get_width() / 2, centre[1] - seal.get_height() / 2))


def _plain_seal(art: pygame.Surface, n: int, peak: bool) -> None:
    c, r = n / 2, n * 0.45
    for colour, share in ((DEEP, 1.0), (RIM, 0.95), (JADE, 0.86)):
        pygame.draw.circle(art, colour, (c, c), r * share)
    if peak:
        pygame.draw.polygon(art, DEEP, [(c - r * 0.62, c + r * 0.4), (c - r * 0.06, c - r * 0.54),
                                        (c + r * 0.62, c + r * 0.4)])
        pygame.draw.circle(art, (220, 255, 236), (c + r * 0.42, c - r * 0.42), r * 0.15)


def _kick(art: pygame.Surface, n: int, width: float, middle: float) -> None:
    """Mei Lee's flying kick, ``width`` wide and ``middle`` down (shares of the size)."""
    figure, _ = CHARACTERS["mei"].render("kick", 1, max(6, math.ceil(n / 50)))
    scale = n * width / figure.get_width()
    figure = pygame.transform.smoothscale(figure, (round(n * width), round(figure.get_height() * scale)))
    art.blit(figure, (n * (1.0 - width) * (1.0 if width > 1 else 0.5), n * middle - figure.get_height() / 2))


# ----------------------------------------------------------------------- use
def window_icon() -> pygame.Surface | None:
    """The icon for the game's windows; None for a built Mac app, whose own sharper icon is in the Dock already."""
    if sys.platform != "darwin":
        return paint_icon(WINDOW_SIZE)
    return paint_icon(256, MAC_MARGIN) if program_folder() is None else None


def dress_window() -> None:
    """Give the window that is about to open the game's icon."""
    icon = window_icon()
    if icon is not None:
        pygame.display.set_icon(icon)


def png(surface: pygame.Surface) -> bytes:
    out = io.BytesIO()
    pygame.image.save(surface, out, "icon.png")
    return out.getvalue()


def ico_file() -> bytes:
    """The icon as a Windows ``.ico`` file, with a drawing for every size."""
    pictures = [png(paint_icon(size)) for size in ICO_SIZES]
    header, at = struct.pack("<HHH", 0, 1, len(pictures)), 6 + 16 * len(pictures)
    for size, data in zip(ICO_SIZES, pictures, strict=True):
        header += struct.pack("<BBBBHHII", size % 256, size % 256, 0, 0, 1, 32, len(data), at)
        at += len(data)
    return header + b"".join(pictures)


def icns_file() -> bytes:
    """The icon as a macOS ``.icns`` file."""
    pictures = {size: png(paint_icon(size, MAC_MARGIN)) for size in {size for _, size in ICNS_TYPES}}
    body = b"".join(kind + struct.pack(">I", 8 + len(pictures[size])) + pictures[size] for kind, size in ICNS_TYPES)
    return b"icns" + struct.pack(">I", 8 + len(body)) + body
