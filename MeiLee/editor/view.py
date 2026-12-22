"""What the parts of the editor's window share: its measures and tabs, and the base of every part."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from .document import Document

if TYPE_CHECKING:
    from .window import Editor

PANEL_W, TOP_BAR, BOTTOM_BAR = 340, 44, 84
PANEL_H = 620                    # the least height the panel needs
ARROW_SIGNS = {"left": "<", "right": ">", "up": "^", "down": "v"}
HAND = "HAND"                    # the tool that moves things, chosen instead of a block


class Tab(Enum):
    """The pages of the side panel."""

    BLOCKS = "Blocks"
    ROOM = "Room"
    WORLD = "World"


class View:
    """Draws one part of the window; what it shows and does belongs to the editor."""

    def __init__(self, editor: Editor) -> None:
        self.editor, self.ui, self.screen, self.tile = editor, editor.ui, editor.screen, editor.tile
        self.stills, self.pictures, self.swatches = editor.stills, editor.pictures, editor.swatches

    @property
    def doc(self) -> Document:
        return self.editor.doc
