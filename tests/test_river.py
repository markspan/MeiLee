"""The journey down the river: the punt, swimming, searching for the hidden jade, and the gate it opens."""

from __future__ import annotations

import pytest
from helpers import FLOOR, STEP, game, room, rooms, run

from MeiLee.config import RiverConfig
from MeiLee.level import TILE, Marker, load_rooms, validate
from MeiLee.levelcheck import check, stranded
from MeiLee.river import DECK, PUNT_HALF
from MeiLee.world import Controls, Game, Mode, Phase

CFG = RiverConfig()
WATER = "w" * 40
#: A dock with jade, an empty hiding place to its left, a bank at the far left; the river runs on from b into a.
DOCK = ["....................h..P................", "...............==========...............",
        "..............................m.........", WATER, WATER, FLOOR]
BANK = ["...h....................................", "######..................................",
        "..................................m.....", "######" + "w" * 34, "######" + "w" * 34, FLOOR]


def river(*, theme: str = "mist") -> Game:
    return game(room("b", DOCK, theme=theme, left="a", unlocks="O"),
                room("a", BANK, theme=theme, right="b", unlocks="O"))


def aboard(g: Game) -> Game:
    """Mei Lee standing in the punt."""
    s = g.state
    s.player.body.x, s.player.body.y = s.punt.x, 18.0 * TILE
    run(g, Controls(), 1.0)
    assert s.player.mode is Mode.PUNT
    return g


# ----------------------------------------------------------------------- the punt
def test_the_punt_waits_at_its_mooring_and_carries_her_left() -> None:
    g = aboard(river())
    s = g.state
    x = s.punt.x
    events = run(g, Controls(left=True), 1.0)
    assert s.punt.x < x - 0.4 * CFG.punt_speed                   # slow to get going, for a boat is heavy
    events += run(g, Controls(left=True), CFG.stroke_time)
    assert "pole" in events and s.player.mode is Mode.PUNT and s.player.body.y == 19 * TILE - DECK


def test_the_river_only_flows_one_way() -> None:
    g = aboard(river())
    x = g.state.punt.x
    run(g, Controls(right=True), 2.0)
    assert g.state.punt.x <= x


def test_the_punt_goes_on_into_the_next_room_and_stops_at_the_bank() -> None:
    g = aboard(river())
    run(g, Controls(left=True), 30.0)
    s = g.state
    assert s.room == "a" and s.player.mode is Mode.PUNT
    assert s.punt.x == pytest.approx(6 * TILE + PUNT_HALF, abs=1.5) and s.punt.vx == 0


def test_she_can_jump_out_of_the_punt_onto_the_bank() -> None:
    g = aboard(river())
    run(g, Controls(left=True), 30.0)
    run(g, Controls(left=True, up=True), 0.3)
    run(g, Controls(left=True), 1.0)
    assert g.state.player.mode in (Mode.STAND, Mode.RUN) and g.state.player.body.y == 17 * TILE


def test_falling_in_costs_nothing_and_she_swims_to_the_punt() -> None:
    g = river()
    s = g.state
    s.player.body.x, s.player.body.y, s.player.body.grounded = 60.0, 100.0, False
    events = run(g, Controls(), 1.0)
    assert s.player.mode is Mode.SWIM and "splash" in events
    run(g, Controls(right=True), 8.0)
    assert s.player.mode is Mode.PUNT and s.blows == 0


# ------------------------------------------------------------------------ the search
def test_fire_searches_on_the_river_and_never_fights() -> None:
    g = river()
    s = g.state
    assert g.peaceful() and g.gem_count() == (0, 2)
    s.player.body.x = 20.5 * TILE
    events = run(g, Controls(fire=True), CFG.search_time + 0.1)
    assert events.count("search") == 1 and "gem" in events and not {"punch", "kick"} & set(events)
    assert s.player.mode is Mode.TROPHY and g.gem_count() == (1, 2) and g.gems_left("b") == 0
    assert "O" not in s.open_groups
    run(g, Controls(left=True), CFG.trophy_time + 0.1)            # she shows it before she goes on
    assert s.player.mode in (Mode.STAND, Mode.RUN)


