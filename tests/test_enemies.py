"""How Crows, Golems and the Warden move."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run

from MeiLee.level import TILE
from MeiLee.world import Controls, Kind, Mode

# Mei Lee on an upper floor; a ladder at column 20 joins it to the ground.
TWO_FLOORS = ["...P", "####################H###################"] + \
             ["....................H"] * 4 + ["....................H.........c", FLOOR]


def test_a_crow_climbs_a_ladder_to_reach_mei() -> None:
    g = game(room("a", TWO_FLOORS), overrides=("enemies.crow_entry=0",))
    seen_climbing = False
    for _ in range(round(8 / STEP)):
        g.update(Controls(), STEP)
        crow = g.state.enemies[0] if g.state.enemies else None
        seen_climbing |= crow is not None and crow.mode is Mode.CLIMB
        if crow and crow.mode is not Mode.CLIMB and crow.body.y == g.state.player.body.y:
            break
    assert seen_climbing
    assert crow is not None and crow.body.y == g.state.player.body.y
    assert crow.body.half_width == 5.0


def test_a_golem_drops_off_a_ledge_to_reach_mei_lee_below() -> None:
    rows = ["."] * 4 + [".........................g", "....................##########"] + ["."] * 5 + [".P", FLOOR]
    g = game(room("a", rows), overrides=("enemies.golem_entry=0", "enemies.golem_barrel_every=0"))
    run(g, Controls(), 6.0)
    golem = g.state.enemies[0]
    assert golem.kind is Kind.GOLEM
    assert golem.body.y == 21 * TILE                       # down on Mei Lee's floor


def test_enemies_turn_to_face_mei() -> None:
    g = game(room("a", ["c.........P", FLOOR]), overrides=("enemies.crow_entry=0",))
    run(g, Controls(), 0.2)
    assert g.state.enemies[0].body.facing == 1


def test_enemies_appear_after_their_entry_time() -> None:
    g = game(room("a", [".....P.......c..g", FLOOR]), overrides=("enemies.crow_entry=1", "enemies.golem_entry=2"))
    run(g, Controls(down=True), 0.9)
    assert not g.state.enemies
    run(g, Controls(down=True), 0.2)
    assert [e.kind for e in g.state.enemies] == [Kind.CROW]
    run(g, Controls(down=True), 1.0)
    assert {e.kind for e in g.state.enemies} == {Kind.CROW, Kind.GOLEM}


def test_leaving_a_room_sends_its_enemies_away() -> None:
    a = room("a", [".....P.......c", FLOOR], right="b")
    b = room("b", [".", FLOOR], left="a")
    g = game(a, b, overrides=("enemies.crow_entry=0",))
    run(g, Controls(), 0.1)
    assert g.state.enemies
    g.state.player.body.x = 318
    run(g, Controls(right=True), 0.1)
    assert g.state.room == "b" and not g.state.enemies
