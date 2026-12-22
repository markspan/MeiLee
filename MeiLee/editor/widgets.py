"""The editor's few widgets, drawn afresh every frame: whatever is drawn can be clicked where it was drawn."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import pygame

from ..palette import DIM, HUD_BG, HUD_LINE, TEXT, Colour, shade
from ..text import Text

FACE, EDGE = (38, 38, 58), (74, 74, 100)
LINE = 18                        # height of a line of text (px)

Action = Callable[[], None]


@dataclass(slots=True)
class Widgets:
    """Draws on a screen and remembers what a click there does."""

    screen: pygame.Surface
    text: Text
    mouse: tuple[int, int] = (-1, -1)
    zones: list[tuple[pygame.Rect, Action, str]] = field(default_factory=list)

    def begin(self) -> None:
        self.zones.clear()

    def zone(self, rect: pygame.Rect, action: Action, tip: str = "") -> bool:
        """Make a place clickable; whether the mouse is over it."""
        self.zones.append((rect, action, tip))
        return rect.collidepoint(self.mouse)

    def cover(self, rect: pygame.Rect) -> None:
        """Something lies over this part of the window: nothing under it can be clicked."""
        self.zone(rect, lambda: None)

    def click(self, pos: tuple[int, int]) -> bool:
        """Do what the topmost zone under the mouse does; whether there was one."""
        for rect, action, _ in reversed(self.zones):
            if rect.collidepoint(pos):
                action()
                return True
        return False

    @property
    def tip(self) -> str:
        """What a click would do now, in words."""
        return next((tip for rect, _, tip in reversed(self.zones) if rect.collidepoint(self.mouse)), "")

    # ------------------------------------------------------------------ drawing
    def label(self, words: str, x: int, y: int, colour: Colour = TEXT, px: int = 2) -> None:
        self.text.draw(self.screen, words.upper(), x, y, colour, px)

    def button(self, words: str, rect: pygame.Rect, action: Action, tip: str = "", on: bool = False,
               colour: Colour = TEXT) -> None:
        over = self.zone(rect, action, tip)
        pygame.draw.rect(self.screen, shade(FACE, 1.7) if over else FACE, rect, border_radius=4)
        pygame.draw.rect(self.screen, HUD_LINE if on or over else EDGE, rect, 2 if on else 1, border_radius=4)
        shown = words.upper()
        while shown and self.text.width(shown, 2) > rect.w - 6:
            shown = shown[:-1]
        self.label(shown, rect.centerx - self.text.width(shown, 2) // 2, rect.centery - 7, HUD_LINE if on else colour)

    def picture(self, picture: pygame.Surface | None, rect: pygame.Rect, words: str, action: Action, on: bool,
                tip: str = "") -> None:
        """A picture to choose, with its name under it."""
        over = self.zone(rect.inflate(0, LINE), action, tip)
        if picture is None:
            pygame.draw.rect(self.screen, FACE, rect)
        else:
            self.screen.blit(picture, rect)
        pygame.draw.rect(self.screen, HUD_LINE if on or over else EDGE, rect.inflate(4, 4), 3 if on else 1)
        lines = [words] if self.text.width(words, 2) <= rect.w + 6 else words.split()
        px = 2 if all(self.text.width(line, 2) <= rect.w + 6 for line in lines) else 1
        for i, line in enumerate(lines if px == 2 else [words]):
            self.label(line, rect.centerx - self.text.width(line, px) // 2, rect.bottom + 4 + i * (LINE - 2),
                       HUD_LINE if on else TEXT if over else DIM, px)

    def paragraph(self, words: str, x: int, y: int, width: int, colour: Colour = TEXT) -> int:
        """Wrapped text; the height just below it."""
        line = ""
        for word in words.split():
            if line and self.text.width(f"{line} {word}", 2) > width:
                self.label(line, x, y, colour)
                line, y = word, y + LINE
            else:
                line = f"{line} {word}".strip()
        self.label(line, x, y, colour)
        return y + LINE

    def box(self, rect: pygame.Rect, border: Colour = HUD_LINE) -> None:
        """A panel over the rest of the window."""
        self.cover(rect)
        pygame.draw.rect(self.screen, HUD_BG, rect, border_radius=6)
        pygame.draw.rect(self.screen, border, rect, 2, border_radius=6)
