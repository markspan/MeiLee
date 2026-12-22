"""What all painters share: the scale, the font, the figures and the pages."""

from __future__ import annotations

import pygame

from ..ambience import Scene
from ..config import BackdropConfig
from ..figures import FigureDrawer
from ..props import PropArt
from ..scroll import PageCards
from ..text import Text

SHADOW_ALPHA = 90                      # opacity of the shadow under a figure on the ground


class Kit:
    """What every painter needs: the scale, the font, the figures and props, and pages to read."""

    def __init__(self, detail: int, life: BackdropConfig) -> None:
        self.d, self.life = detail, life
        self.text = Text()
        self.figures = FigureDrawer(detail)
        self.icons = FigureDrawer(max(1, detail // 4))
        self.props = PropArt(detail)
        self._shadows: dict[int, pygame.Surface] = {}
        self._pages: PageCards | None = None

    def u(self, value: float) -> int:
        """Units to pixels."""
        return round(value * self.d)

    def px(self, size: float) -> int:
        """Pixel size of a text 'pixel' for a text size in units (1 = the old 5x7 look)."""
        return max(1, round(size * self.d))

    def pages(self) -> PageCards:
        """The chronicle's pages, laid out the first time one is needed."""
        if self._pages is None:
            self._pages = PageCards(self.d)
        return self._pages

    def shadow(self, target: pygame.Surface, x: float, y: float, width_units: float) -> None:
        """A soft dark ellipse on the floor under a figure."""
        width = max(4, self.u(width_units))
        if width not in self._shadows:
            surface = pygame.Surface((width, self.u(3)), pygame.SRCALPHA)
            h = surface.get_height()
            for k in range(4):
                inset = k * width // 10
                pygame.draw.ellipse(surface, (0, 0, 0, SHADOW_ALPHA // 4),
                                    (inset, k * h // 10, width - 2 * inset, h - 2 * (k * h // 10)))
            self._shadows[width] = surface
        shadow = self._shadows[width]
        target.blit(shadow, (round(x - width / 2), round(y - shadow.get_height() / 2)))

    def scene(self, target: pygame.Surface, scene: Scene, time: float) -> None:
        """A scene as it is at ``time``, or still when the backdrops do not move."""
        if self.life.animate:
            scene.draw(target, time)
        else:
            target.blit(scene.still(), (0, 0))


class Painter:
    """Draws one part of the picture, with a shared :class:`Kit`."""

    def __init__(self, kit: Kit) -> None:
        self.kit, self.d, self.text = kit, kit.d, kit.text
        self.figures, self.icons, self.props = kit.figures, kit.icons, kit.props
        self.u, self.px = kit.u, kit.px
