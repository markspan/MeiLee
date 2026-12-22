"""The bars above and below the room."""

from __future__ import annotations

import pygame

from ..palette import DIM, HUD_LINE, JADE, RED, TEXT, Colour
from .document import Tone
from .view import TOP_BAR, View
from .widgets import LINE

TONES: dict[Tone, Colour] = {Tone.PLAIN: TEXT, Tone.QUIET: DIM, Tone.GOOD: JADE, Tone.BAD: RED}


class Bars(View):
    """Above the room its name and the buttons, below it what is going on."""

    def top(self) -> None:
        ui, doc = self.ui, self.doc
        x = self.screen.get_width() - 8
        for words, tip, action in reversed((
                ("Undo", "Undo the last change (Ctrl+Z)", doc.undo), ("Redo", "Redo (Ctrl+Y)", doc.redo),
                ("Look", "The look of this room: light, backdrop, bricks, grass (F8)", self.editor.toggle_look),
                ("Check", "Can the game be finished? (F5)", doc.full_check),
                ("Play", "Play this room now. F9 plays from the mouse", self.editor.play),
                ("Save", "Save the map (Ctrl+S)", doc.save), ("Help", "Mouse and keys (F1)", self.editor.toggle_help))):
            w = ui.text.width(words, 2) + 20
            x -= w + 6
            glows = (words == "Save" and doc.dirty) or (words == "Look" and self.editor.choosing_look)
            ui.button(words, pygame.Rect(x, 8, w, 28), action, tip, on=glows)
        name = f"{doc.draft.name}{' *' if doc.dirty else ''}"
        px = 3 if ui.text.width(name, 3) < x - 20 else 2
        ui.zone(pygame.Rect(8, 6, ui.text.width(name, px) + 8, 32), self.editor.start_typing, "Rename this room (F2)")
        ui.label(name, 12, 12, HUD_LINE, px)

    def bottom(self) -> None:
        y = TOP_BAR + self.editor.room_size[1] + 8
        here = [p for p in self.doc.problems if p.startswith(self.doc.key + ":") or f" {self.doc.key}" in p]
        longest = (self.editor.room_size[0] - 20) // 12
        if self.ui.tip:
            self.ui.label(self.ui.tip[:longest], 12, y, HUD_LINE)
        elif here:
            more = f" (and {len(here) - 1} more)" if len(here) > 1 else ""
            self.ui.label((here[0].partition(": ")[2] + more)[:longest], 12, y, RED)
        for i, (words, tone) in enumerate(reversed(self.doc.notes)):
            self.ui.label(words[:longest], 12, y + 4 + (i + 1) * LINE, TONES[tone] if i == 0 else DIM)