def test_searching_where_nothing_lies_finds_nothing() -> None:
    g = river()
    assert g.voyage.spot() is None
    events = run(g, Controls(fire=True), CFG.search_time + 0.2)
    assert "search" in events and "gem" not in events and g.state.player.mode is Mode.STAND


def test_an_empty_hiding_place_is_empty() -> None:
    g = game(room("a", ["...h.....n.P............................", "############............................",
                        "..................................m.....",
                        "############" + "w" * 28, "############" + "w" * 28,
                        FLOOR], unlocks="O"))
    events = run(g, Controls(fire=True), 1.0)
    assert "empty" in events and g.gem_count() == (0, 1)


def test_a_piece_is_found_only_once() -> None:
    g = river()
    g.state.player.body.x = 20.5 * TILE
    run(g, Controls(fire=True), 1.0)
    run(g, Controls(), 3.0)
    score = g.state.score
    assert "gem" not in run(g, Controls(fire=True), 1.0) and g.state.score == score


def test_the_last_piece_opens_the_river_gate_when_it_has_been_shown() -> None:
    g = river()
    s = g.state
    s.searched["a"] = set(g.gems["a"])
    s.player.body.x = 20.5 * TILE
    run(g, Controls(fire=True), CFG.search_time + 0.1)
    assert s.player.mode is Mode.TROPHY and "O" not in s.open_groups
    events = run(g, Controls(), CFG.trophy_time + 0.1)
    assert "O" in s.open_groups and "gate" in events


# ------------------------------------------------------------------- the real river
def test_there_are_no_foes_and_no_dangers_on_the_river() -> None:
    dangers = {Marker.CROW, Marker.GOLEM, Marker.ARCHER, Marker.CHARIOT, Marker.WARDEN, Marker.BLADE, Marker.ICICLE}
    wet = [r for r in load_rooms().values() if any("w" in row for row in r.rows)]
    assert len(wet) == 8
    for r in wet:
        assert not dangers & {m for m, *_ in r.markers} and not any("^" in row or "v" in row for row in r.rows)


def test_the_game_begins_at_the_far_right_and_holding_left_leads_to_the_meadows() -> None:
    g = Game(rooms=load_rooms(), cfg=game(room("a", ["P", FLOOR])).cfg)
    s, seen = g.state, []
    assert s.room == "bothy"
    for _ in range(round(120 / STEP)):
        g.update(Controls(left=True), STEP)
        s.reading = None
        if s.room not in seen:
            seen.append(s.room)
    assert seen == ["bothy", "reeds", "willows", "heron", "rivergate", "paddies", "kingcups", "meadows"]
    assert s.blows == 0 and s.phase is Phase.PLAYING


def test_nobody_gets_stranded_and_the_jade_comes_first() -> None:
    real = load_rooms()
    assert validate(real) == [] and stranded(real) == []
    report = check(real)
    assert report.finishable and report.opened[0] == "O"


def test_a_new_life_begins_at_the_mountain_gate_once_she_has_been_there() -> None:
    g = Game(game(room("a", ["P", FLOOR])).cfg, load_rooms())
    s = g.state
    assert g.rooms["gate"].positions(Marker.WAYPOINT)
    s.room = "gate"
    s.player.body.x, s.player.body.y = 60.0, 21.0 * TILE
    g.passage.enter()
    s.blows = g.cfg.game.blows_per_life - 1
    s.player.body.x = 200.0
    g.hero.hurt(None, "hazard")
    run(g, Controls(), 4.0)
    assert s.room == "gate" and s.lives == g.cfg.game.lives - 1


def test_a_river_needs_a_mooring() -> None:
    assert any("mooring" in p for p in validate(rooms(room("a", ["P", "######", WATER, FLOOR]))))
