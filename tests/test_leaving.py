"""The quit key asks before it leaves the title or a game."""

from __future__ import annotations

from collections.abc import Iterator

import pygame
import pytest

from MeiLee.app import App
from MeiLee.config import load_config
from MeiLee.level import load_rooms
from MeiLee.world import Game

ESC, YES, NO, FIRE, PAUSE = pygame.K_ESCAPE, pygame.K_y, pygame.K_n, pygame.K_SPACE, pygame.K_p


class Stopped(Exception):
    """The keys ran out and the scene was still going."""


@pytest.fixture
def app() -> App:
    return App(load_config(overrides=["audio.enabled=false", "screen.detail=1", "screen.scale=1"]), load_rooms())


def press(app: App, monkeypatch: pytest.MonkeyPatch, *keys: int) -> None:
    """Press one key a frame, then stop."""
    def frames() -> Iterator[list[pygame.event.Event]]:
        for key in keys:
            yield [pygame.event.Event(pygame.KEYDOWN, key=key)]
        raise Stopped
    script = frames()

    def events() -> list[pygame.event.Event]:
        try:
            return next(script)
        except RuntimeError as end:                  # what a generator makes of any exception but its own
            raise Stopped from end
    monkeypatch.setattr(app, "_events", events)


def test_the_title_asks_first(app: App, monkeypatch: pytest.MonkeyPatch) -> None:
    press(app, monkeypatch, ESC, YES)
    assert app._title() is False
    assert not app.asking


@pytest.mark.parametrize("answer", [NO, ESC])
def test_no_or_the_quit_key_again_stays(app: App, monkeypatch: pytest.MonkeyPatch, answer: int) -> None:
    press(app, monkeypatch, ESC, answer, YES, FIRE)
    assert app._title() is True                      # a Y without the question does nothing; fire starts the game


def test_other_keys_do_not_answer(app: App, monkeypatch: pytest.MonkeyPatch) -> None:
    press(app, monkeypatch, ESC, FIRE, PAUSE)
    with pytest.raises(Stopped):
        app._title()
    assert app.asking


def test_a_game_asks_first(app: App, monkeypatch: pytest.MonkeyPatch) -> None:
    press(app, monkeypatch, ESC, YES)
    assert app._play() is None
    assert not app.asking


def test_a_game_goes_on_after_no(app: App, monkeypatch: pytest.MonkeyPatch) -> None:
    press(app, monkeypatch, ESC, NO, YES)
    with pytest.raises(Stopped):
        app._play()
    assert not app.asking


def test_the_game_stands_still_while_it_asks(app: App, monkeypatch: pytest.MonkeyPatch) -> None:
    asked: list[bool] = []
    update = Game.update
    monkeypatch.setattr(Game, "update", lambda self, *a: (asked.append(app.asking), update(self, *a))[1])
    press(app, monkeypatch, *[FIRE] * 5, ESC, *[FIRE] * 10, NO, *[FIRE] * 5)
    with pytest.raises(Stopped):
        app._play()
    assert asked and not any(asked)
