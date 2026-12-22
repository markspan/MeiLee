"""Where the room file is: in the package, or next to a built program."""

from __future__ import annotations

import sys
from importlib import resources
from pathlib import Path

from .rooms import Room, parse_rooms


def rooms_file() -> Path:
    """Where the game's own rooms are kept (run from the source, the level editor saves here)."""
    return Path(str(resources.files("MeiLee").joinpath("data/rooms.txt")))


def program_folder() -> Path | None:
    """The folder a program built with Nuitka stands in; None when run from the source.

    Such a program unpacks itself into a temporary folder that is gone once it
    stops, so whatever has to stay is kept next to the program instead.
    """
    return folder_around(Path(sys.argv[0]).resolve()) if "__compiled__" in globals() else None


def folder_around(program: Path) -> Path:
    """The folder a player sees ``program`` in: on a Mac the one ``MeiLee.app`` stands in, not a place inside it."""
    bundle = next((parent for parent in program.parents if parent.suffix == ".app"), program)
    return bundle.parent


def own_rooms_file() -> Path | None:
    """The player's own map, ``rooms.txt`` next to the built program (there or not); None from the source."""
    folder = program_folder()
    return folder / "rooms.txt" if folder else None


def load_rooms(path: Path | None = None) -> dict[str, Room]:
    """The game's rooms, from the package data (or another room file)."""
    return parse_rooms((path or rooms_file()).read_text(encoding="utf-8"))
