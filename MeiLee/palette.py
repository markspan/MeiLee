"""Colours: each room theme's :class:`Palette`, and small helpers to mix and shade colours.

Kept apart from :mod:`MeiLee.scenery` so the painters of backdrops, tiles and
props can share them without importing each other.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

Colour = tuple[int, int, int]
Tint = Callable[[Colour], Colour]        # how a colour looks in some light


@dataclass(frozen=True, slots=True)
class Palette:
    """The colours of one theme."""

    kind: str                     # "sky", "cave" or "hall": what the backdrop shows
    top: Colour                   # backdrop gradient, top and bottom
    bottom: Colour
    far: Colour                   # distant scenery
    near: Colour                  # nearer scenery
    stone: Colour
    mortar: Colour
    cap: Colour                   # what grows or settles on exposed tops
    cap_kind: str                 # "grass", "snow", "moss", "frost" or "polish"
    wood: Colour
    ladder: Colour
    ladder_kind: str              # "bamboo", "rope" or "wood"
    light: Colour                 # sun, moon, crystals or window light
    stars: bool = False
    snowfall: bool = False
    rain: bool = False            # a drizzle, with banks of mist on the water


PALETTES = {
    "outdoor": Palette("sky", (92, 138, 206), (252, 210, 172), (138, 134, 178), (84, 98, 118), (148, 144, 152),
                       (86, 82, 96), (98, 168, 76), "grass", (178, 122, 62), (120, 174, 72), "bamboo",
                       (255, 244, 206)),
    "dusk": Palette("sky", (46, 36, 88), (252, 152, 98), (152, 96, 132), (60, 44, 74), (140, 120, 126),
                    (76, 60, 72), (94, 132, 66), "grass", (158, 102, 56), (106, 142, 64), "bamboo",
                    (255, 196, 122)),
    "snow": Palette("sky", (122, 152, 198), (234, 240, 248), (198, 212, 232), (118, 134, 166), (130, 134, 152),
                    (76, 80, 98), (246, 250, 255), "snow", (136, 100, 68), (152, 120, 86), "wood",
                    (255, 255, 242), snowfall=True),
    "cave": Palette("cave", (20, 16, 20), (64, 52, 48), (40, 32, 32), (30, 24, 26), (118, 92, 72),
                    (64, 48, 40), (74, 116, 54), "moss", (150, 104, 60), (202, 170, 118), "rope",
                    (92, 226, 204)),
    "ice": Palette("cave", (14, 28, 50), (66, 112, 146), (40, 72, 104), (26, 48, 74), (158, 196, 220),
                   (90, 122, 154), (232, 246, 255), "frost", (134, 106, 78), (198, 214, 228), "rope",
                   (166, 232, 255)),
    "temple": Palette("hall", (70, 28, 26), (108, 50, 38), (46, 20, 18), (34, 14, 14), (98, 94, 110),
                      (56, 52, 66), (150, 146, 162), "polish", (152, 54, 42), (176, 118, 64), "wood",
                      (255, 206, 136)),
    "night": Palette("sky", (6, 8, 30), (48, 48, 96), (42, 42, 80), (22, 24, 50), (108, 112, 140),
                     (60, 62, 86), (222, 230, 246), "snow", (126, 94, 62), (132, 106, 78), "wood",
                     (242, 238, 212), stars=True),
    "mist": Palette("sky", (98, 110, 128), (188, 194, 198), (140, 150, 162), (92, 104, 112), (126, 126, 130),
                    (78, 80, 88), (102, 120, 90), "grass", (124, 102, 82), (120, 134, 94), "bamboo",
                    (222, 226, 226), rain=True),
}


def mix(a: Colour, b: Colour, t: float) -> Colour:
    return tuple(round(x + (y - x) * t) for x, y in zip(a, b, strict=True))  # type: ignore[return-value]


def shade(c: Colour, f: float) -> Colour:
    return tuple(max(0, min(255, round(v * f))) for v in c)  # type: ignore[return-value]

# the status bar, the map and the editor
HUD_BG = (14, 14, 24)
HUD_LINE = (204, 166, 76)
TEXT = (238, 234, 222)
DIM = (150, 148, 160)
JADE = (82, 206, 150)
RED = (222, 70, 60)
