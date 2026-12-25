"""Figures keep their see-through edges on a Mac too, where a window has an alpha channel."""

from __future__ import annotations

import ast
from pathlib import Path

import numpy as np
import pygame
import pytest

import MeiLee
from MeiLee.app import App
from MeiLee.config import Config, load_config
from MeiLee.editor import Editor
from MeiLee.level import load_rooms
from MeiLee.raster import opaque
from MeiLee.world import Controls, Game

ROOMS = load_rooms()
PlainSurface = pygame.Surface
ARGB = (0xFF0000, 0xFF00, 0xFF, 0xFF000000)


class MacSurface(PlainSurface):
    """What ``pygame.Surface`` gives on a Mac: asked for no format, it has an alpha channel."""

    def __init__(self, size: tuple[int, int], flags: int = 0, depth: int = 32,
                 masks: tuple[int, int, int, int] = ARGB) -> None:
        if flags & pygame.SRCALPHA:
            super().__init__(size, flags)
        else:
            super().__init__(size, flags, depth, masks)


def imitate_a_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(pygame, "Surface", MacSurface)
    monkeypatch.setattr(pygame.display, "set_mode", lambda size: MacSurface(size))
    monkeypatch.setattr(pygame.display, "flip", lambda: None)


def settings(room: str) -> Config:
    return load_config(overrides=[f'game.start_room="{room}"', "audio.enabled=false", "screen.detail=2",
                                  "screen.scale=1"])


def picture(room: str) -> tuple[np.ndarray, np.ndarray]:
    """A moment in a room, as the game draws it and as it arrives in the window."""
    app, game = App(settings(room), ROOMS), Game(settings(room), ROOMS)
    for _ in range(60):
        game.update(Controls(), 1 / 50)
    app.renderer.draw_game(app.frame, game)
    app._present(tick=False)
    return pygame.surfarray.array3d(app.canvas), pygame.surfarray.array3d(app.window)


@pytest.mark.parametrize("room", ["gate", "summit", "bothy", "forge"])
def test_a_room_looks_the_same_on_a_mac(room: str, monkeypatch: pytest.MonkeyPatch) -> None:
    here, _ = picture(room)
    imitate_a_mac(monkeypatch)
    there, window = picture(room)
    assert np.array_equal(here, there)
    assert np.array_equal(there, window)


def test_the_editor_looks_the_same_on_a_mac(monkeypatch: pytest.MonkeyPatch) -> None:
    def screen() -> np.ndarray:
        editor = Editor(load_config(), start="gate", detail=2)
        editor.draw()
        editor._present()
        return pygame.surfarray.array3d(editor.window)
    here = screen()
    imitate_a_mac(monkeypatch)
    assert np.array_equal(here, screen())


def test_the_imitation_shows_the_boxes(monkeypatch: pytest.MonkeyPatch) -> None:
    """Without ``opaque`` the fault is there, so the tests above do test something."""
    imitate_a_mac(monkeypatch)
    app, game = App(settings("gate"), ROOMS), Game(settings("gate"), ROOMS)
    good, bad = opaque(app.renderer.size), pygame.Surface(app.renderer.size)
    app.renderer.draw_game(good, game)
    app.renderer.draw_game(bad, game)
    assert not np.array_equal(pygame.surfarray.array3d(good), pygame.surfarray.array3d(bad))


def test_no_picture_takes_the_windows_format() -> None:
    """Every ``pygame.Surface`` in the package says what it holds: SRCALPHA, or ``opaque``'s own masks."""
    plain = []
    for path in Path(MeiLee.__file__).parent.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if (isinstance(node, ast.Call) and ast.unparse(node.func) == "pygame.Surface"
                    and len(node.args) + len(node.keywords) < 2):
                plain.append(f"{path.name}:{node.lineno}")
    assert not plain
