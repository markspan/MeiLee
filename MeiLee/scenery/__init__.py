"""Scenery: backdrops, tiles and hazards, drawn by code at any level of detail.

``detail`` is pixels per world unit (a tile is 8 units). Each room theme has
a :class:`Palette`; :func:`backdrop_layers` paints the sky, mountains, cave
walls or temple halls behind a room in :class:`Layers` (so clouds and smoke
can move between them, see :mod:`MeiLee.ambience`), :class:`TileArt` draws
the tiles of one theme, :func:`paint_tiles` lays out a room's tiles on a
clear layer, and :func:`render_static` flattens it all into one still
picture. Seals, flames, blades and gates are drawn every frame by the
renderer with the functions in :mod:`MeiLee.scenery.moving`.
"""

from .backdrops import SOFT_SHRINK, VOLCANO_GLOW, Layers, backdrop, backdrop_layers, room_seed
from .moving import BladeArt, draw_flame, draw_seal
from .texture import noise, surface_from
from .tiles import TileArt, draw_cap, paint_tiles, render_static

__all__ = [
    "BladeArt",
    "Layers",
    "SOFT_SHRINK",
    "TileArt",
    "VOLCANO_GLOW",
    "backdrop",
    "backdrop_layers",
    "draw_cap",
    "draw_flame",
    "draw_seal",
    "noise",
    "paint_tiles",
    "render_static",
    "room_seed",
    "surface_from",
]
