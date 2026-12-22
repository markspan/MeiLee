"""The command line, and the player's own map next to the built program."""

from __future__ import annotations

from pathlib import Path

import pytest

import MeiLee.__main__ as program
from MeiLee import app, editor, level
from MeiLee.level import load_rooms, rooms_file


class Started:
    """Stands in for the window: remembers what the program was asked to show."""

    def __init__(self) -> None:
        self.played: list[tuple[str, dict]] = []
        self.edited: list[tuple[Path | None, str | None]] = []
        self.warnings: list[str] = []


@pytest.fixture
def started(monkeypatch: pytest.MonkeyPatch) -> Started:
    seen = Started()

    class FakeApp:
        def __init__(self, cfg, rooms, _screenshots) -> None:
            seen.played.append((cfg.screen.window_title, rooms))

        def run(self) -> None:
            pass

    monkeypatch.setattr(app, "App", FakeApp)
    monkeypatch.setattr(editor, "run_editor", lambda _cfg, path, room: seen.edited.append((path, room)))
    monkeypatch.setattr(program, "warn", lambda _title, text: seen.warnings.append(text))
    return seen


@pytest.fixture
def built(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """As if this were the built program, standing in an empty folder."""
    monkeypatch.setattr(level.files, "program_folder", lambda: tmp_path)
    return tmp_path


def test_from_the_source_the_editor_works_on_the_games_own_rooms(started: Started) -> None:
    assert level.files.program_folder() is None and level.own_rooms_file() is None
    assert program.main(["--edit", "library"]) == 0
    assert started.edited == [(None, "library")]


def test_the_map_stands_next_to_the_program_and_not_inside_a_mac_app() -> None:
    inside = Path("/Games/MeiLee.app/Contents/MacOS/MeiLeeApp")
    assert level.files.folder_around(inside) == Path("/Games")
    assert level.files.folder_around(Path("/Games/MeiLee-windows-x64.exe")) == Path("/Games")


def test_the_built_program_edits_a_copy_next_to_itself(started: Started, built: Path) -> None:
    own = built / "rooms.txt"
    assert program.main(["--edit"]) == 0
    assert started.edited == [(own, None)] and own.read_bytes() == rooms_file().read_bytes()
    own.write_text(own.read_text(encoding="utf-8").replace("Bamboo Grove", "My Grove"), encoding="utf-8")
    assert program.main(["--edit"]) == 0
    assert load_rooms(own)["grove"].name == "My Grove"                # a map already there is left as it is


def test_the_built_program_plays_the_map_next_to_it(started: Started, built: Path) -> None:
    program.main([])
    program.main(["--edit"])
    own = built / "rooms.txt"
    own.write_text(own.read_text(encoding="utf-8").replace("Bamboo Grove", "My Grove"), encoding="utf-8")
    program.main([])
    (title, before), (own_title, after) = started.played
    assert before["grove"].name == "Bamboo Grove" and after["grove"].name == "My Grove"
    assert "your own map" in own_title and "your own map" not in title
    program.main(["--rooms", str(rooms_file())])                      # a map named outright comes first
    assert started.played[-1][1]["grove"].name == "Bamboo Grove"


@pytest.mark.parametrize("text", ["", "not a room file", "[gate]\n|short|\n"])
def test_a_broken_map_is_reported_and_the_games_own_is_played(started: Started, built: Path, text: str) -> None:
    (built / "rooms.txt").write_text(text, encoding="utf-8")
    assert program.main([]) == 0
    assert len(started.warnings) == 1 and "rooms.txt" in started.warnings[0]
    assert set(started.played[0][1]) == set(load_rooms())
    assert (built / "rooms.txt").read_text(encoding="utf-8") == text   # and left for its owner to mend


def test_a_folder_that_cannot_be_written_is_reported(started: Started, built: Path,
                                                     monkeypatch: pytest.MonkeyPatch) -> None:
    def refuse(*_: object) -> None:
        raise PermissionError("access denied")

    monkeypatch.setattr(program.shutil, "copyfile", refuse)
    assert program.main(["--edit"]) == 1
    assert not started.edited and "--rooms" in started.warnings[0]


def test_a_file_the_editor_cannot_read_is_reported_and_left_alone(started: Started, built: Path) -> None:
    own = built / "rooms.txt"
    own.write_text("[gate]\n|short|\n", encoding="utf-8")
    assert program.main(["--edit"]) == 1 and program.main(["--edit", "--rooms", str(built / "none.txt")]) == 1
    assert not started.edited and len(started.warnings) == 2 and "line 2" in started.warnings[0]
    assert own.read_text(encoding="utf-8") == "[gate]\n|short|\n"


def test_a_warning_without_a_screen_does_not_stop_the_game(monkeypatch: pytest.MonkeyPatch) -> None:
    import pygame

    def no_screen(*_: object) -> None:
        raise pygame.error("No message system available")

    monkeypatch.setattr(pygame.display, "message_box", no_screen)
    program.warn("Mei Lee", "Something is wrong with the map.")
