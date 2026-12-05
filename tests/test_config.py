from __future__ import annotations

import dataclasses
import tomllib
from pathlib import Path

import pytest

from jade_ascent.config import Config, ConfigError, load_config, to_toml


def test_defaults_round_trip_through_toml(tmp_path: Path) -> None:
    path = tmp_path / "all.toml"
    path.write_text(to_toml(), encoding="utf-8")
    assert load_config(path) == Config()


def test_overrides_are_typed() -> None:
    cfg = load_config(overrides=["player.run_speed=80", "controls.fire=['x']", 'game.start_room="caves"'])
    assert cfg.player.run_speed == 80.0
    assert cfg.controls.fire == ("x",)
    assert cfg.game.start_room == "caves"


@pytest.mark.parametrize("override, message", [
    ("player.nope=1", "player.nope"),
    ("game.lives='five'", "game.lives"),
    ("player", "section.key=value"),
])
def test_bad_settings_name_the_setting(override: str, message: str) -> None:
    with pytest.raises(ConfigError, match=message.replace(".", r"\.")):
        load_config(overrides=[override])


def test_every_field_is_documented() -> None:
    for sec in dataclasses.fields(Config()):
        for f in dataclasses.fields(getattr(Config(), sec.name)):
            assert f.metadata["doc"], f"{sec.name}.{f.name} has no doc"


def test_written_file_is_valid_toml() -> None:
    tomllib.loads(to_toml())
