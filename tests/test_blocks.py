"""Drums, crumbling ledges, ice, icicles and lanterns."""

from __future__ import annotations

import pygame
import pytest
from helpers import FLOOR, STEP, game, room, rooms, run

from MeiLee.config import BlockConfig, load_config
from MeiLee.level import TILE, Marker, Tile, load_rooms, validate
from MeiLee.levelcheck import check
from MeiLee.render import Renderer
from MeiLee.world import Controls, Game, Kind, Mode

BC = BlockConfig()


def stand_at(g: Game, col: float, row: int) -> None:
    b = g.state.player.body
    b.x, b.y, b.vx, b.vy, b.grounded = (col + 0.5) * TILE, float(row * TILE), 0.0, 0.0, True
    b.apex = b.y
    g.state.player.mode = Mode.STAND


def rise(g: Game, controls: Controls, seconds: float = 2.0) -> float:
    """How high Mei Lee's feet get above the floor (tiles)."""
    b, top = g.state.player.body, g.state.player.body.y
    floor = top
    for _ in range(round(seconds / STEP)):
        g.update(controls, STEP)
        top = min(top, b.y)
    return (floor - top) / TILE


# --------------------------------------------------------------------------- the drum
def test_a_drum_throws_her_much_higher_than_a_jump() -> None:
    g = game(room("a", [".....P..................................", "#####ddd" + "#" * 32]))
    hop = rise(game(room("a", [".....P", FLOOR])), Controls(up=True), 0.6)
    g.update(Controls(up=True), STEP)
    assert rise(g, Controls()) > 2.5 * hop > 5
    assert g.state.blows == 0


def test_holding_down_on_a_drum_lands_softly_and_no_fall_onto_it_hurts() -> None:
    g = game(room("a", [".....P..................................", "#####ddd" + "#" * 32]))
    b = g.state.player.body
    b.y, b.grounded, b.apex, g.state.player.mode = 24.0, False, 24.0, Mode.AIR
    assert "drum" in run(g, Controls(), 2.0) and g.state.blows == 0
    run(g, Controls(down=True), 3.0)
    assert g.state.player.body.grounded and "drum" not in run(g, Controls(down=True), 1.0)


def test_the_level_check_knows_what_a_drum_reaches() -> None:
    def seal_in_reach(floor: str) -> bool:
        far = [".....o..", "=========", *["."] * 5, "...........P", floor]
        level = rooms(room("a", far, unlocks="A"))
        return not any(check(level).seals_missed.values())
    assert not seal_in_reach(FLOOR)
    assert seal_in_reach("#######dd" + "#" * 31)


# ----------------------------------------------------------------- crumbling ledges
LEDGE = ["......P.................................", "====----================================", *["."] * 5, FLOOR]


def test_a_ledge_gives_way_a_moment_after_she_steps_on_it_and_comes_back() -> None:
    g = game(room("a", LEDGE))
    s = g.state
    events = run(g, Controls(), BC.crumble_hold - 0.1)
    assert "creak" in events and s.player.body.y == 15 * TILE
    events = run(g, Controls(), 1.0)
    assert "crumble" in events and s.player.body.y == 21 * TILE
    assert g.view.kind(6, 15) is Tile.AIR and g.view.kind(4, 15) is Tile.PLATFORM   # only where she stood
    run(g, Controls(), BC.crumble_back)
    assert g.view.kind(6, 15) is Tile.PLATFORM and not s.blocks.trodden


def test_running_over_a_ledge_is_quick_enough() -> None:
    g = game(room("a", ["P" + "." * 39, "===" + "-" * 12 + "=" * 25, *["."] * 5, FLOOR]))
    run(g, Controls(right=True), 2.0)
    assert g.state.player.body.y == 15 * TILE and g.state.player.body.x > 15 * TILE


def test_foes_fall_through_too() -> None:
    g = game(room("a", ["......c..............................P..", "====----================================",
                        *["."] * 5, FLOOR]), overrides=("enemies.crow_entry=0",))
    run(g, Controls(), 0.1)
    crow = g.state.enemies[0]
    crow.mode, crow.timer = Mode.DOWN, 9.0
    run(g, Controls(), 2.0)
    assert crow.body.y > 15 * TILE


