"""Every vista by the name a room's ``backdrop`` setting uses."""

from __future__ import annotations

from .craft import Painter
from .mountain import bamboo, city_wall, great_temple, rice_terraces
from .waterside import lake_pavilion, river, waterfall

VISTAS: dict[str, Painter] = {
    "great-temple": great_temple,
    "bamboo": bamboo,
    "waterfall": waterfall,
    "rice-terraces": rice_terraces,
    "river": river,
    "city-wall": city_wall,
    "lake-pavilion": lake_pavilion,
}
