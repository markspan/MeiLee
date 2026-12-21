"""Golems: big, and they leap, shake the ground and roll barrels at Mei Lee."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run, tap

from MeiLee.figures import CHARACTERS
from MeiLee.level import TILE, rooms_file, validate
from MeiLee.world import SIZES, Controls, Kind, Mode

GOLEM_NOW = ("enemies.golem_statues=false",)
NO_BARRELS = ("enemies.golem_barrel_every=0",)


def golem_of(g):
    run(g, Controls(), 0.05)
    return next(e for e in g.state.enemies if e.kind is Kind.GOLEM)


def test_golems_tower_over_mei_lee() -> None:
    assert SIZES[Kind.GOLEM][1] >= 1.4 * 30
    golem, _ = CHARACTERS["golem"].render("stand", 0, 1)
    mei, _ = CHARACTERS["mei"].render("stand", 0, 1)
    assert golem.get_height() > 1.25 * mei.get_height()


def test_a_golem_leaps_up_to_mei_lees_floor() -> None:
    rows = ["........................P", "....................=========", "", "", "", "........g", FLOOR]
    g = game(room("a", rows), overrides=(*GOLEM_NOW, *NO_BARRELS))
    golem = golem_of(g)
    seen = set()
    for _ in range(round(6 / STEP)):
        g.update(Controls(), STEP)
        seen |= set(g.state.events)
        if golem.body.grounded and golem.body.y == g.state.player.body.y:
            break
    assert "leap" in seen
    assert golem.body.y == g.state.player.body.y           # up on the platform with her


def test_a_golem_landing_throws_mei_lee_down_without_a_blow() -> None:
    g = game(room("a", [".....P..g", FLOOR]), overrides=(*GOLEM_NOW, *NO_BARRELS))
    golem = golem_of(g)
    golem.body.x, golem.body.y, golem.body.vy, golem.body.grounded = 80.0, 120.0, 0.0, False
    golem.mode, golem.cooldown = Mode.AIR, 9.0
    blows = g.state.blows
    events = run(g, Controls(), 0.4)
    assert "quake" in events and "stumble" in events
    assert g.state.player.mode is Mode.DOWN and g.state.blows == blows
    assert g.state.shake > 0


def test_jumping_dodges_the_quake() -> None:
    g = game(room("a", [".....P..g", FLOOR]), overrides=(*GOLEM_NOW, *NO_BARRELS))
    golem = golem_of(g)
    golem.body.x, golem.body.y, golem.body.vy, golem.body.grounded = 80.0, 150.0, 0.0, False
    golem.mode, golem.cooldown = Mode.AIR, 9.0
    g.update(Controls(up=True), STEP)
    events = run(g, Controls(), 0.2)
    assert "quake" in events and "stumble" not in events


def test_a_golem_leaps_over_a_crate_in_its_way() -> None:
    g = game(room("a", [".....P.......x........g", FLOOR]),
             overrides=(*GOLEM_NOW, *NO_BARRELS, "items.coin_chance=0"))
    golem = golem_of(g)
    events = run(g, Controls(), 6.0)
    assert "leap" in events
    assert golem.body.x < 13 * TILE                         # past the crate


def test_a_golem_rolls_a_barrel_that_knocks_mei_lee_down() -> None:
    g = game(room("a", [".....P....................g", FLOOR]), overrides=GOLEM_NOW)
    golem = golem_of(g)
    golem.barrel_timer = 0.0
    blows = g.state.blows
    events = []
    for _ in range(round(4 / STEP)):
        g.update(Controls(), STEP)
        events += g.state.events
        if "hurt" in g.state.events:
            break
    assert "roll" in events and "barrel" in events
    assert g.state.blows == blows + 1


def test_a_golems_barrel_can_be_jumped() -> None:
    g = game(room("a", [".....P....................g", FLOOR]), overrides=GOLEM_NOW)
    golem = golem_of(g)
    golem.barrel_timer = 0.0
    blows = g.state.blows
    while not g.state.barrels:
        g.update(Controls(), STEP)
    barrel = g.state.barrels[0]
    while barrel.body.x - g.state.player.body.x > 22:
        g.update(Controls(), STEP)
    g.update(Controls(up=True), STEP)
    run(g, Controls(), 0.6)
    assert g.state.blows == blows


def test_kicking_a_golems_barrel_sends_it_back_to_bowl_the_golem_over() -> None:
    g = game(room("a", [".....P....................g", FLOOR]), overrides=GOLEM_NOW)
    golem = golem_of(g)
    golem.barrel_timer = 0.0
    while not g.state.barrels:
        g.update(Controls(), STEP)
    barrel = g.state.barrels[0]
    golem.cooldown = 9.0
    while barrel.body.x - g.state.player.body.x > 26:
        g.update(Controls(), STEP)
    events = tap(g, Controls(fire=True))
    events += run(g, Controls(), 0.2)
    assert "deflect" in events and not barrel.hostile and barrel.body.vx > 0
    events += run(g, Controls(), 2.5)
    assert golem.mode is Mode.DOWN or "knockdown" in events


def test_golem_spawns_need_room_for_their_size() -> None:
    from helpers import rooms
    problems = validate(rooms(room("a", ["##########", "", "", "", "P...g", FLOOR])))
    assert any("golem at 4,20 has no room to stand" in p for p in problems)
    assert rooms_file().exists()


# ------------------------------------------------------------ planned routes
def test_a_golem_leaps_a_spike_pit_to_reach_mei_lee() -> None:
    g = game(room("a", [".....P........^^^............g", FLOOR]), overrides=(*GOLEM_NOW, *NO_BARRELS))
    golem = golem_of(g)
    events = run(g, Controls(down=True), 8.0)
    assert "leap" in events and "knockdown" not in events
    assert golem.body.x < 14 * TILE and golem.body.y == g.state.player.body.y       # across, on her floor


def test_a_golem_leaps_onto_a_step_and_on_up_to_mei_lee() -> None:
    # Her platform is too high for one leap from the floor; the block to the right is a step on the way.
    rows = [".......P", ".....=====================", "", "", "", "", "............................######",
            "............................######", "............................######",
            "............................######...g", FLOOR]
    g = game(room("a", rows), overrides=(*GOLEM_NOW, *NO_BARRELS))
    golem = golem_of(g)
    p, leaps = g.state.player.body, 0
    for _ in range(round(14 / STEP)):
        g.update(Controls(down=True), STEP)
        leaps += g.state.events.count("leap")
        if golem.body.grounded and golem.body.y == p.y:
            break
    assert leaps >= 2 and golem.body.y == p.y                           # up on the platform with her
