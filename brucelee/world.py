"""Game rules: bodies, the player, the two enemies, rooms and scoring.

Pure Python with no pygame, so every rule can be tested headless. Positions
are in playfield pixels: ``x`` is the centre of a body, ``y`` its feet, with
``y = 0`` at the top of the room and one double-height cell 16 pixels tall.

The rules are faithful in spirit. Values that have not yet been measured on
the original are marked ``"estimate"`` in :mod:`brucelee.config`.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum, auto

from .assets import LANTERN_CHARS, ROOM_COLUMNS, ROOM_ROWS, Exit, Room
from .config import Config
from .terrain import TERRAIN_ROWS, Terrain, TerrainMap

CELL_W, CELL_H = 8, 16
ROW_H = 8                                # terrain resolution (half cells)
FIELD_W, FIELD_H = ROOM_COLUMNS * CELL_W, ROOM_ROWS * CELL_H
EXIT_X_UNIT = 2            # exit x positions are in 2-pixel units
EXIT_Y_TO_FEET = 34        # exit y (screen line) minus this = feet in the playfield


@dataclass(frozen=True, slots=True)
class Controls:
    """One update's input, already mapped from keys or a joystick."""

    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    fire: bool = False

    @property
    def horizontal(self) -> int:
        return int(self.right) - int(self.left)


class Action(Enum):
    STAND = auto()
    RUN = auto()
    AIR = auto()
    CLIMB = auto()
    DUCK = auto()
    STRIKE = auto()
    DOWN = auto()


