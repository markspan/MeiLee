"""Movement on synthetic rooms: running, jumping, platforms, ladders, falls."""

from __future__ import annotations

import pytest
from helpers import FLOOR, STEP, game, room, run

from MeiLee.config import PlayerConfig
from MeiLee.level import TILE
from MeiLee.world import Controls, Mode

GROUND = 21 * TILE


def test_mei_starts_standing_on_the_floor() -> None:
    g = game(room("a", [".....P", FLOOR]))
    b = g.state.player.body
    assert b.y == GROUND and b.grounded
    assert g.state.player.mode is Mode.STAND


def test_running_speed_matches_config() -> None:
    g = game(room("a", [".....P", FLOOR]))
    x0 = g.state.player.body.x
    run(g, Controls(right=True), 1.0)
    assert g.state.player.body.x - x0 == pytest.approx(PlayerConfig().run_speed, rel=0.03)
    assert g.state.player.mode is Mode.RUN


def test_jump_rises_about_three_tiles_and_lands() -> None:
    g = game(room("a", [".....P", FLOOR]))
    b = g.state.player.body
    g.update(Controls(up=True), STEP)
    lowest = b.y
    for _ in range(60):
        g.update(Controls(), STEP)
        lowest = min(lowest, b.y)
    assert 20 < GROUND - lowest < 27
    assert b.y == GROUND and g.state.player.mode is Mode.STAND


def test_running_jump_clears_three_spikes() -> None:
    g = game(room("a", [".....P........^^^", FLOOR]))
    b, lives = g.state.player.body, g.state.lives
    jumped = False
    for _ in range(100):
        up = not jumped and b.right >= 14 * TILE - 6
        jumped |= up
        g.update(Controls(right=True, up=up), STEP)
    assert g.state.lives == lives
    assert b.x > 17 * TILE + b.half_width


def test_walls_stop_mei() -> None:
    g = game(room("a", [".........#", ".........#", ".........#", ".....P...#", FLOOR]))
    run(g, Controls(right=True), 1.0)
    assert g.state.player.body.right == 9 * TILE


def test_platform_carries_from_above_and_lets_through_from_below() -> None:
    g = game(room("a", ["..........=====", "..........P", FLOOR]))
    b = g.state.player.body
    assert b.y == GROUND
    g.update(Controls(up=True), STEP)
    run(g, Controls(), 1.0)
    assert b.y == 19 * TILE and b.grounded


def test_climbing_a_ladder_to_the_top_and_down_again() -> None:
    ladder = ["..........H=========", "..........H", "..........H", "..........H", "..........H",
              ".....P....H", FLOOR]
    g = game(room("a", ladder))
    b = g.state.player.body
    while b.x < 81:
        g.update(Controls(right=True), STEP)
    run(g, Controls(up=True), 3.0)
    assert g.state.player.mode is Mode.STAND
    assert b.y == 15 * TILE and b.x == 84
    run(g, Controls(right=True), 0.4)
    assert b.y == 15 * TILE and b.x > 100
    while b.x > 87:
        g.update(Controls(left=True), STEP)
    run(g, Controls(down=True), 3.0)
    assert b.y == GROUND and g.state.player.mode is Mode.DUCK      # still holding down
    run(g, Controls(), 0.1)
    assert g.state.player.mode is Mode.STAND


def test_stepping_off_a_ladder_onto_a_floor_beside_it() -> None:
    rows = ["..........H"] * 5 + ["..........H=========="] + ["..........H"] * 4 + [".....P....H", FLOOR]
    g = game(room("a", rows))
    b = g.state.player.body
    while b.x < 81:
        g.update(Controls(right=True), STEP)
    level = 15 * TILE
    while b.y > level + 2:
        g.update(Controls(up=True), STEP)
    g.update(Controls(right=True), STEP)
    assert g.state.player.mode is Mode.RUN
    run(g, Controls(right=True), 0.3)
    assert b.y == level and b.x > 90


def test_long_fall_costs_a_life_short_one_does_not() -> None:
    g = game(room("a", ["......P", "#########"] + ["."] * 13 + [FLOOR]))
    lives = g.state.lives
    run(g, Controls(right=True), 0.6)
    run(g, Controls(), 1.5)
    assert g.state.lives == lives - 1
    g = game(room("a", ["......P", "#########", ".", ".", ".", FLOOR]))
    run(g, Controls(right=True), 0.6)
    run(g, Controls(), 1.0)
    assert g.state.lives == lives


def test_pressing_down_at_the_foot_of_a_ladder_keeps_mei_on_the_floor() -> None:
    g = game(room("a", ["..........H"] * 5 + [".....P....H", FLOOR]))
    b = g.state.player.body
    while b.x < 81:
        g.update(Controls(right=True), STEP)
    g.update(Controls(up=True, down=True), STEP)
    assert g.state.player.mode is Mode.CLIMB
    run(g, Controls(down=True), 0.5)
    assert b.y == GROUND


def test_mei_lee_climbs_sideways_across_a_wide_net() -> None:
    from helpers import FLOOR, game, room, run

    from MeiLee.world import Controls, Mode
    rows = ["." * 12 + "%%%%" + "." * 24] * 6 + ["....P.......%%%%" + "." * 24, FLOOR]
    g = game(room("a", rows))
    p = g.state.player
    p.body.x = 12 * 8 + 4
    run(g, Controls(up=True), 0.4)
    assert p.mode is Mode.CLIMB
    x0 = p.body.x
    run(g, Controls(right=True), 0.6)
    assert p.mode is Mode.CLIMB and p.body.x > x0 + 7          # moved at least a column across the net


def test_a_ceiling_over_a_net_column_slides_her_to_the_opening() -> None:
    from helpers import FLOOR, game, room, run

    from MeiLee.world import Controls
    # column 13 has stone above the net; column 14 runs on up to the ledge above
    rows = ["." * 40, "............###=" + "=" * 24, "............#%%%" + "." * 24] + \
           ["............#%%%" + "." * 24] * 5 + ["....P.......#%%%" + "." * 24, FLOOR]
    rows[1] = "............##." + "=" * 25
    rows[2] = "............#%%." + "." * 25
    g = game(room("a", rows))
    p = g.state.player
    p.body.x = 13 * 8 + 4
    y0 = p.body.y
    run(g, Controls(up=True), 3.0)
    assert p.body.x >= 14 * 8 and p.body.y < y0 - 40          # moved over to column 14 and kept climbing
