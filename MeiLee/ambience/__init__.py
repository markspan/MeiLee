"""Life in the backdrops: clouds, birds, volcano smoke, snow, stars, motes, water, lamps, steam and sparks.

A room's picture is kept as a :class:`Scene` of layers: the sky, the land in
front of it (mountains and haze, open-air themes only) and the tiles. What
moves is drawn between them every frame: clouds and smoke behind the
mountains; birds, bats, snow, motes and lamplight in front of them but
behind the tiles, so nothing ever covers the playfield.

Everything that moves is a pure function of the time and the room's seed:
a frame can be drawn for any moment without keeping state, and a room always
looks the same at the same moment. Positions are pixels; speeds in the
configuration are world units per second.
"""

from .part import scaled
from .scene import Scene, backdrop_scene, room_scene
from .small import Glimmer
from .water import Cascade, Ripples, Sparks, Steam

__all__ = [
    "Cascade",
    "Glimmer",
    "Ripples",
    "Scene",
    "Sparks",
    "Steam",
    "backdrop_scene",
    "room_scene",
    "scaled",
]
