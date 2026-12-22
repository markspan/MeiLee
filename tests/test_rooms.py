"""Playing through the real rooms with the real physics (enemies kept away)."""

from __future__ import annotations

from helpers import STEP, room, rooms, run

from MeiLee.config import load_config
from MeiLee.level import TILE, Marker, Room, Tile, load_rooms
from MeiLee.levelcheck import cramped, unjumpable
from MeiLee.physics import fits, headroom, ladder_x, on_ground
from MeiLee.world import Blade, Controls, Game, Mode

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
    g = start("gate")
    b = g.state.player.body
    b.x, b.y = ladder_x(3), 21.0 * TILE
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
    assert g.state.blows == 0


def test_in_the_mountain_gate_the_crow_climbs_both_vines_to_reach_mei_lee_up_high() -> None:
    g = Game(load_config(overrides=["enemies.crow_entry=0", "enemies.golem_wake_range=-1"]), load_rooms(),
             start=("gate", 29, 8))                     # on the high platform, well away from the vines
    p, climbs, was = g.state.player.body, 0, Mode.STAND
    for _ in range(round(10 / STEP)):
        g.update(Controls(down=True), STEP)
        crow = next(e for e in g.state.enemies if e.kind.name == "CROW")
        climbs += crow.mode is Mode.CLIMB and was is not Mode.CLIMB
        was = crow.mode
        if crow.mode is not Mode.CLIMB and crow.body.y == p.y:
            break
    assert climbs == 2 and crow.body.y == p.y


def test_the_spike_pits_can_be_jumped() -> None:
    for key, spikes_from in (("grove", 15), ("falls", 10)):
        g = start(key)
        b, blows = g.state.player.body, g.state.blows
        walk_to(g, spikes_from * TILE - 12)
        run(g, Controls(right=True), 0.06)
        leap(g, 1, 0.7)
        assert g.state.blows == blows, key
        assert b.left > (spikes_from + 3) * TILE, room


def test_climbing_the_shaft_from_the_grove_into_the_caves() -> None:
    g = start("grove")
    g.state.open_groups.add("A")
    g.build_views()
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


def test_no_spikes_or_blades_where_a_ceiling_stops_the_jump() -> None:
    assert cramped(load_rooms()) == []


def test_spikes_and_blades_under_a_low_ceiling_are_reported() -> None:
    def hall(height: int, floor: str) -> dict[str, Room]:
        return rooms(room("a", ["P" + "." * 39, "#" * 40, *["." * 40] * (height - 1), floor, "#" * 40]))
    for floor in ("..........b", "..........^^"):
        assert len(cramped(hall(6, floor))) == 1, floor
        assert cramped(hall(7, floor)) == [], floor


def test_a_blade_turns_back_before_a_low_doorway() -> None:
    lintel = ["#" * 40] + ["#" + "." * 38 + "#"] * 6 + ["." * 40] * 3
    g = Game(load_config(), rooms(room("a", [*lintel, "......P......b", "#" * 40], left="b", right="c"),
                                  room("b", ["", "#" * 40], right="a"), room("c", ["", "#" * 40], left="a")))
    blade, xs = g.state.blades[0], []
    for _ in range(1500):
        g.hazards.update_blades(STEP)
        xs.append(blade.x)
    clear = g.cfg.hazards.blade_clearance * TILE
    assert TILE + clear <= min(xs) < TILE + clear + 8            # room to stand and jump inside both doors
    assert 39 * TILE - clear - 8 < max(xs) <= 39 * TILE - clear


def test_every_blade_can_be_jumped_wherever_it_slides() -> None:
    real, tried = load_rooms(), 0
    cfg = load_config(overrides=[*CALM, "enemies.archer_entry=999"])
    for key, r in real.items():
        for i in range(len(r.positions(Marker.BLADE))):
            g = Game(cfg, real, start=(key, *Game.entry_point(r)))
            track = []
            for _ in range(1500):
                g.hazards.update_blades(STEP)
                track.append(g.state.blades[i].x)
            feet = g.state.blades[i].y + TILE / 2
            for x in range(round(min(track)) + 24, round(max(track)) - 24, 2 * TILE):   # it passes her here
                col, row = x // TILE, round(feet / TILE) - 1
                assert headroom(g.view, col, row, g.hazards.jump_rows), (key, col, row)
                if Tile.LADDER in {r.tile(col, rr) for rr in range(row - 3, row + 1)}:
                    continue                                     # up climbs here, out of its way
                for side in (-1, 1):
                    if min(track) <= x + side * 30 <= max(track):
                        result = hop_blade(cfg, real, key, float(x), feet, side)
                        assert result is not False, (key, x, side)
                        tried += result is True
    assert tried > 150


def hop_blade(cfg, real: dict[str, Room], key: str, x: float, feet: float, side: int) -> bool | None:
    """Jump straight up as a blade comes from ``side``; None when Mei Lee cannot stand there."""
    for distance in (14, 17, 20):
        g = Game(cfg, real, start=(key, *Game.entry_point(real[key])))
        s, b = g.state, g.state.player.body
        b.x, b.y, b.apex = x, feet, feet
        if not fits(b, g.view) or not on_ground(b, g.view) or g.hazards.touch(b):
            return None
        blade = Blade(x + side * 30, feet - TILE / 2, -side * cfg.hazards.blade_speed)
        s.blades, jumped = [blade], False
        while not s.blows and s.room_time < 1.5:
            near = not jumped and abs(blade.x - b.x) <= distance
            jumped |= near
            g.update(Controls(up=near), STEP)
            s.reading = None
            if jumped and s.player.mode is Mode.STAND:
                break
        if not s.blows:
            return True
    return False
