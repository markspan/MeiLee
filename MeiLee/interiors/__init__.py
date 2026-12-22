"""Interiors: what stands behind the caves and the monastery's halls, one scene for every inside room.

The inside counterpart of :mod:`MeiLee.vistas`: each painter is registered
under the name a room's ``backdrop`` setting uses, in :data:`CAVES` (for the
cave and ice themes) or :data:`HALLS` (for the temple theme); the names are
in :mod:`MeiLee.level`. A painter gets a :class:`Brush`, which measures in
units (the room is 320 x 176, its floor at :data:`FLOOR`), paints the scene,
pushes it back behind the play area with :meth:`Brush.veil`, and returns an
:class:`Interior`: where lamps flicker, steam rises, sparks fly, water lies
and molten metal pours, for :mod:`MeiLee.ambience` to move.
"""

from .brush import FLOOR, Brush, Interior, Painter
from .caves import (
    crystal_cave,
    frozen_fall,
    hot_springs,
    quarry_works,
    smelter,
    sunken_lake,
)
from .halls import (
    audience_hall,
    founders_shrine,
    great_bell,
    incense_hall,
    moon_windows,
    scroll_library,
    sealed_archive,
    weapon_hall,
)
from .quarters import (
    bath_hall,
    granary,
    kitchen,
    quiet_cells,
    sleeping_quarters,
)

CAVES: dict[str, Painter] = {
    "crystal-cave": crystal_cave,
    "sunken-lake": sunken_lake,
    "hot-springs": hot_springs,
    "quarry-works": quarry_works,
    "smelter": smelter,
    "frozen-fall": frozen_fall,
}
HALLS: dict[str, Painter] = {
    "scroll-library": scroll_library,
    "sealed-archive": sealed_archive,
    "kitchen": kitchen,
    "founders-shrine": founders_shrine,
    "great-bell": great_bell,
    "granary": granary,
    "sleeping-quarters": sleeping_quarters,
    "bath-hall": bath_hall,
    "moon-windows": moon_windows,
    "quiet-cells": quiet_cells,
    "audience-hall": audience_hall,
    "incense-hall": incense_hall,
    "weapon-hall": weapon_hall,
}

__all__ = ["CAVES", "FLOOR", "HALLS", "Brush", "Interior", "Painter"]
