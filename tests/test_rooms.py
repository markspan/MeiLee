"""Playing through the real rooms with the real physics (enemies kept away)."""

from __future__ import annotations

from helpers import STEP, room, rooms, run

from MeiLee.config import load_config
from MeiLee.level import TILE, load_rooms
from MeiLee.levelcheck import unjumpable
from MeiLee.physics import ladder_x
from MeiLee.world import Controls, Game, Mode

CALM = ("enemies.crow_entry=999", "enemies.golem_wake_range=-1")


def start(room: str = "") -> Game:
    extra = (f'game.start_room="{room}"',) if room else ()
    return Game(load_config(overrides=[*CALM, *extra]), load_rooms())


def walk_to(g: Game, x: float, limit: float = 10.0) -> None:
    b = g.state.player.body
    for _ in range(round(limit / STEP)):
        if abs(b.x - x) <= 1.0:
            break
        g.update(Controls(left=b.x > x, right=b.x < x), STEP)
    g.update(Controls(), STEP)


def climb(g: Game, up: bool, limit: float = 10.0) -> None:
    p = g.state.player
    for _ in range(round(limit / STEP)):
        g.update(Controls(up=up, down=not up), STEP)
        if p.mode is Mode.STAND and g.state.events == []:
            break
    g.update(Controls(), STEP)


def leap(g: Game, direction: int, seconds: float = 0.8) -> None:
    g.update(Controls(left=direction < 0, right=direction > 0, up=True), STEP)
    run(g, Controls(left=direction < 0, right=direction > 0), seconds)


def test_the_mountain_gate_can_be_cleared_by_hand() -> None:
    g = start()
    b = g.state.player.body
    assert g.state.room == "gate"
    walk_to(g, 84)                       # picks up the seal on the ground
    leap(g, 1, 0.5)                      # over the stone step
    walk_to(g, ladder_x(25))
    climb(g, up=True)
    assert b.y == 15 * TILE
    walk_to(g, 292)                      # the seal on the middle platform
    walk_to(g, ladder_x(33))
    climb(g, up=True)
    assert b.y == 9 * TILE
    walk_to(g, 228)                      # the seal on the high platform
    assert g.seals_left() == 0
    assert "A" in g.state.open_groups
    assert g.state.lives == load_config().game.lives


def test_the_spike_pits_can_be_jumped() -> None:
    for room, spikes_from in (("grove", 15), ("falls", 10)):
        g = start(room)
        b, lives = g.state.player.body, g.state.lives
        walk_to(g, spikes_from * TILE - 12)
        run(g, Controls(right=True), 0.06)
        leap(g, 1, 0.7)
        assert g.state.lives == lives, room
        assert b.left > (spikes_from + 3) * TILE, room


def test_climbing_the_shaft_from_the_grove_into_the_caves() -> None:
    g = start("grove")
    g.state.open_groups.add("A")
    g._build_views()
    b = g.state.player.body
    b.x, b.y = ladder_x(18), 9 * TILE                # on the high platform, under the shaft
    run(g, Controls(), 0.1)
    climb(g, up=True, limit=12.0)
    assert g.state.room == "caves"
    assert b.y == 16 * TILE and g.state.player.mode is Mode.STAND
    assert b.half_width == 5.0
    climb(g, up=False, limit=12.0)                    # and back down again
    assert g.state.room == "grove" and b.y == 9 * TILE


def test_random_play_keeps_everyone_inside_the_rooms() -> None:
    import random

    from MeiLee.level import FIELD_H, FIELD_W
    from MeiLee.physics import fits

    rooms = load_rooms()
    for key in rooms:
        cfg = load_config(overrides=[f'game.start_room="{key}"', "enemies.crow_entry=0.5",
                                     "enemies.golem_statues=false", "game.lives=99"])
        g, rng, c = Game(cfg, rooms), random.Random(key), Controls()
        for i in range(400):
            if i % 12 == 0:
                c = Controls(*(rng.random() < p for p in (0.3, 0.3, 0.2, 0.1, 0.2)))
            g.update(c, STEP)
            p = g.state.player
            if p.mode in (Mode.STAND, Mode.RUN):
                assert fits(p.body, g.view), (key, i)
            for e in g.state.enemies:
                assert 0 <= e.body.x <= FIELD_W and 0 < e.body.y <= FIELD_H, (key, i, e)
                if e.mode in (Mode.STAND, Mode.RUN):
                    assert fits(e.body, g.enemy_view), (key, i, e)


def test_every_spike_pit_can_be_jumped() -> None:
    assert unjumpable(load_rooms()) == []


def test_a_ceiling_too_low_to_jump_under_is_reported() -> None:
    low = ["P.......................................", "########################################",
           *(["." * 40] * 4), "..........^^...........", "#" * 40]
    high = ["P"] + ["." * 40] * 6 + ["..........^^...........", "#" * 40]
    assert len(unjumpable(rooms(room("a", low)))) == 2
    assert unjumpable(rooms(room("a", high))) == []
