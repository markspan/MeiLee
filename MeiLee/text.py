"""Drawing words in the game's own pixel font."""

from __future__ import annotations

import pygame

from . import font
from .palette import TEXT, Colour


class Text:
    """The game's pixel font at any size, cached per character, colour and size."""

    def __init__(self) -> None:
        self._glyphs: dict[tuple[str, Colour, int], pygame.Surface] = {}

    def _glyph(self, char: str, colour: Colour, px: int) -> pygame.Surface:
        key = (char, colour, px)
        if key not in self._glyphs:
            surface = pygame.Surface((font.GLYPH_WIDTH * px, font.GLYPH_HEIGHT * px), pygame.SRCALPHA)
            for gy, row in enumerate(font.glyph(char)):
                for gx, ink in enumerate(row):
                    if ink:
                        surface.fill(colour, (gx * px, gy * px, px, px))
            self._glyphs[key] = surface
        return self._glyphs[key]

    @staticmethod
    def width(text: str, px: int) -> int:
        return font.text_width(text) * px

    def draw(self, target: pygame.Surface, text: str, x: int, y: int, colour: Colour = TEXT, px: int = 2,
             shadow: bool = False) -> None:
        if shadow:
            self.draw(target, text, x + max(1, px // 2), y + max(1, px // 2), (0, 0, 0), px)
        for i, char in enumerate(text):
            target.blit(self._glyph(char, colour, px), (x + i * font.ADVANCE * px, y))

    def centred(self, target: pygame.Surface, text: str, y: int, colour: Colour = TEXT, px: int = 2,
                shadow: bool = True) -> None:
        self.draw(target, text, (target.get_width() - self.width(text, px)) // 2, y, colour, px, shadow)
