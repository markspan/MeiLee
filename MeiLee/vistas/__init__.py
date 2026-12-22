"""Vistas: close backdrops painted on a room's land layer, in front of the far mountains.

Each vista is a painter ``(land, palette, rng, detail) -> Vista`` registered
in :data:`VISTAS` under the name a room's ``backdrop`` setting uses
(:data:`MeiLee.level.BACKDROPS`). Painters tint their colours to the theme's
light (dimmer by night, warmer at dusk) so a vista sits behind the play area
instead of competing with it. A :class:`Vista` tells :mod:`MeiLee.ambience`
where water falls or glints, so it can move.
"""

from .catalogue import VISTAS
from .craft import (
    LEAF,
    MOSS,
    THATCH,
    TIMBER,
    WALL,
    Painter,
    Vista,
    draw_eaves,
    draw_line,
    draw_pagoda,
    draw_pine,
    draw_veil,
    draw_willow,
    lay_water,
    tinted,
)

__all__ = [
    "LEAF",
    "MOSS",
    "Painter",
    "THATCH",
    "TIMBER",
    "VISTAS",
    "Vista",
    "WALL",
    "draw_eaves",
    "draw_line",
    "draw_pagoda",
    "draw_pine",
    "tinted",
    "draw_veil",
    "lay_water",
    "draw_willow",
]
