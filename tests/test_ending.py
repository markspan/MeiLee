"""The ending: its cues, the great seal and its shards, the village, and how the app plays it."""

from __future__ import annotations

from types import SimpleNamespace

import numpy as np
import pygame
import pytest
from helpers import FLOOR, game, room

from MeiLee.animation import Pose
from MeiLee.audio import synthesize
from MeiLee.config import EndingConfig, load_config
from MeiLee.ending import Cues, break_seal, paint_seal
from MeiLee.figures import FigureDrawer
from MeiLee.level import Tile, load_rooms
from MeiLee.render import Renderer
from MeiLee.village import VILLAGERS

pygame.init()
CUES = Cues.of(EndingConfig())


@pytest.fixture(scope="module")
def renderer() -> Renderer:
    return Renderer(detail=1)


def picture(renderer: Renderer, time: float) -> np.ndarray:
    frame = pygame.Surface(renderer.size)
    renderer.draw_victory(frame, game(room("a", ["P", FLOOR])), time)
    return pygame.surfarray.array3d(frame).astype(int)


def colourful(pixels: np.ndarray) -> float:
    """How far the colours are from grey, on average."""
    return float((pixels.max(axis=2) - pixels.min(axis=2)).mean())


def test_the_story_happens_in_order() -> None:
    assert 0 < CUES.whole < CUES.village < CUES.sweep < CUES.alive < CUES.evening < CUES.night
    monastery = sum(not r.positions(Tile.WATER) for r in load_rooms().values())
    assert len(CUES.landings) == EndingConfig().shards == monastery         # a shard for every hall
    assert list(CUES.landings) == sorted(CUES.landings) and CUES.landings[-1] == CUES.whole


def test_every_shard_sounds_once_and_every_sound_exists() -> None:
    heard, time, step = [], 0.0, 1 / 50
    while time < CUES.night + 5:
        heard += CUES.sounds(time, time + step)
        time += step
    chimes = [name for name in heard if name.startswith("shard")]
    assert len(chimes) == EndingConfig().shards - 1 and chimes == sorted(chimes)    # rising notes
    assert heard.count("whole") == 1 and heard.count("firework") >= 5
    assert set(heard) <= set(synthesize(22050))


def test_fire_skips_from_stop_to_stop() -> None:
    stops, time = [], 0.0
    while (ahead := CUES.next_stop(time)) is not None:
        stops.append(ahead)
        time = ahead
    assert stops == [CUES.whole, CUES.village, CUES.night]


def test_the_shards_make_up_the_whole_seal() -> None:
    seal = paint_seal(40)
    shards, seams = break_seal(seal, 42, 400.0)
    assert len(shards) == 42 and seams.get_size() == seal.get_size()
    n = seal.get_width()
    mended = pygame.Surface((n, n), pygame.SRCALPHA)
    for shard in shards:
        w, h = shard.sprite.get_size()
        mended.blit(shard.sprite, (round(n / 2 + shard.home[0] - w / 2), round(n / 2 + shard.home[1] - h / 2)))
    solid, again = (pygame.surfarray.array_alpha(s) > 200 for s in (seal, mended))
    assert (solid & ~again).sum() < 0.01 * solid.sum()                              # no gaps left
    middle = shards[-1]
    assert np.hypot(*middle.home) < 12                                              # the last one goes in the middle


def test_any_moment_can_be_drawn_on_its_own(renderer: Renderer) -> None:
    moments = (0.0, 4.0, CUES.whole, CUES.whole + 2, CUES.village, CUES.sweep + 1.5, CUES.alive + 4,
               CUES.evening + 1, CUES.night + 3)
    first = [picture(renderer, t) for t in moments]
    again = [picture(renderer, t) for t in reversed(moments)][::-1]
    for a, b in zip(first, again, strict=True):
        assert (a == b).all()
    assert all((a != b).any() for a, b in zip(first, first[1:], strict=False))


def test_the_light_brings_colour_back_to_the_village(renderer: Renderer) -> None:
    grey, alive = (picture(renderer, t)[:, 40:] for t in (CUES.sweep - 0.1, CUES.alive + 0.4))
    assert colourful(alive) > 1.7 * colourful(grey)
    assert alive.mean() > grey.mean()


def test_the_villagers_draw_in_every_move() -> None:
    drawer = FigureDrawer(1, VILLAGERS)
    for style, character in VILLAGERS.items():
        for name, rigs in character.moves.items():
            for k in range(len(rigs)):
                sprite, _ = drawer.figure(style, Pose(name, k))
                assert sprite.get_height() > 14, (style, name)


def test_fire_takes_the_app_through_the_ending(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SDL_VIDEODRIVER", "dummy")
    from MeiLee.app import App

    rooms = load_rooms()
    app = App(load_config(overrides=["audio.enabled=false", "screen.detail=1", "screen.scale=1.0"]), rooms)
    played, drawn, frames = [], [], 0
    monkeypatch.setattr(app.audio, "play", played.append)
    app.clock = SimpleNamespace(tick=lambda *_: 20)                                 # as fast as it will go
    draw = app.renderer.draw_victory
    monkeypatch.setattr(app.renderer, "draw_victory", lambda f, g, t: (drawn.append(t), draw(f, g, t)))

    def events() -> list[pygame.event.Event]:
        nonlocal frames
        frames += 1
        press = frames % 60 == 0
        return [pygame.event.Event(pygame.KEYDOWN, key=pygame.K_RETURN)] if press else []

    monkeypatch.setattr(app, "_events", events)
    from MeiLee.world import Game
    app._victory(Game(app.cfg, rooms))
    assert frames == 240 and drawn[-1] > CUES.night                                  # three skips, then out
    assert "whole" in played
