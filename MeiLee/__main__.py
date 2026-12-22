"""Command line: ``python -m MeiLee``, or the built program.

The built program keeps a map of the player's own in ``rooms.txt`` next to
itself: ``--edit`` makes that file, and from then on the game plays it.
"""

from __future__ import annotations

import argparse
import contextlib
import dataclasses
import shutil
import sys
from pathlib import Path

from .config import Config, ConfigError, load_config, to_toml
from .level import LevelError, Room, load_rooms, own_rooms_file, rooms_file, validate


def editable_rooms() -> Path | None:
    """What ``--edit`` opens: the player's own map, begun as a copy of the game's; None for the game's own file."""
    own = own_rooms_file()
    if own is not None and not own.exists():
        shutil.copyfile(rooms_file(), own)
    return own


def read_rooms(path: Path) -> tuple[dict[str, Room], str]:
    """The rooms in a file, or none and what keeps it from being read."""
    try:
        rooms = load_rooms(path)
    except (LevelError, OSError, UnicodeDecodeError) as exc:
        return {}, str(exc)
    return rooms, "" if rooms else "there are no rooms in it"


def own_rooms() -> tuple[dict[str, Room] | None, list[str]]:
    """The player's own map, if there is one fit to play, and what is wrong with it if not."""
    own = own_rooms_file()
    if own is None or not own.exists():
        return None, []
    rooms, unreadable = read_rooms(own)
    problems = [unreadable] if unreadable else validate(rooms)
    return (None, problems) if problems else (rooms, [])


def warn(title: str, text: str) -> None:
    """Say it in a window: a program started with a double click has no console."""
    import pygame
    print(f"{title}\n{text}", file=sys.stderr)
    with contextlib.suppress(pygame.error):            # no screen to show it on: the console has it
        pygame.display.message_box(title, text, "warn")


def arguments() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="meilee", description="The Adventures of Mei Lee, a martial-arts platformer.")
    parser.add_argument("--config", type=Path, help="TOML file with settings to change")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override one setting, e.g. player.run_speed=90")
    parser.add_argument("--scale", type=float, help="window scale (same as --set screen.scale=X; 0 fits the screen)")
    parser.add_argument("--room", help="start in this room (same as --set game.start_room=NAME)")
    parser.add_argument("--edit", nargs="?", const="", metavar="ROOM",
                        help="open the level editor (at ROOM, if given) instead of playing; the built program "
                             "keeps your map in rooms.txt next to itself")
    parser.add_argument("--rooms", type=Path, help="play or edit this room file instead of the game's own")
    parser.add_argument("--screenshots", type=Path, help="F12 saves screenshots here")
    parser.add_argument("--write-config", type=Path, help="write every setting with comments and exit")
    return parser


def edit(cfg: Config, path: Path | None, start: str | None) -> int:
    """Open the level editor on ``path``, or on the map that is the player's to change."""
    from .editor import run_editor  # pygame only when actually editing
    title = "Mei Lee: level editor"
    try:
        path = path or editable_rooms()
    except OSError as exc:
        warn(title, f"Your map cannot be kept next to the program:\n{exc}\n\n"
                    "Move the program to a folder of your own, or use --rooms FILE.")
        return 1
    unreadable = read_rooms(path)[1] if path else ""
    if unreadable:
        warn(title, f"{path} cannot be opened:\n{unreadable}\n\n"
                    "Mend it in a text editor, or move it away to start afresh.")
        return 1
    run_editor(cfg, path, start)
    return 0


def rooms_to_play(cfg: Config, path: Path | None) -> tuple[Config, dict[str, Room]]:
    """The rooms in ``path``, else the player's own map if there is one, else the game's (and the window's title)."""
    if path is not None:
        return cfg, load_rooms(path)
    rooms, wrong = own_rooms()
    if rooms is not None:
        title = f"{cfg.screen.window_title}: your own map"
        return dataclasses.replace(cfg, screen=dataclasses.replace(cfg.screen, window_title=title)), rooms
    if wrong:
        warn("Mei Lee: your own map", "rooms.txt next to the program cannot be played, so this is the game's own "
                                      "map.\n\n" + "\n".join(wrong[:8]))
    return cfg, load_rooms(None)


def main(argv: list[str] | None = None) -> int:
    parser = arguments()
    args = parser.parse_args(argv)
    overrides = list(args.set)
    if args.scale:
        overrides.append(f"screen.scale={args.scale}")
    if args.room:
        overrides.append(f'game.start_room="{args.room}"')
    try:
        cfg = load_config(args.config, overrides)
    except ConfigError as exc:
        parser.error(str(exc))
    if args.write_config:
        args.write_config.write_text(to_toml(cfg), encoding="utf-8")
        return 0
    if args.edit is not None:
        return edit(cfg, args.rooms, args.edit or None)
    cfg, rooms = rooms_to_play(cfg, args.rooms)
    if problems := validate(rooms):
        print("\n".join(problems), file=sys.stderr)
        return 1
    if cfg.game.start_room and cfg.game.start_room not in rooms:
        parser.error(f"unknown room {cfg.game.start_room!r}; rooms: {', '.join(rooms)}")

    from .app import App  # pygame only when actually playing
    App(cfg, rooms, args.screenshots).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