# ------------------------------------------------------------------------- ice
def test_ice_is_slippery() -> None:
    dry, icy = game(room("a", ["..P", FLOOR])), game(room("a", ["..P", "i" * 40]))
    for g in (dry, icy):
        run(g, Controls(right=True), 1.2)
    b = icy.state.player.body
    assert b.x < dry.state.player.body.x                       # slow to get going
    x, still = b.x, dry.state.player.body.x
    run(icy, Controls(), 1.5)
    run(dry, Controls(), 1.5)
    assert b.x > x + 2 * TILE and b.vx == 0                    # and slow to stop
    assert dry.state.player.body.x == pytest.approx(still, abs=2)


# ------------------------------------------------------------------------- icicles
ICE = ["#" * 40, "..........j", "", "", "", "..P", FLOOR]


def test_an_icicle_falls_when_she_comes_under_it_and_grows_back() -> None:
    g = game(room("a", ICE))
    s, ice = g.state, g.state.blocks.icicles[0]
    assert "crack" not in run(g, Controls(), 1.0) and ice.shaking is None
    stand_at(g, 10, 21)
    events = run(g, Controls(), 1.5)
    assert {"crack", "shatter"} <= set(events) and s.blows == 1 and ice.growing > 0
    run(g, Controls(left=True), BC.icicle_back)
    assert ice.growing <= 0 and ice.drop == 0


def test_whoever_runs_on_gets_away_from_an_icicle() -> None:
    g = game(room("a", ICE))
    events = run(g, Controls(right=True), 3.0)
    assert "shatter" in events and g.state.blows == 0


def test_an_icicle_knocks_a_foe_down() -> None:
    g = game(room("a", [*ICE[:-2], "..P.......c", FLOOR]), overrides=("enemies.crow_entry=0",))
    run(g, Controls(), 0.1)
    crow, ice = next(e for e in g.state.enemies if e.kind is Kind.CROW), g.state.blocks.icicles[0]
    crow.mode, crow.timer, crow.body.x, crow.body.vx = Mode.STAGGER, 5.0, ice.x, 0.0
    ice.shaking = 0.0
    run(g, Controls(), 1.0)
    assert crow.mode is Mode.DOWN and ice.growing > 0


# ----------------------------------------------------------------------- everywhere
def test_hanging_things_need_something_to_hang_from() -> None:
    assert any("hangs from nothing" in p for p in validate(rooms(room("a", ["...l", "P", FLOOR]))))
    assert not any("hangs" in p for p in validate(rooms(room("a", ["=====", "...l", "", "", "P", FLOOR]))))


def test_every_new_block_is_used_somewhere() -> None:
    real = load_rooms().values()
    for kind in (Tile.DRUM, Tile.CRUMBLE, Tile.ICE, Marker.ICICLE, Marker.LANTERN):
        assert sum(bool(r.positions(kind)) for r in real) >= (1 if kind is Tile.ICE else 2), kind


def test_no_blade_slides_over_crumbling_ledges() -> None:
    for key, r in load_rooms().items():
        if r.positions(Tile.CRUMBLE) and r.positions(Marker.BLADE):
            g = Game(load_config(), load_rooms(), start=(key, *Game.entry_point(r)))
            for _ in range(1500):
                g.hazards.update_blades(STEP)
                for blade in g.state.blades:
                    assert r.tile(int(blade.x // TILE), int(blade.y // TILE) + 1) is not Tile.CRUMBLE, key


def test_every_stage_of_the_blocks_is_drawn() -> None:
    pygame.init()
    pygame.display.set_mode((1, 1))
    g = game(room("a", ["#" * 40, "..........j...l.........................", "", "", "", "..P.....................",
                        "##dd----" + "i" * 32], theme="ice"), overrides=())
    renderer = Renderer(2)
    frame, pictures = pygame.Surface(renderer.size), set()
    stand_at(g, 5, 21)
    for tick in range(round(8 / STEP)):
        g.update(Controls(right=tick < 30), STEP)
        if tick % 5 == 0:
            renderer.draw_game(frame, g)
            pictures.add(pygame.image.tobytes(frame, "RGB"))
    assert len(pictures) > 60
