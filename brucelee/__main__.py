"""Command line: ``python -m brucelee path/to/BruceLee.tap``."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .assets import decode_assets
from .config import ConfigError, load_config, to_toml
from .image import build_image
from .tape import TapeError, load_tape

TAPE_ENV = "BRUCELEE_TAP"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="brucelee", description=__doc__)
    parser.add_argument("tape", nargs="?", type=Path, default=os.environ.get(TAPE_ENV),
                        help=f"your Bruce Lee .tap image (or set {TAPE_ENV})")
    parser.add_argument("--config", type=Path, help="TOML file with settings to change")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE",
                        help="override one setting, e.g. player.run_speed=80")
    parser.add_argument("--scale", type=int, help="window scale (same as --set screen.scale=N)")
    parser.add_argument("--screenshots", type=Path, help="F12 saves screenshots here")
    parser.add_argument("--write-config", type=Path, help="write every setting with comments and exit")
    args = parser.parse_args(argv)

    overrides = list(args.set) + ([f"screen.scale={args.scale}"] if args.scale else [])
    try:
        cfg = load_config(args.config, overrides)
    except ConfigError as exc:
        parser.error(str(exc))
    if args.write_config:
        args.write_config.write_text(to_toml(cfg), encoding="utf-8")
        return 0
    if args.tape is None:
        parser.error("a tape image is required (the game's data is read from your own copy)")
    try:
        assets = decode_assets(build_image(load_tape(args.tape)))
    except (OSError, TapeError) as exc:
        print(f"cannot read {args.tape}: {exc}", file=sys.stderr)
        return 1

    from .app import App  # pygame only when actually playing
    App(cfg, assets, args.screenshots).run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
