"""The moving backdrops: things move, the playfield never does, and every frame can be drawn again."""

from __future__ import annotations

import dataclasses

import numpy as np
import pygame
import pytest

from MeiLee.ambience import backdrop_scene, room_scene
from MeiLee.config import BackdropConfig
from MeiLee.level import load_rooms
from MeiLee.palette import PALETTES
from MeiLee.render import Renderer

pygame.init()
ROOMS = load_rooms()
CFG = BackdropConfig()


def frame_at(scene, t: float) -> np.ndarray:
    surface = pygame.Surface(scene.layers.sky.get_size())
    scene.draw(surface, t)
    return pygame.surfarray.array3d(surface)


@pytest.mark.parametrize("key", ["gate", "ferry", "caves", "icecave", "archive", "steps", "summit", "falls", "garden"])
def test_backdrops_move_behind_tiles_that_stay_put(key: str) -> None:
    scene = room_scene(ROOMS[key], 2, CFG)
    early, late = frame_at(scene, 1.0), frame_at(scene, 7.5)
    assert (early != late).any(), "nothing moved"
    solid = pygame.surfarray.array_alpha(scene.tiles) == 255
    assert (early[solid] == late[solid]).all(), "something moved in front of the tiles"


def test_a_moment_looks_the_same_every_time_it_is_drawn() -> None:
    scene = room_scene(ROOMS["ferry"], 2, CFG)
    first = frame_at(scene, 4.2)
    frame_at(scene, 19.0)
    assert (frame_at(scene, 4.2) == first).all()


@pytest.mark.parametrize("theme", sorted(PALETTES))
def test_every_theme_animates_for_a_long_time(theme: str) -> None:
    cfg = dataclasses.replace(CFG, volcano_chance=1.0)
    scene = backdrop_scene(theme, (320, 176), 5, 1, cfg)
    surface = pygame.Surface((320, 176))
    for k in range(0, 600, 7):
        scene.draw(surface, k / 3)


def test_volcanoes_follow_their_chance() -> None:
    open_air = [r for r in ROOMS.values() if PALETTES[r.theme].kind == "sky"]
    always = dataclasses.replace(CFG, volcano_chance=1.0)
    never = dataclasses.replace(CFG, volcano_chance=0.0)
    assert all(room_scene(r, 1, always).layers.crater for r in open_air)
    assert not any(room_scene(r, 1, never).layers.crater for r in open_air)


def test_still_backdrops_when_animation_is_off() -> None:
    renderer = Renderer(detail=1, backdrops=dataclasses.replace(CFG, animate=False))
    scene = renderer.room.static(ROOMS["gate"])
    a, b = pygame.Surface((320, 176)), pygame.Surface((320, 176))
    renderer.kit.scene(a, scene, 0.0)
    renderer.kit.scene(b, scene, 9.0)
    assert (pygame.surfarray.array3d(a) == pygame.surfarray.array3d(b)).all()


# ------------------------------------------------------------ close backdrops (vistas)
def test_every_backdrop_a_room_may_name_has_a_painter() -> None:
    from MeiLee.level import BACKDROPS
    from MeiLee.riverside import RIVERSIDE
    from MeiLee.vistas import VISTAS

    assert set(BACKDROPS) == {"mountains", "temple"} | set(VISTAS) | set(RIVERSIDE)


@pytest.mark.parametrize("theme", [t for t, p in PALETTES.items() if p.kind == "sky"])
def test_every_vista_paints_in_every_open_air_theme(theme: str) -> None:
    from MeiLee.scenery import backdrop_layers
    from MeiLee.vistas import VISTAS

    plain = pygame.surfarray.array3d(backdrop_layers(theme, 320, 176, 7, 1).still())
    for name in VISTAS:
        layers = backdrop_layers(theme, 320, 176, 7, 1, backdrop=name)
        assert (pygame.surfarray.array3d(layers.still()) != plain).mean() > 0.2, name   # a real scene in front
        picture = layers.sky.get_rect()
        for rect in (*layers.vista.falls, *layers.vista.water):
            assert picture.contains(rect), (name, rect)


def test_a_waterfall_falls_and_still_water_glints() -> None:
    from MeiLee.ambience import Cascade, Ripples

    scene = room_scene(ROOMS["falls"], 2, CFG)
    assert any(isinstance(part, Cascade) for part in scene.before)
    assert any(isinstance(part, Ripples) for part in scene.before)
