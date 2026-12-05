"""Headless drawing, the map, window fitting and sound synthesis."""

from __future__ import annotations

import numpy as np
import pygame
import pytest

from jade_ascent.app import fit_scale
from jade_ascent.audio import Audio, synthesize
from jade_ascent.config import load_config
from jade_ascent.level import load_rooms
from jade_ascent.render import SCREEN_H, SCREEN_W, Renderer
from jade_ascent.world import Controls, Game

pygame.init()
ROOMS = load_rooms()


def play(room: str, seconds: float = 1.2) -> Game:
    game = Game(load_config(overrides=[f'game.start_room="{room}"', "enemies.crow_entry=0",
                                       "enemies.golem_entry=0"]), ROOMS)
    for _ in range(round(seconds * 50)):
        game.update(Controls(right=True, fire=True), 1 / 50)
    return game


def test_every_room_draws() -> None:
    renderer = Renderer(detail=1)
    frame = pygame.Surface(renderer.size)
    for key in ROOMS:
        renderer.draw_game(frame, play(key, 0.4), paused=False)
    assert frame.get_size() == (SCREEN_W, SCREEN_H)


@pytest.mark.parametrize("room", ["gate", "spring", "archive", "summit"])
def test_rooms_draw_at_full_detail(room: str) -> None:
    renderer = Renderer(detail=4)
    frame = pygame.Surface(renderer.size)
    game = play(room)
    renderer.draw_game(frame, game)
    assert frame.get_size() == (SCREEN_W * 4, SCREEN_H * 4)
    field = pygame.surfarray.array3d(frame)[:, renderer.top:]
    assert len(np.unique(field.reshape(-1, 3), axis=0)) > 200          # painted, not flat


def test_status_line_map_title_and_ending_draw() -> None:
    renderer = Renderer(detail=2)
    frame = pygame.Surface(renderer.size)
    game = play("gate")
    renderer.draw_game(frame, game, show_map=True)
    renderer.draw_game(frame, game, paused=True)
    renderer.draw_title(frame, 3.2, 1234)
    renderer.draw_victory(frame, game, 3.0)


def test_static_rooms_are_kept_for_a_few_rooms_only() -> None:
    renderer = Renderer(detail=1)
    for key in list(ROOMS)[:10]:
        renderer.static(ROOMS[key])
    assert len(renderer._static) <= 6


def test_window_fits_the_screen() -> None:
    scale = fit_scale((1312, 832))
    assert scale > 0
    assert scale < 1 or float(scale).is_integer()


def test_sounds_are_short_and_in_range() -> None:
    sounds = synthesize(22050)
    assert {"jump", "punch", "kick", "seal", "gate", "hurt", "victory"} <= set(sounds)
    for name, samples in sounds.items():
        assert 0 < len(samples) < 22050 * 3, name
        assert np.isfinite(samples).all() and np.abs(samples).max() <= 1.5, name


def test_silent_audio_plays_nothing() -> None:
    audio = Audio(False, 0.5, 22050)
    audio.play("jump")
    assert audio.sounds == {}
