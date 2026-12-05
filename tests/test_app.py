"""Headless drawing of a whole game frame from synthetic assets."""

from __future__ import annotations

from brucelee.app import App
from brucelee.assets import ROOM_COLUMNS, ROOM_ROWS, Cell, Charset, CharsetId, GameAssets, Room
from brucelee.config import load_config
from brucelee.world import Controls, Game


def synthetic_assets() -> GameAssets:
    floor = Charset(bytes([0xFF] * 8 + [0] * 8 * 255))
    cells = tuple(
        tuple(Cell(0 if row == ROOM_ROWS - 1 else 1, row % 2 == 0) for _ in range(ROOM_COLUMNS))
        for row in range(ROOM_ROWS))
    rooms = tuple(Room(n, cells, CharsetId.OUTDOOR, bytes(20)) for n in range(3))
    return GameAssets((floor,) * 4, rooms)


def test_frame_draws_without_errors() -> None:
    cfg = load_config(overrides=["screen.scale=1", "enemies.first_room=0"])
    app = App(cfg, synthetic_assets())
    game = Game(cfg, app.terrain, app.assets.rooms, seed=2)
    for _ in range(200):
        game.update(Controls(right=True, fire=True), 1 / 50)
    app._draw_game(game, paused=False)
    assert app.frame.get_size() == (320, 200)