@dataclass(slots=True)
class Body:
    """Something that moves under gravity on the room's terrain."""

    x: float
    y: float
    vx: float = 0.0
    vy: float = 0.0
    facing: int = 1
    action: Action = Action.STAND
    fall_start: float = 0.0
    stride: float = 0.0

    def cell(self) -> tuple[int, int]:
        """Column and terrain row (half cell) at the body's waist."""
        return int(self.x // CELL_W), int((self.y - ROW_H - 1) // ROW_H)


def surface_below(terrain: TerrainMap, x: float, y_from: float, y_to: float) -> float | None:
    """Top edge of the first surface crossed between two foot heights, if any."""
    col = int(x // CELL_W)
    for row in range(TERRAIN_ROWS):
        top = row * ROW_H
        if y_from <= top <= y_to and terrain.at(col, row) & Terrain.SURFACE:
            return float(top)
    return None


def standing_on_surface(terrain: TerrainMap, body: Body) -> bool:
    col = int(body.x // CELL_W)
    row, rest = divmod(body.y, ROW_H)
    return rest == 0 and bool(terrain.at(col, int(row)) & Terrain.SURFACE)


def can_climb(terrain: TerrainMap, body: Body) -> bool:
    col, row = body.cell()
    return bool(terrain.at(col, row) & Terrain.CLIMB)


def move_body(body: Body, terrain: TerrainMap, gravity: float, max_fall: float, dt: float) -> float | None:
    """Advance a free body; returns the fall height when it lands, else ``None``."""
    body.x = min(max(body.x + body.vx * dt, 0.0), FIELD_W - 1.0)
    if body.action is Action.CLIMB:
        body.y = min(max(body.y + body.vy * dt, CELL_H), float(FIELD_H))
        return None
    if body.action is not Action.AIR and standing_on_surface(terrain, body):
        return None
    if body.action is not Action.AIR:
        body.action, body.fall_start, body.vy = Action.AIR, body.y, 0.0
    body.vy = min(body.vy + gravity * dt, max_fall)
    new_y = body.y + body.vy * dt
    if body.vy > 0:
        landing = surface_below(terrain, body.x, body.y, new_y)
        if landing is not None:
            body.y, body.vy = landing, 0.0
            body.action = Action.STAND
            return landing - body.fall_start
    body.y = min(new_y, float(FIELD_H))
    return None


class EnemyKind(Enum):
    NINJA = auto()
    YAMO = auto()


@dataclass(slots=True)
class Enemy:
    kind: EnemyKind
    body: Body
    hits: int = 0
    down_timer: float = 0.0
    cooldown: float = 0.0
    strike_timer: float = 0.0


@dataclass(slots=True)
class Player:
    body: Body
    strike: str = ""
    strike_timer: float = 0.0
    down_timer: float = 0.0


class Phase(Enum):
    PLAYING = auto()
    GAME_OVER = auto()


@dataclass(slots=True)
class GameState:
    """Everything that changes during a game."""

    room: int
    player: Player
    enemies: list[Enemy] = field(default_factory=list)
    score: int = 0
    falls: int = 0
    phase: Phase = Phase.PLAYING
    room_time: float = 0.0
    #: Cells changed during play (collected lanterns): room -> (col, row) -> char.
    changed: dict[int, dict[tuple[int, int], int]] = field(default_factory=dict)
    lanterns_left: dict[int, int] = field(default_factory=dict)
    events: list[str] = field(default_factory=list)   # for sound and tests


class Game:
    """Owns the rules; call :meth:`update` once per logic tick."""

    def __init__(self, cfg: Config, terrain: tuple[TerrainMap, ...], rooms: tuple[Room, ...],
                 seed: int | None = None):
        self.cfg = cfg
        self.terrain = terrain
        self.rooms = rooms
        self.rng = random.Random(seed)
        start_x, start_row = cfg.player.start
        player = Player(Body(float(start_x), float(start_row * CELL_H)))
        self.state = GameState(room=0, player=player, falls=cfg.player.lives,
                               lanterns_left={r.number: len(r.lanterns) for r in rooms})
        self._settle(player.body)

    # ------------------------------------------------------------- helpers
    @property
    def room_terrain(self) -> TerrainMap:
        return self.terrain[self.state.room]

    def _settle(self, body: Body) -> None:
        """Drop a body straight down onto the nearest surface below it."""
        landing = surface_below(self.room_terrain, body.x, body.y, float(FIELD_H))
        body.y = landing if landing is not None else float(FIELD_H)
        body.action = Action.STAND

    # -------------------------------------------------------------- update
    def update(self, controls: Controls, dt: float) -> None:
        dt *= self.cfg.timing.game_speed
        s = self.state
        s.events.clear()
        if s.phase is not Phase.PLAYING:
            return
        self._update_player(controls, dt)
        self._touch_cells()
        self._update_enemies(dt)
        self._use_exits()

    def _update_player(self, controls: Controls, dt: float) -> None:
        cfg, p = self.cfg.player, self.state.player
        b = p.body
        if p.down_timer > 0:
            p.down_timer -= dt
            b.vx = 0.0
            if p.down_timer <= 0:
                b.action = Action.STAND
            return
        if p.strike_timer > 0:
            p.strike_timer -= dt
            if p.strike_timer <= 0:
                p.strike, b.action = "", Action.STAND
        h = controls.horizontal
        if h:
            b.facing = h

        terrain = self.room_terrain
        if b.action is Action.CLIMB:
            b.vx = 0.0
            b.vy = cfg.climb_speed * (int(controls.down) - int(controls.up))
            b.stride = (b.stride + abs(b.vy) * dt / CELL_H) % 1
            if not can_climb(terrain, b) or (h and standing_on_surface(terrain, b)):
                b.action, b.vy = Action.STAND, 0.0
                self._settle(b)
        elif b.action in (Action.STAND, Action.RUN, Action.DUCK, Action.STRIKE):
            if controls.fire and not p.strike:
                p.strike = "kick" if h else "punch"
                p.strike_timer = cfg.attack_time
                b.action = Action.STRIKE
                self._player_attacks()
            if (controls.up or controls.down) and can_climb(terrain, b) and not p.strike:
                b.action, b.vx = Action.CLIMB, 0.0
            elif controls.up and not p.strike:
                b.action, b.fall_start = Action.AIR, b.y
                b.vy = -cfg.jump_speed
                b.vx = h * cfg.leap_speed
                self.state.events.append("jump")
            elif controls.down and not p.strike:
                b.action, b.vx = Action.DUCK, 0.0
            elif not p.strike:
                b.vx = h * cfg.run_speed
                b.action = Action.RUN if h else Action.STAND
                b.stride = (b.stride + abs(b.vx) * dt / (2 * CELL_W)) % 1
            else:
                b.vx = 0.0

        fall = move_body(b, terrain, cfg.gravity, cfg.max_fall, dt)
        if fall is not None and fall > cfg.fatal_fall:
            self._knock_player_down("fall")

    def _player_attacks(self) -> None:
        p, reach = self.state.player, self.cfg.player.attack_reach
        for enemy in self.state.enemies:
            if enemy.down_timer > 0:
                continue
            dx = (enemy.body.x - p.body.x) * p.body.facing
            if 0 < dx <= reach + self.cfg.player.width and abs(enemy.body.y - p.body.y) < CELL_H:
                enemy.hits += 1
                self.state.events.append("hit")
                e = self.cfg.enemies
                needed = e.ninja_hits if enemy.kind is EnemyKind.NINJA else e.yamo_hits
                if enemy.hits >= needed:
                    enemy.hits, enemy.down_timer = 0, self.cfg.enemies.knockdown_time
                    enemy.body.action = Action.DOWN
                    self.state.score += self.cfg.score.knockdown
                    self.state.events.append("knockdown")

    def _knock_player_down(self, cause: str) -> None:
        s = self.state
        s.falls -= 1
        s.events.append(cause)
        s.player.body.action = Action.DOWN
        s.player.down_timer = self.cfg.enemies.knockdown_time / 2
        if s.falls <= 0:
            s.phase = Phase.GAME_OVER
            s.events.append("game over")

    # ------------------------------------------------------------- enemies
    def _update_enemies(self, dt: float) -> None:
        cfg, s = self.cfg.enemies, self.state
        s.room_time += dt
        if s.room >= cfg.first_room:
            present = {e.kind for e in s.enemies}
            for kind, delay in ((EnemyKind.NINJA, cfg.ninja_entry), (EnemyKind.YAMO, cfg.yamo_entry)):
                if kind not in present and s.room_time >= delay:
                    self._spawn_enemy(kind)
        p = s.player.body
        for enemy in s.enemies:
            b = enemy.body
            if enemy.down_timer > 0:
                enemy.down_timer -= dt
                if enemy.down_timer <= 0:
                    b.action = Action.STAND
                continue
            enemy.cooldown = max(0.0, enemy.cooldown - dt)
            speed = cfg.ninja_speed if enemy.kind is EnemyKind.NINJA else cfg.yamo_speed
            dx = p.x - b.x
            b.facing = 1 if dx >= 0 else -1
            same_level = abs(p.y - b.y) < CELL_H
            if same_level and abs(dx) <= cfg.attack_range:
                b.vx = 0.0
                if enemy.cooldown == 0 and s.player.down_timer <= 0:
                    enemy.cooldown = cfg.attack_cooldown
                    enemy.strike_timer = self.cfg.player.attack_time
                    self._knock_player_down("struck")
            else:
                b.vx = b.facing * speed
                b.action = Action.RUN
                b.stride = (b.stride + speed * dt / (2 * CELL_W)) % 1
            enemy.strike_timer = max(0.0, enemy.strike_timer - dt)
            move_body(b, self.room_terrain, self.cfg.player.gravity, self.cfg.player.max_fall, dt)

    def _spawn_enemy(self, kind: EnemyKind) -> None:
        x = FIELD_W - 2.0 if self.cfg.enemies.enter_from_right else 1.0
        body = Body(x, 0.0, facing=-1 if self.cfg.enemies.enter_from_right else 1)
        self._settle(body)
        self.state.enemies.append(Enemy(kind, body))

    # --------------------------------------------------------------- cells
    def char_at(self, column: int, row: int) -> int:
        """Character at a room cell, including changes made during play."""
        room = self.rooms[self.state.room]
        if not (0 <= column < ROOM_COLUMNS and 0 <= row < ROOM_ROWS):
            return 0
        return self.state.changed.get(room.number, {}).get((column, row), room.cell(column, row).char)

    def _cells_touched(self, body: Body) -> list[tuple[int, int]]:
        """Cells overlapped by a body's box."""
        half = self.cfg.player.width // 2
        top = body.y - self.cfg.player.height
        cols = range(int((body.x - half) // CELL_W), int((body.x + half) // CELL_W) + 1)
        rows = range(int(top // CELL_H), int((body.y - 1) // CELL_H) + 1)
        return [(c, r) for r in rows for c in cols if 0 <= c < ROOM_COLUMNS and 0 <= r < ROOM_ROWS]

    def _touch_cells(self) -> None:
        """Lanterns and hazards under the player (the original's $2E76)."""
        s, room = self.state, self.rooms[self.state.room]
        if s.player.down_timer > 0:
            return
        for col, row in self._cells_touched(s.player.body):
            char = self.char_at(col, row)
            if char in LANTERN_CHARS:
                self._collect(room, col, row)
            elif room.is_hazard(char):
                self._knock_player_down("hazard")
                return

    def _collect(self, room: Room, col: int, row: int) -> None:
        s = self.state
        for lantern in room.lanterns:
            if (lantern.column, lantern.row) == (col, row):
                s.changed.setdefault(room.number, {})[(col, row)] = lantern.replacement
                s.lanterns_left[room.number] -= 1
                s.score += self.cfg.score.lantern
                s.events.append("lantern")
                return

    # --------------------------------------------------------------- rooms
    def _exit_near(self, column: int, rows: range) -> Exit | None:
        room = self.rooms[self.state.room]
        for row in rows:
            exit_ = room.exits.get(self.char_at(column, row))
            if exit_ is not None:
                return exit_
        return None

    def _use_exits(self) -> None:
        """Leave through an exit cell on the edge the player reaches."""
        b = self.state.player.body
        body_rows = range(int((b.y - self.cfg.player.height) // CELL_H) - 1, int(b.y // CELL_H) + 1)
        exit_ = None
        if b.x >= FIELD_W - 1:
            exit_ = self._exit_near(ROOM_COLUMNS - 1, body_rows)
        elif b.x <= 0:
            exit_ = self._exit_near(0, body_rows)
        elif b.y >= FIELD_H:
            exit_ = self._exit_near(int(b.x // CELL_W), range(ROOM_ROWS - 1, ROOM_ROWS))
        elif b.y - self.cfg.player.height <= 0 and b.action is Action.CLIMB:
            exit_ = self._exit_near(int(b.x // CELL_W), range(0, 1))
        if exit_ is not None:
            self._enter(exit_)

    def _enter(self, exit_: Exit) -> None:
        s, b = self.state, self.state.player.body
        s.room = exit_.room
        b.x = min(max(exit_.x * EXIT_X_UNIT - CELL_W, 2.0), FIELD_W - 3.0)
        b.y = min(max(exit_.y - EXIT_Y_TO_FEET, CELL_H), float(FIELD_H))
        s.enemies.clear()
        s.room_time = 0.0
        s.events.append("room")
        if b.action is not Action.CLIMB:
            b.action, b.fall_start, b.vy = Action.AIR, b.y, 0.0
