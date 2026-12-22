"""Seals and gates, room changes, hazards, extra lives and the Warden."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run

from MeiLee.config import GameConfig, HazardConfig, ScoreConfig
from MeiLee.level import FIELD_W, TILE, Tile
from MeiLee.world import Controls, Kind, Mode, Phase


def test_collecting_a_rooms_seals_opens_its_gate_group() -> None:
    g = game(room("a", [".....P...o.....A", FLOOR], unlocks="A"))
    events = run(g, Controls(right=True), 0.5)
    assert events.count("seal") == 1 and "gate" in events
    assert g.state.open_groups == {"A"}
    assert g.view.kind(15, 20) is Tile.AIR
    sc = ScoreConfig()
    assert g.state.score == sc.seal + sc.gate


def test_a_group_waits_for_every_room_that_unlocks_it() -> None:
    a = room("a", [".....P...o.....A", FLOOR], unlocks="A", right="b")
    b = room("b", ["........o", FLOOR], unlocks="A", left="a")
    g = game(a, b)
    run(g, Controls(right=True), 0.5)
    assert g.state.open_groups == set()
    assert g.view.kind(15, 20) is Tile.GATE


def test_an_open_gate_in_a_shaft_becomes_ladder() -> None:
    rows = ["..........H"] * 4 + ["..........A"] + ["..........H"] * 3 + [".....P....H..o", FLOOR]
    g = game(room("a", rows, unlocks="A"))
    assert g.view.kind(10, 16) is Tile.GATE
    run(g, Controls(right=True), 1.2)
    assert g.view.kind(10, 16) is Tile.LADDER


def test_running_off_the_right_edge_enters_the_next_room() -> None:
    a = room("a", [".....P", FLOOR], right="b")
    b = room("b", [".", FLOOR], left="a")
    g = game(a, b)
    g.state.player.body.x = FIELD_W - 8
    events = run(g, Controls(right=True), 0.3)
    assert "room" in events and g.state.room == "b"
    assert g.state.player.body.x < 30
    run(g, Controls(left=True), 0.6)
    assert g.state.room == "a"


def test_an_edge_without_an_exit_is_a_wall() -> None:
    g = game(room("a", [".P", FLOOR]))
    run(g, Controls(left=True), 0.5)
    assert g.state.room == "a" and g.state.player.body.left == 0


def test_climbing_through_the_top_into_the_room_above() -> None:
    lower = room("a", ["..........H"] * 20 + [".....P....H", "##########H" + "#" * 29], up="b", down="c")
    upper = room("b", ["....................."] * 15 + ["##########H" + "#" * 29] + ["##########H" + "#" * 29] * 5,
                 down="a")
    below = room("c", ["..........H", FLOOR], up="a")
    g = game(lower, upper, below)
    b = g.state.player.body
    while b.x < 81:
        g.update(Controls(right=True), STEP)
    events = run(g, Controls(up=True), 6.0)
    assert "room" in events and g.state.room == "b"
    assert b.y == 16 * TILE and g.state.player.mode is Mode.STAND


def test_a_flame_vent_waits_for_a_figure_then_burns_half_a_second_later() -> None:
    hz = HazardConfig()
    g = game(room("a", ["..P", "#########v###" + "#" * 27]))
    vent = (9, 21)
    run(g, Controls(), 3.0)
    assert g.hazards.vent_since(vent) is None               # nobody passed: it rests
    assert not g.hazards.vent_burning(vent)
    while g.hazards.vent_since(vent) is None:
        g.update(Controls(right=True), STEP)
    set_off, x = g.state.room_time, g.state.player.body.x
    events = run(g, Controls(right=True), hz.vent_delay - 2 * STEP)
    assert not g.hazards.vent_burning(vent) and "flame" not in events and "hurt" not in events
    events = run(g, Controls(right=True), 3 * STEP)
    assert g.hazards.vent_burning(vent) and events.count("flame") == 1
    assert g.state.player.body.x > x and g.state.room_time - set_off >= hz.vent_delay


def test_a_vent_burns_out_rests_and_burns_whoever_stands_on_it() -> None:
    hz = HazardConfig()
    g = game(room("a", ["........P", "########v####" + "#" * 27]))
    vent = (8, 21)
    events = run(g, Controls(), hz.vent_delay + 0.1)
    assert "hurt" in events and events.count("flame") == 1
    run(g, Controls(), hz.vent_active + hz.vent_rest + 2.0)
    assert g.hazards.vent_since(vent) is None               # knocked off: it burnt out and rests
    assert not g.hazards.vent_burning(vent)
    g.state.player.body.x = 8.5 * TILE
    events = run(g, Controls(), hz.vent_delay + 0.1)
    assert events.count("flame") == 1 and g.hazards.vent_burning(vent)           # ready again for the next figure


def test_a_foe_sets_a_vent_off_too() -> None:
    g = game(room("a", ["P................c.", "#########v###" + "#" * 27]))
    for _ in range(400):
        g.update(Controls(), STEP)
        if g.state.vents_set_off:
            break
    crow = g.state.enemies[0]
    assert crow.kind is Kind.CROW and g.state.vents_set_off
    assert abs(crow.body.x - 9.5 * TILE) < 2 * TILE


def test_blades_slide_between_walls_and_hurt() -> None:
    g = game(room("a", ["#......b......#.....P", FLOOR]))
    blade = g.state.blades[0]
    xs = []
    for _ in range(400):
        g.update(Controls(), STEP)
        xs.append(blade.x)
    assert min(xs) >= TILE and max(xs) <= 14 * TILE
    assert max(xs) - min(xs) > 60
    g = game(room("a", ["....P..b........#", FLOOR]))
    blows = g.state.blows
    run(g, Controls(), 4.0)
    assert g.state.blows == blows + 1


def test_spikes_knock_enemies_down_without_points() -> None:
    g = game(room("a", ["..P.........^.c", FLOOR]), overrides=("enemies.crow_entry=0",))
    g.update(Controls(), STEP)
    crow = g.state.enemies[0]
    crow.body.x = 12 * TILE + 4
    g.update(Controls(), STEP)
    assert crow.mode is Mode.DOWN and g.state.score == 0


def test_points_buy_extra_lives() -> None:
    g = game(room("a", [".....P", FLOOR]))
    lives = g.state.lives
    g.add_score(GameConfig().extra_life_every * 2)
    assert g.state.lives == lives + 2


def warden_room(*overrides: str):
    return game(room("a", ["......P....................W", FLOOR]), overrides=overrides)


def test_the_warden_throws_high_and_low_discs_in_turn() -> None:
    g = warden_room("enemies.warden_acts=['hlh']")
    heights = []
    for _ in range(400):
        g.update(Controls(down=True), STEP)
        heights += [d.high for d in g.state.discs if d.high not in heights[-1:]]
        if len(heights) >= 3:
            break
    assert heights[:3] == [True, False, True]


def test_a_high_disc_passes_over_a_ducking_mei() -> None:
    g = warden_room("enemies.warden_acts=['h']")
    blows = g.state.blows
    events = run(g, Controls(down=True), 5.0)
    assert "throw" in events
    assert g.state.blows == blows


def test_beating_the_warden_wins_the_game() -> None:
    g = warden_room()
    run(g, Controls(), 1.2)
    warden = g.state.enemies[0]
    assert warden.kind is Kind.WARDEN
    for _ in g.cfg.enemies.warden_acts:                       # no blow reaches past the end of an act
        assert warden.mode is not Mode.DEFEATED
        g.foes.damage(warden, warden.hp, 1)
    assert warden.mode is Mode.DEFEATED
    events = run(g, Controls(), GameConfig().victory_delay + 0.1)
    assert "victory" in events and g.state.phase is Phase.VICTORY


def test_the_map_remembers_rooms_visited() -> None:
    a = room("a", [".....P", FLOOR], right="b")
    b = room("b", [".", FLOOR], left="a")
    g = game(a, b)
    assert g.state.visited == {"a"}
    g.state.player.body.x = FIELD_W - 8
    run(g, Controls(right=True), 0.3)
    assert g.state.visited == {"a", "b"}
