"""The visual level editor: ``python -m MeiLee --edit [ROOM]``.

* :mod:`~MeiLee.editor.catalogue`: every block there is, by group, with what it does and where it may go.
* :mod:`~MeiLee.editor.document`: the map being edited and everything that can be done to it (no pygame).
* :mod:`~MeiLee.editor.pictures`: how blocks and rooms look in the editor.
* :mod:`~MeiLee.editor.window`: the window, the mouse and the keys.
"""

from .document import Document, Draft
from .window import Editor, run_editor

__all__ = ["Document", "Draft", "Editor", "run_editor"]
