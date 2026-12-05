"""Every tunable value, typed and documented.

The configuration is a tree of frozen dataclasses (:class:`Config` is the
root). Each field is declared with :func:`param`, which records what the value
does, its unit and where the default comes from. ``origin`` says
``"estimate"`` where the original's value has not been measured yet; the
``tools/re`` harness is how such values get measured.

Values are layered: defaults, then a TOML file, then ``section.key=value``
overrides::

    cfg = load_config(Path("my.toml"), overrides=["player.run_speed=80"])
"""

from __future__ import annotations

import dataclasses
import tomllib
import typing
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

PAL_FRAME_RATE = 50


def param(default: Any, doc: str, unit: str = "", origin: str = "") -> Any:
    """Declare a field with its documentation (see the module docstring)."""
    metadata = {"doc": doc, "unit": unit, "origin": origin}
    if isinstance(default, (list, dict)):
        raise TypeError("use tuples for sequence defaults")
    return field(default=default, metadata=metadata)


def section(cls: type) -> Any:
    return field(default_factory=cls, metadata={"doc": (cls.__doc__ or "").splitlines()[0]})


class ConfigError(ValueError):
    """Unknown key, wrong type or impossible value; the message names the setting."""


@dataclass(frozen=True, slots=True)
class TimingConfig:
    """Update rates."""

    logic_hz: int = param(PAL_FRAME_RATE, "Game logic updates per second.", "Hz", "PAL frame rate")
    game_speed: float = param(1.0, "Multiplies the speed of everything.", "x")
    max_frame_time: float = param(0.25, "Longer stalls are skipped, not caught up.", "s")


@dataclass(frozen=True, slots=True)
class ScreenConfig:
    """Picture and window."""

    scale: int = param(3, "Window scale factor.", "x")
    border: int = param(24, "Border around the 320x200 picture.", "px")
    window_title: str = param("Bruce Lee (Python port)", "Window title.")
    use_tape_sprites: bool = param(True, "Draw the player with the tape's own images.")
    playfield_top: int = param(24, "Pixel row where the room starts (text row 3).", "px",
                               "room drawn from $8C78")


@dataclass(frozen=True, slots=True)
class ColourConfig:
    """C64 colour numbers (0-15)."""

    border: int = param(0, "Border colour.", "colour")
    background: int = param(11, "Room background ($D021).", "colour",
                            "value seen in the first room; per-room bands not decoded yet")
    multicolour_1: int = param(1, "Shared multicolour 1 ($D022).", "colour", "first room")
    multicolour_2: int = param(14, "Shared multicolour 2 ($D023).", "colour", "first room")
    status_text: int = param(1, "Status line text.", "colour")
    player: int = param(7, "Player placeholder figure.", "colour")
    ninja: int = param(0, "Ninja placeholder figure.", "colour")
    yamo: int = param(5, "Yamo placeholder figure.", "colour")
    lantern: int = param(7, "Lantern marker.", "colour")


@dataclass(frozen=True, slots=True)
class TerrainConfig:
    """Thresholds of the provisional terrain inference (see terrain.py)."""

    surface_rows: int = param(2, "Glyph rows tested for a walkable top edge.", "rows")
    surface_ink: float = param(0.5, "Minimum ink share of those rows for a surface.", "share")
    open_ink: float = param(0.35, "Maximum ink share of the cell above a surface.", "share")
    min_climb_run: int = param(4, "Minimum vertical run of one glyph to climb.", "half cells")
    solid_bottom: bool = param(True, "Treat the bottom row as floor.")


@dataclass(frozen=True, slots=True)
class PlayerConfig:
    """Player movement and combat."""

    width: int = param(12, "Collision box width.", "px")
    height: int = param(32, "Collision box height.", "px")
    run_speed: float = param(84.0, "Running speed.", "px/s", "measured: 64 px in 38 frames")
    climb_speed: float = param(31.0, "Climbing speed.", "px/s", "measured: Ninja, 0.62 px a frame")
    jump_speed: float = param(96.0, "Upward speed at take-off.", "px/s", "measured: 12 px high hop")
    leap_speed: float = param(60.0, "Forward speed of a leap.", "px/s", "measured: about 48 px per leap")
    gravity: float = param(384.0, "Downward acceleration.", "px/s^2", "measured: fits the 12 px hop")
    max_fall: float = param(200.0, "Terminal falling speed.", "px/s", "estimate")
    fatal_fall: float = param(64.0, "Falls longer than this cost a life.", "px", "estimate")
    attack_time: float = param(0.24, "Length of a punch or kick.", "s", "measured: punch pose held 12 frames")
    attack_reach: int = param(14, "Reach of a punch or kick beyond the body.", "px", "estimate")
    lives: int = param(5, "Lives at the start.", "lives", "estimate")
    start: tuple[int, int] = param((24, 0), "Start position (x px, double row) in room 0.")
    pose_time: float = param(0.06, "Time each running pose is shown.", "s", "measured: 3 frames")


