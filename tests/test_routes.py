"""The route planner: the ways a foe sees from where it stands to Mei Lee's floor."""

from __future__ import annotations

from helpers import FLOOR, game, room

from MeiLee.level import TILE
from MeiLee.physics import Body
from MeiLee.routes import How, Planner
from MeiLee.world import Kind

# Mei Lee on an upper floor (row 13); a ladder at column 20 joins it to the ground, tall enough for a Golem.
TWO_FLOORS = ["...P", "####################H###################"] + \
             ["....................H"] * 6 + ["....................H.........c", FLOOR]


def planner_for(rows: list[str], kind: Kind, *overrides: str) -> Planner:
    """A planner with no limit on its work (the game gives it ``enemies.route_work`` a tick)."""
    planner = game(room("a", rows), overrides=overrides).footwork.planner(kind)
    planner.work = 1 << 30
    return planner


def test_crows_climb_where_golems_cannot() -> None:
    crow = planner_for(TWO_FLOORS, Kind.CROW)
    mei, start = crow.foothold(4 * TILE, 13 * TILE), crow.foothold(30 * TILE + 4, 21 * TILE)
    route = crow.route(start, crow.segment(mei))
    assert route is not None and [s.how for s in route].count(How.CLIMB) == 1
    assert route[-1].end[1] == 13

    golem = planner_for(TWO_FLOORS, Kind.GOLEM)
    start = golem.foothold(30 * TILE + 4, 21 * TILE)
    assert golem.route(start, golem.segment(golem.foothold(4 * TILE, 13 * TILE))) is None


def test_no_way_through_a_wall() -> None:
    rows = [".P................#", "..................#", "..................#", "..................#",
            "..................#", "..................#.........c", FLOOR]
    for kind in (Kind.CROW, Kind.GOLEM, Kind.ARCHER, Kind.WARDEN):
        planner = planner_for(rows, kind)
        start = planner.foothold(28 * TILE + 4, 21 * TILE)
        assert planner.route(start, planner.segment(planner.foothold(12, 21 * TILE))) is None


def test_a_planned_hop_lands_where_the_real_hop_does() -> None:
    g = game(room("a", ["..........P", "........=====", "", "", "", FLOOR]))
    planner = g.footwork.planner(Kind.CROW)
    planner.work = 1 << 30
    e = g.cfg.enemies
    for col in range(14, 22):
        x = planner.x((col, 21))
        assert x is not None
        planned = planner.hop((col, 21), -e.hop_speed, e.hop_jump)
        real = g.footwork.hop_landing(Body(x, 21.0 * TILE, 5.0, 30.0, grounded=True), -1)
        if planned is None:
            continue
        assert real is not None and planned.end == (real.column, round(real.y / TILE))


def test_hops_that_would_graze_spikes_are_no_way() -> None:
    narrow = planner_for([".P.......^^......c", FLOOR], Kind.CROW)
    start = narrow.foothold(17 * TILE + 4, 21 * TILE)
    route = narrow.route(start, narrow.segment(narrow.foothold(12, 21 * TILE)))
    assert route is not None and any(s.how is How.HOP for s in route)

    wide = planner_for([".P.......^^^^^^......c", FLOOR], Kind.CROW)
    start = wide.foothold(21 * TILE + 4, 21 * TILE)
    assert wide.route(start, wide.segment(wide.foothold(12, 21 * TILE))) is None


def test_a_long_search_is_spread_over_several_ticks() -> None:
    planner = planner_for(TWO_FLOORS, Kind.CROW)
    mei, start = planner.foothold(4 * TILE, 13 * TILE), planner.foothold(30 * TILE + 4, 21 * TILE)
    goals = planner.segment(mei)
    planner.work = 1
    assert planner.route(start, goals) is None and planner.unfinished
    for _ in range(200):
        planner.work = 1
        route = planner.route(start, goals)
        if not planner.unfinished:
            break
    assert route is not None and route[-1].end in goals
