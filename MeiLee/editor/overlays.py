"""The gallery of looks, the help, and the questions the editor asks."""

from __future__ import annotations

from functools import partial

import pygame

from ..level import STYLE_KEYS, THEMES
from ..palette import DIM, HUD_LINE, JADE
from .view import View
from .widgets import LINE

HELP = (
    ("PAINTING", (
        ("LEFT DRAG", "Paint with the chosen block"),
        ("RIGHT DRAG", "Erase"),
        ("SHIFT + DRAG", "Fill a rectangle"),
        ("CTRL + CLICK", "Fill a whole area"),
        ("MIDDLE OR ALT + CLICK", "Pick the block under the mouse"),
        ("TAB", "The hand: drag things to another place"),
        ("A MAP CHARACTER", "Choose that block"))),
    ("ROOMS", (
        ("F8", "The look: light, backdrop, bricks, grass"),
        ("F2", "Name the room"),
        ("CTRL + ARROW", "Go to the next room"),
        ("CTRL + SHIFT + ARROW", "Make or link a room that way"))),
    ("THE MAP", (
        ("F5", "Can the game be finished?"),
        ("F9", "Play from where the mouse is"),
        ("CTRL + Z, CTRL + Y", "Undo, redo"),
        ("CTRL + S", "Save"),
        ("F4", "Grid on or off"))),
)


class Overlays(View):
    """What lies over the room for a while: looks to choose from, help, and questions."""

    def looks(self) -> None:
        """Pictures of this very room with every light, backdrop, brick and grass there is."""
        ui, doc, area = self.ui, self.doc, self.editor.canvas_rect
        ui.box(area.inflate(-4, -4))
        room, version = doc.draft.room(), doc.versions.get(doc.key, 0)
        pitch = (area.w - 28) // 8
        size = (pitch - 10, (pitch - 10) * 11 // 20)
        row_height = size[1] + (2 * LINE if size[0] > 100 else LINE) + 10
        x0, y = area.x + 18, area.y + 14

        def heading(words: str, x: int = x0) -> None:
            ui.label(words, x, y, HUD_LINE)

        heading("Light and place")
        ui.button("X", pygame.Rect(area.right - 40, area.y + 10, 26, 24), self.editor.toggle_look, "Close (Esc)")
        y += LINE + 4
        for i, theme in enumerate(THEMES):
            ui.picture(self.stills.preview(room, version, size, theme=theme), pygame.Rect((x0 + i * pitch, y), size),
                       theme, partial(doc.set_theme, theme), theme == room.theme)
        y += row_height + 4
        heading("Backdrop")
        y += LINE + 4
        backdrops = doc.looks("backdrop")
        plain = {"cave": "plain cave", "ice": "plain cave", "temple": "plain hall"}.get(room.theme, backdrops[0])
        for i, look in enumerate(backdrops):
            place = pygame.Rect((x0 + i % 8 * pitch, y + i // 8 * row_height), size)
            ui.picture(self.stills.preview(room, version, size, backdrop=look), place,
                       (look if i else plain).replace("-", " "), partial(doc.set_look, "backdrop", look),
                       look == room.look("backdrop"))
        y += (len(backdrops) + 7) // 8 * row_height + 4
        heading("Bricks")
        heading("What grows on them", x0 + 4 * pitch)
        y += LINE + 4
        for half, key in enumerate(("bricks", "grass")):
            for i, look in enumerate(STYLE_KEYS[key]):
                wall = {"bricks": room.look("bricks"), "grass": room.look("grass"), key: look}
                ui.picture(self.stills.sample(room.theme, size, **wall),
                           pygame.Rect((x0 + (4 * half + i) * pitch, y), size), look,
                           partial(doc.set_look, key, look), look == room.look(key))

    def help(self) -> None:
        ui = self.ui
        lines = sum(len(rows) + 1 for _, rows in HELP)
        box = pygame.Rect(0, 0, 830, lines * 22 + 60).clamp(self.screen.get_rect())
        box.center = (max(box.w // 2, self.editor.canvas_rect.centerx), self.editor.canvas_rect.centery)
        ui.box(box)
        x, y = box.x + 24, box.y + 20
        for heading, rows in HELP:
            ui.label(heading, x, y, HUD_LINE)
            y += 22
            for keys, what in rows:
                ui.label(keys, x + 12, y, JADE)
                ui.label(what, x + 290, y)
                y += 22
            y += 6
        ui.button("Close", pygame.Rect(box.right - 100, box.y + 12, 84, 26), self.editor.toggle_help)

    def typing(self) -> None:
        assert self.editor.typing is not None
        box = pygame.Rect(0, 0, 420, 104)
        box.center = self.editor.canvas_rect.center
        self.ui.box(box)
        self.ui.label("Name of the room", box.x + 20, box.y + 14, HUD_LINE)
        self.ui.label(self.editor.typing + ("_" if int(self.editor.time * 2) % 2 == 0 else ""), box.x + 20, box.y + 42)
        self.ui.label("Enter: done   Esc: leave it", box.x + 20, box.y + 74, DIM)

    def leaving(self) -> None:
        box = pygame.Rect(0, 0, 520, 110)
        box.center = self.editor.canvas_rect.center
        self.ui.box(box)
        self.ui.label("Save your changes?", box.x + 20, box.y + 18, HUD_LINE)
        editor = self.editor
        for i, (words, action) in enumerate((("Save (Y)", editor.save_and_leave), ("Leave (N)", editor.leave_unsaved),
                                             ("Stay (Esc)", editor.stay))):
            self.ui.button(words, pygame.Rect(box.x + 20 + i * 162, box.y + 56, 152, 32), action)
