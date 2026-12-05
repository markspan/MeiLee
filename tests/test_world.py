"""Rules on a synthetic room: no tape needed."""

from __future__ import annotations

import dataclasses

import pytest

from brucelee.config import Config, PlayerConfig
from brucelee.terrain import TERRAIN_ROWS, Terrain, TerrainMap
from brucelee.world import FIELD_W, ROW_H, Action, Controls, EnemyKind, Game, Phase

COLUMNS = 40
STEP = 1 / 50


def flat_room(floor_row: int = TERRAIN_ROWS - 1, ledge: tuple[int, range] | None = None,
              ladder: tuple[int, range] | None = None) -> TerrainMap:
    grid = [[Terrain.NONE] * COLUMNS for _ in range(TERRAIN_ROWS)]
    for col in range(COLUMNS):
        grid[floor_row][col] = Terrain.SURFACE
    if ledge:
        row, cols = ledge
        for col in cols:
            grid[row][col] = Terrain.SURFACE
    if ladder:
        col, rows = ladder
        for row in rows:
            grid[row][col] |= Terrain.CLIMB
    return TerrainMap(tuple(tuple(r) for r in grid))


def make_game(rooms: int = 2, **player: object) -> Game:
    cfg = Config()
    cfg = dataclasses.replace(cfg, player=dataclasses.replace(cfg.player, start=(40, 0), **player),
                              enemies=dataclasses.replace(cfg.enemies, first_room=99))
    return Game(cfg, tuple(flat_room() for _ in range(rooms)), seed=1)


def run(game: Game, controls: Controls, seconds: float) -> None:
    for _ in range(round(seconds / STEP)):
        game.update(controls, STEP)


def test_player_starts_on_the_floor() -> None:
    game = make_game()
    assert game.state.player.body.y == (TERRAIN_ROWS - 1) * ROW_H
    assert game.state.player.body.action is Action.STAND


def test_running_speed_matches_config() -> None:
    game = make_game()
    x0 = game.state.player.body.x
    run(game, Controls(right=True), 1.0)
    assert game.state.player.body.x - x0 == pytest.approx(PlayerConfig().run_speed, rel=0.05)


def test_jump_rises_and_lands_back() -> None:
    game = make_game()
    floor = game.state.player.body.y
    run(game, Controls(up=True), STEP)
    assert game.state.player.body.action is Action.AIR
    run(game, Controls(), 0.2)
    assert game.state.player.body.y < floor
    run(game, Controls(), 2.0)
    assert game.state.player.body.y == floor
    assert game.state.player.body.action is Action.STAND


def test_long_fall_costs_a_fall() -> None:
    cfg = Config()
    game = Game(dataclasses.replace(cfg, player=dataclasses.replace(cfg.player, start=(40, 0))),
                (flat_room(ledge=(2, range(0, 10))),), seed=1)
    falls = game.state.falls
    run(game, Controls(right=True), 1.0)          # walk off the ledge
    run(game, Controls(), 2.0)
    assert game.state.falls == falls - 1


def test_climbing_moves_up() -> None:
    cfg = Config()
    room = flat_room(ladder=(5, range(5, TERRAIN_ROWS - 1)))
    game = Game(dataclasses.replace(cfg, player=dataclasses.replace(cfg.player, start=(44, 0))), (room,))
    y0 = game.state.player.body.y
    run(game, Controls(up=True), 0.5)
    assert game.state.player.body.action is Action.CLIMB
    assert game.state.player.body.y < y0


def test_leaving_right_edge_enters_next_room() -> None:
    game = make_game()
    game.state.player.body.x = FIELD_W - 3
    run(game, Controls(right=True), 0.2)
    assert game.state.room == 1
    assert game.state.player.body.x < 20


def test_enemies_spawn_attack_and_can_be_knocked_down() -> None:
    cfg = Config()
    game = Game(dataclasses.replace(cfg, enemies=dataclasses.replace(cfg.enemies, first_room=0)),
                (flat_room(),), seed=3)
    run(game, Controls(), cfg.enemies.yamo_entry + STEP)
    kinds = {e.kind for e in game.state.enemies}
    assert kinds == {EnemyKind.NINJA, EnemyKind.YAMO}

    assert game.state.enemies[0].kind is EnemyKind.NINJA        # the Ninja comes first
    ninja = next(e for e in game.state.enemies if e.kind is EnemyKind.NINJA)
    p = game.state.player.body
    ninja.body.x, ninja.body.y, ninja.cooldown = p.x + 10, p.y, 10.0
    p.facing, p.action = 1, Action.STAND
    game.state.player.down_timer = 0.0
    run(game, Controls(fire=True), STEP)
    assert ninja.body.action is Action.DOWN
    assert game.state.score == cfg.score.knockdown


def test_game_over_when_falls_run_out() -> None:
    game = make_game(lives=1)
    game._knock_player_down("struck")
    assert game.state.phase is Phase.GAME_OVER
