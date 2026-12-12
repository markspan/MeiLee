"""The scenes behind the caves and the monastery's halls."""

from __future__ import annotations

import pygame
import pytest

from MeiLee.ambience import Cascade, Glimmer, Ripples, Sparks, Steam, room_scene
from MeiLee.config import BackdropConfig
from MeiLee.interiors import CAVES, HALLS
from MeiLee.level import (
    BACKDROPS,
    CAVE_BACKDROPS,
    HALL_BACKDROPS,
    STYLE_KEYS,
    THEMES,
    backdrops_for,
    load_rooms,
)
from MeiLee.palette import PALETTES
from MeiLee.scenery import backdrop_layers

pygame.init()
ROOMS = load_rooms()
CFG = BackdropConfig()
INSIDE = {key: r for key, r in ROOMS.items() if PALETTES[r.theme].kind != "sky"}


def test_every_name_has_a_painter_and_suits_its_themes() -> None:
    assert tuple(CAVES) == CAVE_BACKDROPS and tuple(HALLS) == HALL_BACKDROPS
    assert set(STYLE_KEYS["backdrop"]) == {name for theme in THEMES for name in backdrops_for(theme)}
    for theme in THEMES:
        scenes = {"sky": BACKDROPS[1:], "cave": CAVE_BACKDROPS, "hall": HALL_BACKDROPS}[PALETTES[theme].kind]
        assert backdrops_for(theme) == ("mountains", *scenes)                        # the plain one comes first


@pytest.mark.parametrize("theme", [t for t, p in PALETTES.items() if p.kind != "sky"])
def test_every_scene_paints_in_its_themes(theme: str) -> None:
    plain = pygame.surfarray.array3d(backdrop_layers(theme, 320, 176, 7, 1).still())
    for name in backdrops_for(theme)[1:]:
        layers = backdrop_layers(theme, 320, 176, 7, 1, backdrop=name)
        assert layers.interior is not None, name
        picture = pygame.surfarray.array3d(layers.still())
        assert (picture != plain).mean() > 0.5, name
        again = backdrop_layers(theme, 320, 176, 7, 1, backdrop=name).still()
        assert (pygame.surfarray.array3d(again) == picture).all(), name              # the same room every time
        for x, y, *_ in (*layers.interior.lamps, *layers.interior.steam, *layers.interior.sparks):
            assert 0 <= x <= 320 and 0 <= y <= 128, name                             # in sight, above the floor


def test_every_inside_room_has_a_scene_of_its_own() -> None:
    chosen = [r.look("backdrop") for r in INSIDE.values()]
    assert len(INSIDE) == 19 and len(set(chosen)) == len(chosen)
    for key, r in INSIDE.items():
        assert r.look("backdrop") in backdrops_for(r.theme)[1:], key


def test_scenes_stay_behind_what_matters() -> None:
    """Mei Lee and her foes must stand out: no scene is as bright as the play in front of it."""
    for key, r in INSIDE.items():
        pixels = pygame.surfarray.array3d(backdrop_layers(r.theme, 320, 176, 7, 1, backdrop=r.look("backdrop")).still())
        assert pixels[:, 8:128].mean() < (150 if r.theme == "ice" else 110), key


@pytest.mark.parametrize("key, parts", [("forge", (Sparks, Cascade, Glimmer)), ("kitchen", (Steam, Glimmer)),
                                        ("bathhouse", (Steam, Ripples)), ("grotto", (Cascade, Ripples)),
                                        ("incense", (Steam,)), ("caves", (Glimmer,))])
def test_fires_steam_and_water_move(key: str, parts: tuple[type, ...]) -> None:
    scene = room_scene(ROOMS[key], 1, CFG)
    moving = {type(part) for part in (*scene.behind, *scene.before)}
    assert set(parts) <= moving
    a, b, c = (pygame.Surface((320, 176)) for _ in range(3))
    scene.draw(a, 1.0)
    scene.draw(b, 2.3)
    scene.draw(c, 1.0)
    pixels = [pygame.surfarray.array3d(s) for s in (a, b, c)]
    assert (pixels[0] != pixels[1]).any() and (pixels[0] == pixels[2]).all()