@dataclass(frozen=True, slots=True)
class EnemyConfig:
    """Ninja and Yamo behaviour (faithful in spirit)."""

    ninja_speed: float = param(60.0, "Ninja walking speed.", "px/s", "measured: 1.2 px a frame")
    yamo_speed: float = param(62.0, "Yamo walking speed.", "px/s", "measured: 1.25 px a frame")
    ninja_hits: int = param(1, "Hits needed to knock the Ninja down.", "hits", "estimate")
    yamo_hits: int = param(3, "Hits needed to knock the Yamo down.", "hits", "estimate")
    knockdown_time: float = param(3.0, "Time a knocked-down enemy stays down.", "s", "estimate")
    attack_range: int = param(16, "Distance at which an enemy strikes.", "px", "estimate")
    attack_cooldown: float = param(0.9, "Time between an enemy's strikes.", "s", "estimate")
    ninja_entry: float = param(0.3, "Time after entering a room before the Ninja appears.", "s",
                               "measured in room 0: 16 frames")
    yamo_entry: float = param(8.5, "Time after entering a room before the Yamo appears.", "s",
                              "measured in room 0: 424 frames")
    enter_from_right: bool = param(True, "Enemies enter at the right edge.", "", "measured in room 0")
    first_room: int = param(1, "First room in which enemies appear.", "room", "estimate")


@dataclass(frozen=True, slots=True)
class ScoreConfig:
    """Points."""

    lantern: int = param(125, "Points per lantern.", "points", "estimate")
    knockdown: int = param(250, "Points for knocking an enemy down.", "points", "estimate")


@dataclass(frozen=True, slots=True)
class ControlsConfig:
    """Key bindings (pygame key names)."""

    left: tuple[str, ...] = param(("left", "a"), "Run left.")
    right: tuple[str, ...] = param(("right", "d"), "Run right.")
    up: tuple[str, ...] = param(("up", "w"), "Jump / climb up.")
    down: tuple[str, ...] = param(("down", "s"), "Duck / climb down.")
    fire: tuple[str, ...] = param(("left ctrl", "space"), "Punch (standing) or kick (moving).")
    pause: tuple[str, ...] = param(("p",), "Pause.")
    quit: tuple[str, ...] = param(("escape",), "Quit.")


@dataclass(frozen=True, slots=True)
class Config:
    """Root of the configuration."""

    timing: TimingConfig = section(TimingConfig)
    screen: ScreenConfig = section(ScreenConfig)
    colours: ColourConfig = section(ColourConfig)
    terrain: TerrainConfig = section(TerrainConfig)
    player: PlayerConfig = section(PlayerConfig)
    enemies: EnemyConfig = section(EnemyConfig)
    score: ScoreConfig = section(ScoreConfig)
    controls: ControlsConfig = section(ControlsConfig)


# ------------------------------------------------------------------ layering
def _coerce(value: Any, annotation: Any, name: str) -> Any:
    origin = typing.get_origin(annotation)
    if origin is tuple:
        if not isinstance(value, (list, tuple)):
            raise ConfigError(f"{name}: expected a list")
        args = typing.get_args(annotation)
        item = args[0]
        return tuple(_coerce(v, item, name) for v in value)
    if annotation is float and isinstance(value, int) and not isinstance(value, bool):
        return float(value)
    if annotation in (int, float, str, bool) and type(value) is not annotation:
        raise ConfigError(f"{name}: expected {annotation.__name__}, got {value!r}")
    return value


def _apply(cfg: Any, values: dict[str, Any], prefix: str = "") -> Any:
    hints = typing.get_type_hints(type(cfg))
    names = {f.name for f in dataclasses.fields(cfg)}
    changes = {}
    for key, value in values.items():
        name = f"{prefix}{key}"
        if key not in names:
            raise ConfigError(f"unknown setting {name!r}")
        current = getattr(cfg, key)
        if dataclasses.is_dataclass(current):
            if not isinstance(value, dict):
                raise ConfigError(f"{name}: expected a table")
            changes[key] = _apply(current, value, f"{name}.")
        else:
            changes[key] = _coerce(value, hints[key], name)
    return dataclasses.replace(cfg, **changes)


def _parse_override(text: str) -> dict[str, Any]:
    key, sep, raw = text.partition("=")
    if not sep:
        raise ConfigError(f"override {text!r} must look like section.key=value")
    value = tomllib.loads(f"v = {raw}")["v"] if raw.strip() else ""
    tree: dict[str, Any] = {}
    node = tree
    *parents, leaf = key.strip().split(".")
    for part in parents:
        node = node.setdefault(part, {})
    node[leaf] = value
    return tree


def load_config(path: Path | None = None, overrides: typing.Iterable[str] = ()) -> Config:
    """Defaults, then ``path`` (TOML), then ``overrides``."""
    cfg = Config()
    if path is not None:
        cfg = _apply(cfg, tomllib.loads(Path(path).read_text(encoding="utf-8")))
    for text in overrides:
        try:
            cfg = _apply(cfg, _parse_override(text))
        except tomllib.TOMLDecodeError as exc:
            raise ConfigError(f"override {text!r}: {exc}") from exc
    return cfg


def to_toml(cfg: Config | None = None) -> str:
    """A complete, commented TOML file of ``cfg`` (defaults if omitted)."""
    cfg = cfg or Config()
    lines = ["# Bruce Lee (Python port) configuration. Delete what you don't change.", ""]
    for sec in dataclasses.fields(cfg):
        lines += [f"[{sec.name}]  # {sec.metadata['doc']}"]
        sub = getattr(cfg, sec.name)
        for f in dataclasses.fields(sub):
            meta = f.metadata
            note = meta["doc"] + (f" [{meta['unit']}]" if meta["unit"] else "")
            if meta["origin"]:
                note += f" Origin: {meta['origin']}."
            lines.append(f"# {note}")
            lines.append(f"{f.name} = {_toml_value(getattr(sub, f.name))}")
        lines.append("")
    return "\n".join(lines)


def _toml_value(value: Any) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, str):
        return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'
    if isinstance(value, tuple):
        return "[" + ", ".join(_toml_value(v) for v in value) + "]"
    return repr(value)
