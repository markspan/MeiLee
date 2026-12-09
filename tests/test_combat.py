"""Punches, flying kicks, enemy blows, knock-downs and lives."""

from __future__ import annotations

from helpers import FLOOR, STEP, game, room, run, tap

from MeiLee.config import CombatConfig, ScoreConfig
from MeiLee.world import Controls, Kind, Mode, Phase

OPEN = (".....P", FLOOR)


def test_fire_while_standing_is_a_punch() -> None:
    g = game(room("a", list(OPEN)))
    events = tap(g, Controls(fire=True))
    assert "punch" in events and "kick" not in events
    assert g.state.player.mode is Mode.PUNCH


def test_fire_while_moving_is_a_flying_kick_not_a_punch() -> None:
    g = game(room("a", list(OPEN)))
    b = g.state.player.body
    run(g, Controls(right=True), 0.3)
    x0 = b.x
    events = tap(g, Controls(right=True, fire=True))
    assert "kick" in events and "punch" not in events
    assert g.state.player.mode is Mode.KICK
    assert b.y < 21 * 8                                    # off the ground
    run(g, Controls(right=True), 0.6)
    assert b.x - x0 > 30                                   # it carries Mei Lee forward
    assert b.grounded and g.state.player.mode in (Mode.STAND, Mode.RUN)


def test_fire_in_the_air_is_a_kick() -> None:
    g = game(room("a", list(OPEN)))
    g.update(Controls(up=True), STEP)
    run(g, Controls(), 0.1)
    tap(g, Controls(fire=True))
    assert g.state.player.mode is Mode.KICK


def test_holding_fire_does_not_repeat() -> None:
    g = game(room("a", list(OPEN)))
    events = run(g, Controls(fire=True), 1.0)
    assert events.count("punch") == 1


def crow_beside_mei(distance: float, *extra: str) -> tuple:
    g = game(room("a", [".....P.........c", FLOOR]), overrides=("enemies.crow_entry=0", *extra))
    g.update(Controls(), STEP)
    crow = g.state.enemies[0]
    p = g.state.player.body
    crow.body.x = p.x + distance
    crow.cooldown = 10.0                 # no blows back for now
    p.facing = 1
    return g, crow


def test_punches_knock_a_crow_down_and_score() -> None:
    g, crow = crow_beside_mei(14)
    for _ in range(CombatConfig().punch_damage * 2):
        tap(g, Controls(fire=True))
        run(g, Controls(), 0.3)
        crow.cooldown = 10.0
    assert crow.mode is Mode.DOWN
    sc = ScoreConfig()
    assert g.state.score == sc.hit + sc.crow_down


def test_one_flying_kick_fells_a_crow() -> None:
    g, crow = crow_beside_mei(40)
    run(g, Controls(right=True), 0.1)
    tap(g, Controls(right=True, fire=True))
    run(g, Controls(), 0.4)
    assert crow.mode is Mode.DOWN


def test_downed_enemy_gets_up_again() -> None:
    g, crow = crow_beside_mei(14, "enemies.down_time=0.5")
    crow.hp = 1
    tap(g, Controls(fire=True))
    run(g, Controls(), 0.3)
    assert crow.mode is Mode.DOWN
    run(g, Controls(), 0.5)
    assert crow.mode is not Mode.DOWN and crow.hp == 2


def test_ducking_beats_the_crows_high_swing_but_not_the_golems_low_punch() -> None:
    g = game(room("a", [".....P..........c", FLOOR]), overrides=("enemies.crow_entry=0",))
    lives = g.state.lives
    run(g, Controls(down=True), 4.0)
    assert g.state.lives == lives
    assert any(e.kind is Kind.CROW for e in g.state.enemies)

    g = game(room("a", [".....P..........g", FLOOR]), overrides=("enemies.golem_statues=false",))
    run(g, Controls(down=True), 4.0)
    assert g.state.lives < lives


def test_a_blow_knocks_mei_down_then_she_blinks_unhurt() -> None:
    g = game(room("a", [".....P..........g", FLOOR]), overrides=("enemies.golem_statues=false",))
    lives = g.state.lives
    while g.state.player.mode is not Mode.DOWN:
        g.update(Controls(), STEP)
    assert g.state.lives == lives - 1
    run(g, Controls(), CombatConfig().down_time + 0.2)
    p = g.state.player
    assert p.mode is Mode.STAND and p.invulnerable > 0
    assert not g.player_vulnerable()


def test_losing_the_last_life_ends_the_game() -> None:
    g = game(room("a", [".....P..........g", FLOOR]), overrides=("enemies.golem_statues=false", "game.lives=1"))
    events = run(g, Controls(), 6.0)
    assert g.state.phase is Phase.GAME_OVER
    assert "game over" in events
