"""Drawing the game at any level of detail: rooms, figures, text, status line, map.

The world is measured in units: the whole picture is 320 x 200 units and a
tile is 8. ``detail`` is pixels per unit, so detail 4 gives a 1280 x 800
picture. A room's layers come from :mod:`MeiLee.ambience` (clouds, birds and
smoke move between them) and are kept for the last few rooms seen; seals,
gates, flames, blades, crates, barrels, books, treasures, discs, figures and
bursts are drawn every frame on top, and a page of the chronicle over it all
while Mei Lee reads.
"""

from .renderer import SCREEN_H, SCREEN_W, Renderer

__all__ = ["SCREEN_H", "SCREEN_W", "Renderer"]
