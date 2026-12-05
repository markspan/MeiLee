"""Command line: ``python -m jade_ascent``."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .config import ConfigError, load_config, to_toml
from .level import load_rooms, validate


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="jade-ascent", description="Jade Ascent, a martial-arts platformer.")
    parser.add_argument("--config", type=Path, help="TOML file with settings to change")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override one setting, e.g. player.run_speed=90")
    parser.add_argument("--scale", type=int, help="window scale (same as --set screen.scale=N)")
    parser.add_argument("--room", help="start in this room (same as --set game.start_room=NAME)")
    parser.add_argument("--screenshots", type=Path, help="F12 saves screenshots here")
    parser.add_argument("--write-config", type=Path, help="write every setting with comments and exit")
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
    rooms = load_rooms()
    problems = validate(rooms)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 1
    if cfg.game.start_room and cfg.game.start_room not in rooms:
        parser.error(f"unknown room {cfg.game.start_room!r}; rooms: {', '.join(rooms)}")

    from .app import App  # pygame only when actually playing
    App(cfg, rooms, args.screenshots).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
