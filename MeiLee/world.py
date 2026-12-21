"""Game rules: Mei Lee, the enemies, hazards, seals, gates, rooms and the things to find.

Pure Python with no pygame, so every rule can be tested headless. Call
:meth:`Game.update` once per logic tick with that tick's :class:`Controls`.

Mei Lee runs, jumps (steerable in the air), climbs ladders and vines, ducks,
punches when standing and does a flying kick when fire is pressed while
moving or in the air. Jade seals open gates: a gate group opens once every
room that unlocks it has given up all its seals. Crows climb after Mei Lee and
swing high (duck under them). Golems are big and punch low; they leap up to
her floor or drop down to it, shake the ground when they land, and roll
barrels at her. The Warden on the summit throws discs, high and low in turn, and
the war chariot comes to its aid when it weakens. Crates, barrels,
books and treasures are described in :mod:`MeiLee.items`.

Every ``game.blows_per_life`` blows cost Mei Lee a life and put her back where
she began; what she has gathered and opened stays so. The last life ends the game.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace
from enum import Enum, auto

from .config import Config
from .items import (
    BARREL_HALF,
    BURST_LIFE,
    Burst,
    Loot,
    RollingBarrel,
    Treasure,
    barrel_body,
    crate_holds,
    treasure_body,
)
from .level import COLUMNS, FIELD_H, FIELD_W, PROPS, ROWS, SOLID, TILE, Marker, Room, Tile, realm, start_room
from .physics import (
    EPS,
    Body,
    climb,
    fits,
    floor_beside,
    headroom,
    is_solid,
    ladder_below,
    ladder_overlaps,
    ladder_x,
    move,
    overlaps,
    supports,
    tile_box,
)
from .routes import SPIKE_INSET, How, Moves, Planner, Step, spiked


@dataclass(frozen=True, slots=True)
class Controls:
    """One tick's input, already mapped from keys or a joystick."""

    left: bool = False
    right: bool = False
    up: bool = False
    down: bool = False
    fire: bool = False

    @property
    def horizontal(self) -> int:
        return int(self.right) - int(self.left)


class Mode(Enum):
    STAND = auto()
    RUN = auto()
    AIR = auto()
    CLIMB = auto()
    DUCK = auto()
    PUNCH = auto()
    KICK = auto()
    RECOVER = auto()        # brief pause after landing a kick
    DOWN = auto()           # knocked down
    WINDUP = auto()         # enemy about to strike
    STRIKE = auto()         # enemy strike or throw, shown briefly
    STAGGER = auto()        # enemy reeling from a blow
    DEFEATED = auto()       # the Warden, for good
    STATUE = auto()         # a Golem asleep as a stone statue until Mei Lee passes


class Kind(Enum):
    CROW = auto()
    GOLEM = auto()
    WARDEN = auto()
    ARCHER = auto()
    CHARIOT = auto()


class Phase(Enum):
    PLAYING = auto()
    GAME_OVER = auto()
    VICTORY = auto()


#: Body sizes per figure: half width, height (px).
SIZES = {Kind.CROW: (5.0, 30.0), Kind.GOLEM: (9.0, 44.0), Kind.WARDEN: (7.0, 40.0), Kind.ARCHER: (5.0, 31.0),
         Kind.CHARIOT: (20.0, 34.0)}
MARKER_KIND = {Marker.CROW: Kind.CROW, Marker.GOLEM: Kind.GOLEM, Marker.WARDEN: Kind.WARDEN,
               Marker.ARCHER: Kind.ARCHER, Marker.CHARIOT: Kind.CHARIOT}
STRIKE_SHOW_TIME = 0.15        # how long an enemy holds its strike pose (s)
WARDEN_ENTRY = 1.0             # the Warden steps out this long after Mei Lee arrives (s)
ARCHER_AIM = 22.0              # a crossbow bolt flies this high above the archer's feet (px)
CHARIOT_AIM = 26.0             # ... and this high above the chariot's wheels (px)
CHARIOT_MARGIN = 12.0          # the chariot turns this close to the room's edges (px)
SAME_LEVEL = 6.0               # feet closer than this count as the same floor (px)
EPS_X = 0.01                   # sideways tolerance when lining up with a net column (px)
DISC_HALF = (3.0, 2.0)         # half width and half height of a disc (px)
BLADE_HALF = 3.0               # half size of a blade (px)
FRICTION = 6.0                 # decay rate of knock-back speed (1/s)
SHAKE_TIME = 0.4               # how long the ground shakes when a Golem lands (s)
HOPPERS = frozenset({Kind.CROW, Kind.ARCHER, Kind.WARDEN})  # foes that hop obstacles (Golems leap)
HOP_LOOKAHEAD = 1.5            # how long a planned hop is played out before giving up (s)
HOP_STEP = 1 / 50              # time step of that play-out (s): the game's own
BARREL_RANGE = 56.0            # a Golem rolls barrels at Mei Lee only when she is further away than this (px)
ALIGN = 1.5                    # a foe lines up this closely with the place it hops, leaps or climbs from (px)


def jump_rows(cfg: Config) -> int:
    """Free rows a full standing jump needs above the floor: her own height and the rise."""
    p = cfg.player
    return math.ceil((p.height + p.jump_speed ** 2 / (2 * p.gravity)) / TILE)


class RoomView:
    """The current room's tiles as the rules see them: seals taken, gates open, props cleared away.

    Beyond an edge with an exit the edge tiles continue, so floors and ladders
    lead out of the room; beyond any other edge, and everywhere outside when
    ``sealed`` (enemies never leave a room), is stone. ``cleared`` holds the
    crates smashed and the barrels rolled away.
    """

    def __init__(self, room: Room, collected: set[tuple[int, int]], open_groups: set[str],
                 sealed: bool = False, cleared: set[tuple[int, int]] | frozenset = frozenset()):
        self.room, self.sealed = room, sealed
        self.grid = [[self._resolve(c, r, collected, open_groups, cleared) for c in range(COLUMNS)]
                     for r in range(ROWS)]

    def _resolve(self, col: int, row: int, collected: set[tuple[int, int]], open_groups: set[str],
                 cleared: set[tuple[int, int]] | frozenset) -> Tile:
        tile = self.room.tile(col, row)
        if (tile is Tile.SEAL and (col, row) in collected) or (tile in PROPS and (col, row) in cleared):
            return Tile.AIR
        if tile is Tile.GATE and self.room.char(col, row) in open_groups:
            near = [self.room.tile(col, r) for r in (row - 1, row + 1) if 0 <= r < ROWS]
            return Tile.LADDER if Tile.LADDER in near else Tile.AIR
        return tile

    def kind(self, column: int, row: int) -> Tile:
        inside_c, inside_r = 0 <= column < COLUMNS, 0 <= row < ROWS
        if inside_c and inside_r:
            return self.grid[row][column]
        if self.sealed or (not inside_c and not inside_r):
            return Tile.STONE
        if not inside_c:
            side, edge = ("left", self.grid[row][0]) if column < 0 else ("right", self.grid[row][COLUMNS - 1])
        else:
            side, edge = ("up", self.grid[0][column]) if row < 0 else ("down", self.grid[ROWS - 1][column])
        if side not in self.room.exits:
            return Tile.STONE
        if edge in SOLID:
            return Tile.STONE
        return edge if edge in (Tile.PLATFORM, Tile.LADDER) else Tile.AIR


@dataclass(slots=True)
class Player:
    body: Body
    mode: Mode = Mode.STAND
    timer: float = 0.0
    invulnerable: float = 0.0
    fire_held: bool = False
    up_held: bool = False
    anim: float = 0.0
    hit: set[int] = field(default_factory=set)       # enemies struck by the current attack
    cleared: set[int] = field(default_factory=set)   # rolling things she jumped over and is still above
    slide: int = 0                                   # moving sideways across a net to the next column (-1 or 1)


@dataclass(slots=True)
class Enemy:
    ident: int
    kind: Kind
    body: Body
    hp: int
    mode: Mode = Mode.STAND
    timer: float = 0.0
    cooldown: float = 0.0
    throw_timer: float = 0.0
    throws: int = 0
    climb_dir: int = 0
    anim: float = 0.0
    action: str = ""            # what a wind-up leads to: "punch", "leap" or "barrel"
    leap_timer: float = 0.0     # Golems: time until the next leap
    barrel_timer: float = 0.0   # time until the next barrel it rolls or kicks
    hop_timer: float = 0.0      # time until it may hop again
    leap_vx: float = 0.0        # Golems: sideways speed held through a leap (px/s)
    planned_vx: float = 0.0     # Golems: sideways speed of the leap its route calls for (0: aim at Mei Lee)
    route: list[Step] = field(default_factory=list)   # its way to Mei Lee's floor, when it is not on it
    route_timer: float = 0.0    # time until it plans that way again


Pending = tuple[Kind, int, int, float]      # a foe still to appear: kind, column, row, when (room time, s)


@dataclass(slots=True)
class Kept:
    """The foes of a room that keeps them (``Room.persist``), as Mei Lee left it."""

    enemies: list[Enemy]
    pending: list[Pending]


@dataclass(slots=True)
class Follower:
    """A foe on its way into Mei Lee's room from the one she left."""

    enemy: Enemy
    due: float                  # room time when it steps in (s)
    x: float                    # where it steps in: just inside the edge she came through


@dataclass(slots=True)
class Disc:
    """A missile in flight: the Dragon Warden's fireball or a crossbow bolt."""

    x: float
    y: float
    vx: float
    high: bool
    kind: str = "fire"          # "fire" or "bolt"

    def box(self) -> tuple[float, float, float, float]:
        hw, hh = DISC_HALF
        return self.x - hw, self.y - hh, self.x + hw, self.y + hh


@dataclass(slots=True)
class Blade:
    x: float
    y: float
    vx: float

    def box(self) -> tuple[float, float, float, float]:
        return self.x - BLADE_HALF, self.y - BLADE_HALF, self.x + BLADE_HALF, self.y + BLADE_HALF


@dataclass(slots=True)
class GameState:
    """Everything that changes during a game."""

    room: str
    player: Player
    lives: int
    next_life: int
    blows: int = 0                      # taken in this life
    score: int = 0
    phase: Phase = Phase.PLAYING
    phase_timer: float = 0.0
    time: float = 0.0
    room_time: float = 0.0
    enemies: list[Enemy] = field(default_factory=list)
    discs: list[Disc] = field(default_factory=list)
    blades: list[Blade] = field(default_factory=list)
    pending: list[Pending] = field(default_factory=list)
    kept: dict[str, Kept] = field(default_factory=dict)          # rooms that keep their foes, as left
    arriving: list[Follower] = field(default_factory=list)       # foes following Mei Lee into this room
    collected: dict[str, set[tuple[int, int]]] = field(default_factory=dict)
    cleared: dict[str, set[tuple[int, int]]] = field(default_factory=dict)    # crates smashed, barrels rolled
    read: dict[str, set[tuple[int, int]]] = field(default_factory=dict)       # books read
    treasures: dict[str, list[Treasure]] = field(default_factory=dict)        # waiting to be picked up
    barrels: list[RollingBarrel] = field(default_factory=list)
    bursts: list[Burst] = field(default_factory=list)
    charms: int = 0
    pages_read: int = 0
    reading: int | None = None          # the page on screen; the game waits until fire is pressed
    shake: float = 0.0                  # the ground shakes while this lasts (s)
    open_groups: set[str] = field(default_factory=set)
    visited: set[str] = field(default_factory=set)       # rooms Mei Lee has been in, for the map
    warden_defeated: bool = False
    victory_timer: float = 0.0
    vents_set_off: dict[tuple[int, int], float] = field(default_factory=dict)   # vent -> room_time a figure stepped on
    events: list[str] = field(default_factory=list)      # for sound and tests


class Game:
    """Owns the rules for one run."""

    def __init__(self, cfg: Config, rooms: dict[str, Room], start: tuple[str, int, int] | None = None):
        """``start`` (room, column, row) overrides where Mei Lee begins (the level editor's play-test)."""
        self.cfg, self.rooms = cfg, rooms
        self.seals = {key: frozenset(room.positions(Tile.SEAL)) for key, room in rooms.items()}
        self.vents = {key: tuple(room.positions(Tile.VENT)) for key, room in rooms.items()}
        self.gates = {key: room.gates() for key, room in rooms.items()}
        self.books = {key: tuple(room.positions(Marker.BOOK)) for key, room in rooms.items()}
        if start is not None:
            key, col, row = start
        elif cfg.game.start_room:
            if cfg.game.start_room not in rooms:
                raise ValueError(f"unknown start room {cfg.game.start_room!r}")
            key, col, row = cfg.game.start_room, *self._entry_point(rooms[cfg.game.start_room])
        else:
            key, col, row = start_room(rooms)
        self.start = key, col, row                         # where she begins, and begins again after dying
        self.jump_rows = jump_rows(cfg)
        self.state = GameState(key, Player(self._start_body()), cfg.game.lives, cfg.game.extra_life_every,
                               collected={k: set() for k in rooms}, cleared={k: set() for k in rooms},
                               read={k: set() for k in rooms},
                               treasures={k: self._placed_treasures(r) for k, r in rooms.items()})
        self._ident = 0
        self._enter_room()

    def _start_body(self) -> Body:
        _, col, row = self.start
        p, y = self.cfg.player, float((row + 1) * TILE)
        return Body(ladder_x(col), y, p.width / 2, float(p.height), grounded=True, apex=y)

    @staticmethod
    def _placed_treasures(room: Room) -> list[Treasure]:
        kinds = {Marker.PEACH: Loot.PEACH, Marker.CHARM: Loot.CHARM}
        return [Treasure(kinds[m], treasure_body(ladder_x(c), (r + 1) * TILE - 1.0)) for m, c, r in room.markers
                if m in kinds]

    @staticmethod
    def _entry_point(room: Room) -> tuple[int, int]:
        """A standing place for a test start: the first floor tile with room above."""
        for row in range(ROWS - 2, 3, -1):
            for col in range(2, COLUMNS - 2):
                if room.tile(col, row + 1) in SOLID | {Tile.PLATFORM} and all(
                        room.tile(c, r) not in SOLID for r in range(row - 3, row + 1) for c in (col - 1, col, col + 1)):
                    return col, row
        return COLUMNS // 2, ROWS - 2

    # --------------------------------------------------------------- queries
    @property
    def room(self) -> Room:
        return self.rooms[self.state.room]

    def seals_left(self, key: str | None = None) -> int:
        key = key or self.state.room
        return len(self.seals[key] - self.state.collected[key])

    def blows_left(self) -> int:
        """Blows Mei Lee can still take in this life."""
        return max(0, self.cfg.game.blows_per_life - self.state.blows)

    def dying(self) -> bool:
        """Mei Lee has taken the last blow of this life (and lies there for a moment yet)."""
        return not self.blows_left() and not self.state.warden_defeated

    def vent_since(self, vent: tuple[int, int]) -> float | None:
        """Time since a figure set the vent off, or None while it rests."""
        start = self.state.vents_set_off.get(vent)
        return None if start is None else self.state.room_time - start

    def vent_burning(self, vent: tuple[int, int]) -> bool:
        """The flame burns from ``vent_delay`` after a figure stepped over the vent, for ``vent_active``."""
        since, hz = self.vent_since(vent), self.cfg.hazards
        return since is not None and hz.vent_delay <= since < hz.vent_delay + hz.vent_active

    def flame_box(self, column: int, row: int) -> tuple[float, float, float, float]:
        return column * TILE + 1, (row - self.cfg.hazards.vent_height) * TILE, column * TILE + 7, row * TILE

    def player_vulnerable(self) -> bool:
        p, s = self.state.player, self.state
        return (p.mode is not Mode.DOWN and p.invulnerable <= 0 and s.phase is Phase.PLAYING
                and not s.warden_defeated)

    # ---------------------------------------------------------------- update
    def update(self, controls: Controls, dt: float) -> None:
        s = self.state
        dt *= self.cfg.timing.game_speed
        s.events.clear()
        pressed = controls.fire and not s.player.fire_held
        jump = controls.up and not s.player.up_held
        s.player.fire_held, s.player.up_held = controls.fire, controls.up
        if s.phase is not Phase.PLAYING:
            s.phase_timer += dt
            return
        if s.reading is not None:
            if pressed:
                s.reading = None
                s.events.append("page")
            return
        s.time += dt
        s.room_time += dt
        s.shake = max(0.0, s.shake - dt)
        self._update_player(controls, pressed, jump, dt)
        if s.phase is not Phase.PLAYING:
            return
        self._update_blades(dt)
        self._update_barrels(dt)
        self._spawn_enemies()
        self._followers_arrive()
        for enemy in s.enemies:
            self._update_enemy(enemy, dt)
        self._update_discs(dt)
        self._update_treasures(dt)
        self._update_vents(dt)
        self._player_hazards()
        self._collect_seals()
        self._collect_treasures()
        self._read_books()
        self._use_exits()
        s.bursts = [burst for burst in s.bursts if s.time - burst.born < BURST_LIFE]
        if s.warden_defeated:
            s.victory_timer += dt
            if s.victory_timer >= self.cfg.game.victory_delay:
                s.phase, s.phase_timer = Phase.VICTORY, 0.0
                s.events.append("victory")

    # ------------------------------------------------------------------ Mei Lee
    def _physics(self, body: Body, dt: float, view: RoomView | None = None):
        p = self.cfg.player
        return move(body, view or self.view, dt, p.gravity, p.max_fall)

    def _update_player(self, c: Controls, pressed: bool, jump: bool, dt: float) -> None:
        p, b, pc = self.state.player, self.state.player.body, self.cfg.player
        p.invulnerable = max(0.0, p.invulnerable - dt)
        h = c.horizontal
        if (p.mode not in (Mode.CLIMB, Mode.DOWN) and b.half_width < pc.width / 2
                and not self._widen(b, pc.width / 2) and ladder_overlaps(self.view, b)):
            p.mode, b.vx, b.vy = Mode.CLIMB, 0.0, 0.0      # still in a shaft: back on the ladder
        if p.mode is Mode.DOWN:
            self._player_down(dt)
            return
        if p.mode is Mode.CLIMB:
            self._player_climb(c, dt)
            return
        if p.mode is Mode.PUNCH:
            self._player_punch(dt)
            return
        if p.mode is Mode.KICK:
            self._player_strikes(self._attack_box("kick"), self.cfg.combat.kick_damage)
            result = self._physics(b, dt)
            p.anim += dt
            if result.landed or b.grounded:
                p.mode, p.timer, b.vx = Mode.RECOVER, self.cfg.combat.kick_recover, 0.0
                self._check_fall(result.fall)
            return
        if p.mode is Mode.RECOVER:
            p.timer -= dt
            b.vx = 0.0
            self._physics(b, dt)
            if p.timer <= 0:
                p.mode = Mode.STAND
            return
        if p.mode is Mode.AIR:
            if c.up and ladder_overlaps(self.view, b):
                self._start_climb()
                return
            if pressed:
                self._start_kick(h)
                return
            if h:
                b.vx, b.facing = h * pc.air_speed, h
            p.anim += dt
            result = self._physics(b, dt)
            if result.landed:
                p.mode = Mode.STAND
                self._check_fall(result.fall)
            return

        # On the ground: STAND, RUN or DUCK.
        if not b.grounded:
            self._set_height(pc.height)
            p.mode = Mode.AIR
            self._physics(b, dt)
            return
        if pressed:
            if h:
                self._start_kick(h)
                return
            if p.mode is not Mode.DUCK:
                self._start_punch()
                return
        if c.up and p.mode is not Mode.DUCK and ladder_overlaps(self.view, b):
            self._start_climb()
            return
        if jump and p.mode is not Mode.DUCK:
            b.vy, b.vx, b.grounded, b.apex = -pc.jump_speed, h * pc.run_speed, False, b.y
            if h:
                b.facing = h
            p.mode, p.anim = Mode.AIR, 0.0
            self.state.events.append("jump")
        elif c.down and p.mode is not Mode.DUCK and ladder_below(self.view, b):
            self._start_climb()
            return
        elif c.down:
            p.mode, b.vx = Mode.DUCK, 0.0
            self._set_height(pc.duck_height)
        elif p.mode is Mode.DUCK and not fits(b, self.view, pc.height):
            b.vx = 0.0
        else:
            self._set_height(pc.height)
            b.vx = h * pc.run_speed
            if h:
                b.facing = h
                p.anim += dt
            p.mode = Mode.RUN if h else Mode.STAND
        result = self._physics(b, dt)
        if result.landed:
            self._check_fall(result.fall)

    def _set_height(self, height: float) -> None:
        self.state.player.body.height = float(height)

    def _widen(self, body: Body, half_width: float, view: RoomView | None = None) -> bool:
        """Take back the full width after climbing, if it fits here."""
        narrow = body.half_width
        body.half_width = half_width
        if fits(body, view or self.view):
            return True
        body.half_width = narrow
        return False

    def _start_climb(self) -> None:
        p, b = self.state.player, self.state.player.body
        self._set_height(self.cfg.player.height)
        p.mode, b.vx, b.vy = Mode.CLIMB, 0.0, 0.0
        b.x = ladder_x(b.column)
        b.half_width = self.cfg.player.climb_width / 2

    def _player_climb(self, c: Controls, dt: float) -> None:
        p, b, pc = self.state.player, self.state.player.body, self.cfg.player
        b.vx = b.vy = 0.0
        h = c.horizontal
        if p.slide:                                       # finish a move to the next net column first
            if self._climb_sideways(b, p.slide, pc.climb_speed * dt):
                p.anim += dt
                if abs(b.x - ladder_x(b.column)) < EPS_X:
                    p.slide = 0
                return
            p.slide = 0
        if h:
            level = floor_beside(self.view, b, h, pc.step_off_snap)
            if level is not None:
                b.y, b.facing, b.grounded, b.apex = level, h, True, level
                p.mode = Mode.RUN
                return
            if self._climb_sideways(b, h, pc.climb_speed * dt):
                p.anim += dt
                p.slide = 0 if abs(b.x - ladder_x(b.column)) < EPS_X else h
                return
        direction = int(c.down) - int(c.up)
        if not direction:
            return
        p.anim += dt
        result = climb(b, self.view, direction * pc.climb_speed * dt)
        if result.blocked and direction < 0:              # a ceiling over this net column: slide to an open one
            above = math.floor((b.top - EPS) / TILE)
            for side in (-1, 1):
                col = b.column + side
                if (self.view.kind(col, above) in (Tile.LADDER, Tile.AIR)
                        and self._climb_sideways(b, side, pc.climb_speed * dt)):
                    p.slide = side
                    break
        if result.stepped_off:
            p.mode, b.grounded, b.apex = Mode.STAND, True, b.y
        elif result.fell:
            p.mode, b.grounded, b.apex = Mode.AIR, False, b.y

    def _climb_sideways(self, b: Body, h: int, step: float) -> bool:
        """Across a wide net: move to the next climbable column if it holds the whole body."""
        centre = ladder_x(b.column)
        target_col = b.column + h if (b.x - centre) * h >= -EPS_X else b.column
        if not all(self.view.kind(target_col, r) is Tile.LADDER for r in b.rows()):
            return False
        target = ladder_x(target_col)
        b.x = min(b.x + step, target) if h > 0 else max(b.x - step, target)
        return True

    def _start_punch(self) -> None:
        p = self.state.player
        p.mode, p.timer, p.anim = Mode.PUNCH, self.cfg.combat.punch_time, 0.0
        p.body.vx = 0.0
        p.hit.clear()
        self.state.events.append("punch")

    def _player_punch(self, dt: float) -> None:
        p, cb = self.state.player, self.cfg.combat
        p.timer -= dt
        p.anim += dt
        p.body.vx = 0.0
        if cb.punch_time * 0.2 <= p.timer <= cb.punch_time * 0.75:
            box = self._attack_box("punch")
            self._player_strikes(box, cb.punch_damage)
            self._strike_props((box[0], box[1], box[2], p.body.y - 1))       # low enough for a crate
        self._physics(p.body, dt)
        if p.timer <= 0:
            p.mode = Mode.STAND

    def _start_kick(self, h: int) -> None:
        p, b, cb = self.state.player, self.state.player.body, self.cfg.combat
        self._set_height(self.cfg.player.height)
        if h:
            b.facing = h
        b.vx = b.facing * cb.kick_speed
        if b.grounded:
            b.vy, b.grounded, b.apex = -cb.kick_lift, False, b.y
        p.mode, p.anim = Mode.KICK, 0.0
        p.hit.clear()
        self.state.events.append("kick")

    def _attack_box(self, kind: str) -> tuple[float, float, float, float]:
        b, cb = self.state.player.body, self.cfg.combat
        f = b.facing
        if kind == "punch":
            x0 = b.x + f * b.half_width
            x1 = x0 + f * cb.punch_reach
            y0, y1 = b.y - b.height * 0.85, b.y - b.height * 0.45
        else:
            x0, x1 = b.x, b.x + f * (b.half_width + cb.kick_reach)
            y0, y1 = b.y - b.height * 0.65, b.y - 2
        return min(x0, x1), y0, max(x0, x1), y1

    def _player_strikes(self, box: tuple[float, float, float, float], damage: int) -> None:
        p = self.state.player
        for enemy in self.state.enemies:
            if enemy.ident in p.hit or enemy.mode in (Mode.DOWN, Mode.DEFEATED, Mode.STATUE):
                continue
            if overlaps(box, enemy.body.box()):
                p.hit.add(enemy.ident)
                self._damage_enemy(enemy, damage, p.body.facing)
        if p.mode is Mode.KICK:
            self._strike_props(box)

    def _check_fall(self, fall: float) -> None:
        if fall > self.cfg.player.hurt_fall and self.player_vulnerable():
            self._hurt_player(None, "fall")

    def _hurt_player(self, source_x: float | None, cause: str) -> None:
        s, p, cb = self.state, self.state.player, self.cfg.combat
        b = p.body
        if s.charms > 0:                                  # a paper charm takes the blow instead
            s.charms -= 1
            p.invulnerable = self.cfg.items.charm_grace
            s.bursts.append(Burst("charm", b.x, b.y - b.height / 2, s.time))
            s.events += ["charm", cause]
            return
        s.blows += 1
        s.events += ["hurt", cause]
        if self.dying():
            s.lives -= 1
            s.events.append("death")
        self._set_height(self.cfg.player.height)
        direction = (1 if b.x >= source_x else -1) if source_x is not None else -b.facing
        p.mode, p.timer, p.anim = Mode.DOWN, cb.down_time, 0.0
        b.vx = direction * cb.knockback
        if b.grounded:
            b.vy, b.grounded, b.apex = -60.0, False, b.y

    def _player_down(self, dt: float) -> None:
        s, p = self.state, self.state.player
        b = p.body
        p.timer -= dt
        p.anim += dt
        b.vx *= max(0.0, 1.0 - FRICTION * dt)
        self._physics(b, dt)
        if p.timer <= 0 and b.grounded:
            if self.dying():
                if s.lives <= 0:
                    s.phase, s.phase_timer = Phase.GAME_OVER, 0.0
                    s.events.append("game over")
                else:
                    self._begin_again()
                return
            p.mode, b.vx = Mode.STAND, 0.0
            p.invulnerable = self.cfg.combat.invulnerable_time

    def _begin_again(self) -> None:
        """A new life, back where Mei Lee began. Seals, gates, score and treasures stay as they are."""
        s = self.state
        self._leave_room("", self.start[0])                # rooms that keep their foes keep them; nobody follows
        s.blows, s.room = 0, self.start[0]
        s.player = Player(self._start_body(), invulnerable=self.cfg.combat.invulnerable_time,
                          fire_held=s.player.fire_held, up_held=s.player.up_held)
        s.events.append("room")
        self._enter_room()

    # ------------------------------------------------------------- scoring
    def _add_score(self, points: int) -> None:
        s = self.state
        s.score += points
        while s.score >= s.next_life:
            s.lives += 1
            s.next_life += self.cfg.game.extra_life_every
            s.events.append("extra life")

    def _collect_seals(self) -> None:
        b = self.state.player.body
        box = b.box()
        for row in b.rows():
            for col in b.columns():
                if self.view.kind(col, row) is Tile.SEAL and overlaps(box, tile_box(col, row, 1)):
                    self._collect(col, row)

    def _collect(self, col: int, row: int) -> None:
        s = self.state
        s.collected[s.room].add((col, row))
        self._add_score(self.cfg.score.seal)
        s.events.append("seal")
        if not self.seals_left():
            for group in sorted(self.room.unlocks - s.open_groups):
                if all(not self.seals_left(k) for k, r in self.rooms.items() if group in r.unlocks):
                    s.open_groups.add(group)
                    self._add_score(self.cfg.score.gate)
                    s.events.append("gate")
        self._build_views()

    # ------------------------------------------------------ things to find
    def _strike_props(self, box: tuple[float, float, float, float]) -> None:
        """A blow that reaches a crate smashes it; one that reaches a barrel sends it rolling."""
        x0, y0, x1, y1 = box
        for row in range(max(0, math.floor(y0 / TILE)), min(ROWS - 1, math.floor((y1 - EPS) / TILE)) + 1):
            for col in range(max(0, math.floor(x0 / TILE)), min(COLUMNS - 1, math.floor((x1 - EPS) / TILE)) + 1):
                tile = self.view.kind(col, row)
                if tile is Tile.CRATE:
                    self._smash_crate(col, row)
                elif tile is Tile.BARREL:
                    self._roll_barrel(col, row, self.state.player.body.facing)
        s, ic = self.state, self.cfg.items
        for barrel in s.barrels:                          # a Golem's barrel, struck: back it goes
            if barrel.hostile and overlaps(box, barrel.body.box()):
                barrel.hostile, barrel.timer = False, ic.barrel_time
                barrel.hit.clear()
                barrel.body.vx = s.player.body.facing * ic.barrel_speed
                self._add_score(self.cfg.score.hit)
                s.events += ["roll", "deflect"]

    def _smash_crate(self, col: int, row: int, by_player: bool = True) -> None:
        s, ic = self.state, self.cfg.items
        s.cleared[s.room].add((col, row))
        self._build_views()
        if by_player:
            self._add_score(self.cfg.score.crate)
        s.events.append("smash")
        x, y = ladder_x(col), float((row + 1) * TILE)
        s.bursts.append(Burst("splinters", x, y - TILE / 2, s.time))
        loot = crate_holds(s.room, col, row, ic)
        if loot is not None:
            body = treasure_body(x, y)
            body.vy, body.apex = -ic.treasure_pop, y
            s.treasures[s.room].append(Treasure(loot, body, falls=True, born=s.time))

    def _roll_barrel(self, col: int, row: int, direction: int, hostile: bool = False) -> None:
        s, ic = self.state, self.cfg.items
        s.cleared[s.room].add((col, row))
        self._build_views()
        speed = self.cfg.enemies.golem_barrel_speed if hostile else ic.barrel_speed
        body = barrel_body(ladder_x(col), float((row + 1) * TILE), direction, speed)
        s.barrels.append(RollingBarrel(body, ic.barrel_time, hostile=hostile))
        s.events.append("roll")

    def _update_barrels(self, dt: float) -> None:
        s, pc = self.state, self.cfg.player
        for barrel in list(s.barrels):
            b = barrel.body
            speed = b.vx
            result = move(b, self.view, dt, pc.gravity, pc.max_fall)
            barrel.spin += speed * dt / b.half_width
            barrel.timer -= dt
            if not -TILE <= b.x <= FIELD_W + TILE or b.y > FIELD_H + 2 * TILE:
                s.barrels.remove(barrel)                       # rolled out of the room
                continue
            if result.hit_wall:
                ahead = math.floor((b.x + math.copysign(b.half_width + 1, speed)) / TILE)
                for row in b.rows():
                    tile = self.view.kind(ahead, row)
                    if tile is Tile.CRATE:
                        self._smash_crate(ahead, row)
                    elif tile is Tile.BARREL:
                        self._roll_barrel(ahead, row, 1 if speed > 0 else -1, barrel.hostile)
                self._burst_barrel(barrel)
                continue
            b.vx = speed
            stopped = barrel.timer <= 0 or self._hazard_boxes(b)
            if barrel.hostile:
                if self._run_over(b):
                    self._hurt_player(b.x, "barrel")
                    stopped = True
                if stopped:
                    self._burst_barrel(barrel)
                continue
            for enemy in s.enemies:
                if enemy.ident in barrel.hit or enemy.mode in (Mode.DOWN, Mode.DEFEATED):
                    continue
                if overlaps(b.box(), enemy.body.box()):
                    barrel.hit.add(enemy.ident)
                    direction = 1 if speed > 0 else -1
                    if enemy.kind is Kind.WARDEN:
                        self._damage_enemy(enemy, self.cfg.items.barrel_damage, direction)
                        stopped = True
                    else:
                        self._damage_enemy(enemy, enemy.hp, direction)
            if stopped:
                self._burst_barrel(barrel)

    def _burst_barrel(self, barrel: RollingBarrel) -> None:
        s = self.state
        s.barrels.remove(barrel)
        s.bursts.append(Burst("staves", barrel.body.x, barrel.body.y - barrel.body.height / 2, s.time))
        s.events.append("burst")

    def _update_treasures(self, dt: float) -> None:
        s, pc = self.state, self.cfg.player
        treasures = s.treasures[s.room]
        for treasure in list(treasures):
            if treasure.falls:
                move(treasure.body, self.view, dt, pc.gravity, pc.max_fall)
                if treasure.body.y > FIELD_H + 2 * TILE:
                    treasures.remove(treasure)                 # fell out of the room

    def _collect_treasures(self) -> None:
        s, sc, ic = self.state, self.cfg.score, self.cfg.items
        box = s.player.body.box()
        treasures = s.treasures[s.room]
        for treasure in list(treasures):
            if not overlaps(box, treasure.body.box()):
                continue
            treasures.remove(treasure)
            x, y = treasure.body.x, treasure.body.y - treasure.body.height
            s.bursts.append(Burst("sparkle", x, y, s.time))
            s.events.append("treasure")
            if treasure.kind is Loot.COINS:
                self._add_score(sc.coins)
                s.bursts.append(Burst("points", x, y, s.time, sc.coins))
            elif treasure.kind is Loot.PEACH:
                s.lives += 1
                s.events.append("extra life")
            elif s.charms < ic.charms_max:
                s.charms += 1
            else:
                self._add_score(sc.treasure_spare)
                s.bursts.append(Burst("points", x, y, s.time, sc.treasure_spare))

    def _read_books(self) -> None:
        """Touching a book Mei Lee has not read yet opens the next page of the chronicle."""
        s, p = self.state, self.state.player
        if p.mode is Mode.DOWN:
            return
        box = p.body.box()
        for col, row in self.books[s.room]:
            if (col, row) in s.read[s.room]:
                continue
            if overlaps(box, (col * TILE + 1, (row - 1) * TILE, col * TILE + TILE - 1, (row + 1) * TILE)):
                s.read[s.room].add((col, row))
                s.reading, s.pages_read = s.pages_read, s.pages_read + 1
                self._add_score(self.cfg.score.book)
                s.events.append("book")
                return

    # ------------------------------------------------------------- hazards
    def _hazard_boxes(self, body: Body) -> bool:
        """Whether spikes, flames or blades touch the body."""
        box = body.box()
        for row in range(body.rows().start - 1, body.rows().stop + 1):
            for col in body.columns():
                tile = self.view.kind(col, row)
                if tile is Tile.SPIKES and overlaps(box, (col * TILE + 1, row * TILE + SPIKE_INSET,
                                                          col * TILE + 7, row * TILE + TILE)):
                    return True
        for col, row in self.vents[self.state.room]:
            if self.vent_burning((col, row)) and overlaps(box, self.flame_box(col, row)):
                return True
        return any(overlaps(box, blade.box()) for blade in self.state.blades)

    def _update_vents(self, dt: float) -> None:
        """Any figure over a resting vent sets it off; one that has burnt out and rested is ready again."""
        s, hz = self.state, self.cfg.hazards
        bodies = [s.player.body] + [e.body for e in s.enemies if e.mode not in (Mode.STATUE, Mode.DEFEATED)]
        boxes = [body.box() for body in bodies]
        for col, row in self.vents[s.room]:
            since = self.vent_since((col, row))
            if since is not None and since >= hz.vent_delay + hz.vent_active + hz.vent_rest:
                del s.vents_set_off[col, row]
                since = None
            if since is None and any(overlaps(box, self.flame_box(col, row)) for box in boxes):
                s.vents_set_off[col, row] = s.room_time
            elif since is not None and since - dt < hz.vent_delay <= since:
                s.events.append("flame")

    def _player_hazards(self) -> None:
        if self.player_vulnerable() and self._hazard_boxes(self.state.player.body):
            self._hurt_player(None, "hazard")

    def _update_blades(self, dt: float) -> None:
        for blade in self.state.blades:
            nx = blade.x + blade.vx * dt
            lead = math.floor((nx + math.copysign(BLADE_HALF, blade.vx)) / TILE)
            row = math.floor(blade.y / TILE)
            if (is_solid(self.enemy_view, lead, row) or not supports(self.enemy_view, lead, row + 1)
                    or not BLADE_HALF <= nx <= FIELD_W - BLADE_HALF
                    or self._low_ahead(lead, row, 1 if blade.vx > 0 else -1)):
                blade.vx = -blade.vx
            else:
                blade.x = nx

    def _low_ahead(self, col: int, row: int, direction: int) -> bool:
        """A ceiling too low to jump under on the blade's way, within ``hazards.blade_clearance`` tiles."""
        for c in range(col, col + direction * (self.cfg.hazards.blade_clearance + 1), direction):
            if not 0 <= c < COLUMNS or is_solid(self.enemy_view, c, row) or not supports(self.enemy_view, c, row + 1):
                return False                               # its way ends here, under an open sky
            if not headroom(self.view, c, row, self.jump_rows):
                return True
        return False

    # ------------------------------------------------------------- enemies
    def _spawn_enemies(self) -> None:
        s = self.state
        due = [entry for entry in s.pending if entry[3] <= s.room_time]
        for kind, col, row, _ in due:
            s.pending.remove((kind, col, row, _))
            if kind is Kind.WARDEN and s.warden_defeated:
                continue
            s.enemies.append(self._new_enemy(kind, col, row))
            s.events.append("enemy")

    def _new_enemy(self, kind: Kind, col: int, row: int) -> Enemy:
        hw, height = SIZES[kind]
        self._ident += 1
        body = Body(ladder_x(col), float((row + 1) * TILE), hw, height, grounded=True)
        body.apex = body.y
        body.facing = 1 if self.state.player.body.x >= body.x else -1
        enemy = Enemy(self._ident, kind, body, self._max_hp(kind))
        enemy.throw_timer = (self.cfg.enemies.archer_shoot_every / 2 if kind in (Kind.ARCHER, Kind.CHARIOT)
                             else self.cfg.enemies.warden_throw_every)
        enemy.barrel_timer = self.cfg.enemies.golem_barrel_every / 2 if kind is Kind.GOLEM else 0.0
        enemy.leap_timer = self.cfg.enemies.golem_leap_every / 2
        if kind is Kind.GOLEM and self.cfg.enemies.golem_statues:
            enemy.mode = Mode.STATUE
        return enemy

    def _max_hp(self, kind: Kind) -> int:
        e = self.cfg.enemies
        return {Kind.CROW: e.crow_hp, Kind.GOLEM: e.golem_hp, Kind.WARDEN: e.warden_hp, Kind.ARCHER: e.archer_hp,
                Kind.CHARIOT: e.chariot_hp}[kind]

    def _damage_enemy(self, enemy: Enemy, damage: int, direction: int) -> None:
        s, sc, ec = self.state, self.cfg.score, self.cfg.enemies
        enemy.hp -= damage
        enemy.anim = 0.0
        if enemy.hp > 0:
            self._add_score(sc.hit)
            s.events.append("hit")
            enemy.mode, enemy.timer = Mode.STAGGER, ec.stagger_time
            enemy.body.vx = direction * self.cfg.combat.knockback
            if enemy.kind is Kind.WARDEN and enemy.hp < ec.chariot_call * ec.warden_hp:
                self._call_chariot()
            return
        s.events.append("knockdown")
        enemy.body.vx = 0.0
        if enemy.kind is Kind.WARDEN:
            enemy.mode = Mode.DEFEATED
            s.warden_defeated = True
            s.discs.clear()
            self._add_score(sc.warden_down)
            return
        enemy.mode, enemy.timer = Mode.DOWN, ec.down_time
        self._add_score({Kind.CROW: sc.crow_down, Kind.ARCHER: sc.archer_down,
                         Kind.CHARIOT: sc.chariot_down}.get(enemy.kind, sc.golem_down))

    def _update_enemy(self, enemy: Enemy, dt: float) -> None:
        b = enemy.body
        enemy.anim += dt
        enemy.cooldown = max(0.0, enemy.cooldown - dt)
        enemy.leap_timer = max(0.0, enemy.leap_timer - dt)
        enemy.barrel_timer = max(0.0, enemy.barrel_timer - dt)
        enemy.hop_timer = max(0.0, enemy.hop_timer - dt)
        enemy.route_timer = max(0.0, enemy.route_timer - dt)
        if enemy.mode is Mode.STATUE:
            self._statue_watch(enemy)
            return
        if enemy.mode in (Mode.DOWN, Mode.STAGGER, Mode.WINDUP, Mode.STRIKE):
            enemy.timer -= dt
            b.vx = b.vx * max(0.0, 1.0 - FRICTION * dt) if enemy.mode is Mode.STAGGER else 0.0
            self._physics(b, dt, self.enemy_view)
            if enemy.timer > 0:
                return
            if enemy.mode is Mode.WINDUP:
                if enemy.action == "leap":
                    self._golem_leap(enemy)
                    return
                if enemy.action == "barrel":
                    self._golem_release(enemy)
                else:
                    self._enemy_strike(enemy)
                enemy.mode, enemy.timer, enemy.anim = Mode.STRIKE, STRIKE_SHOW_TIME, 0.0
                return
            if enemy.mode is Mode.DOWN:
                enemy.hp = self._max_hp(enemy.kind)
            enemy.mode = Mode.STAND
            return
        if enemy.mode is Mode.DEFEATED:
            b.vx = 0.0
            self._physics(b, dt, self.enemy_view)
            return
        if enemy.mode is Mode.CLIMB:
            self._enemy_climb(enemy, dt)
        elif enemy.mode is Mode.AIR:                      # a leap or a hop: it keeps its sideways speed
            b.vx = enemy.leap_vx
            result = self._physics(b, dt, self.enemy_view)
            if result.landed or b.grounded:
                if enemy.kind is Kind.GOLEM:
                    self._golem_lands(enemy)
                else:
                    enemy.mode, enemy.anim, b.vx = Mode.STAND, 0.0, 0.0
        else:
            if b.grounded and self._dodge_blade(enemy):
                pass
            elif b.grounded:
                if enemy.kind is Kind.WARDEN:
                    self._warden_think(enemy, dt)
                elif enemy.kind is Kind.ARCHER:
                    self._archer_think(enemy, dt)
                elif enemy.kind is Kind.CHARIOT:
                    self._chariot_think(enemy, dt)
                elif enemy.kind is Kind.GOLEM:
                    self._golem_think(enemy)
                else:
                    self._fighter_think(enemy)
            else:
                b.vx = 0.0
            self._physics(b, dt, self.enemy_view)
        if enemy.kind is not Kind.WARDEN and self._hazard_boxes(b):
            enemy.mode, enemy.timer, enemy.anim, b.vx = Mode.DOWN, self.cfg.enemies.down_time, 0.0, 0.0
            self.state.events.append("knockdown")

    def _statue_watch(self, enemy: Enemy) -> None:
        """A Golem statue wakes when Mei Lee comes past it on its floor, or close above or below."""
        e, b, p = self.cfg.enemies, enemy.body, self.state.player.body
        if abs(p.x - b.x) <= e.golem_wake_range and abs(p.y - b.y) <= e.golem_wake_height:
            enemy.mode, enemy.timer, enemy.anim = Mode.STAGGER, e.golem_wake_time, 0.0
            b.facing = 1 if p.x >= b.x else -1
            enemy.leap_timer = self.cfg.enemies.golem_leap_every / 2
            self.state.events.append("awaken")

    def _walk(self, enemy: Enemy, direction: int, speed: float, drop: bool = False) -> None:
        """Walk on, but never into spikes or a wall, nor off a ledge unless ``drop``.

        A Crow, an archer or the Warden that finds the way barred kicks a barrel in its path at Mei
        Lee, or hops over what is in the way (a crate, a barrel, a step, a gap or spikes) when a hop
        lands it safely further on.
        """
        b, view = enemy.body, self.enemy_view
        b.facing = direction
        probe = math.floor((b.x + direction * (b.half_width + 1)) / TILE)
        row = round(b.y / TILE)
        head = math.floor((b.top + EPS) / TILE)
        if ((not drop and not supports(view, probe, row)) or view.kind(probe, row - 1) is Tile.SPIKES
                or any(is_solid(view, probe, r) for r in range(head, row))):
            b.vx, enemy.mode = 0.0, Mode.STAND
            if enemy.kind in HOPPERS and not self._kick_barrel(enemy, direction, probe, row - 1):
                self._hop(enemy, direction)
        elif self._flame_ahead(enemy, direction) or self._blade_ahead(enemy, direction):
            b.vx, enemy.mode = 0.0, Mode.STAND                     # wait for the flame to go out, or the blade
        else:
            b.vx, enemy.mode = direction * speed, Mode.RUN

    def _kick_barrel(self, enemy: Enemy, direction: int, col: int, row: int) -> bool:
        """A standing barrel in the way, with Mei Lee beyond it on this floor: send it rolling at her."""
        b, pb = enemy.body, self.state.player.body
        if abs(pb.y - b.y) > SAME_LEVEL or (pb.x - b.x) * direction <= 0 or not self.player_vulnerable():
            return False
        return self._kick_aside(enemy, direction, col, row)

    def _kick_aside(self, enemy: Enemy, direction: int, col: int, row: int) -> bool:
        """Send a standing barrel in the way rolling on ahead (a Golem rolls it, the rest kick it)."""
        e = self.cfg.enemies
        every = e.golem_barrel_every if enemy.kind is Kind.GOLEM else e.kick_every
        if self.enemy_view.kind(col, row) is not Tile.BARREL or every <= 0 or enemy.barrel_timer > 0:
            return False
        self._roll_barrel(col, row, direction, hostile=True)
        enemy.barrel_timer = every
        enemy.body.facing, enemy.body.vx = direction, 0.0
        enemy.mode, enemy.timer, enemy.anim = Mode.STRIKE, STRIKE_SHOW_TIME * 2, 0.0
        enemy.action = "barrel" if enemy.kind is Kind.GOLEM else "kick"
        if enemy.kind is not Kind.GOLEM:
            self.state.events.append("kick")
        return True

    def _vent_hot(self, col: int, row: int) -> bool:
        """The vent has been set off and not burnt out yet: a foe waits for it to go out before stepping on."""
        since = self.vent_since((col, row))
        hz = self.cfg.hazards
        return since is not None and since < hz.vent_delay + hz.vent_active

    def _flame_ahead(self, enemy: Enemy, direction: int) -> bool:
        """A step on would take the foe into a burning flame that does not touch it yet."""
        b = enemy.body
        here, ahead = b.box(), (b.left + direction * 2, b.top, b.right + direction * 2, b.y)
        return any(self._vent_hot(col, row) and overlaps(ahead, self.flame_box(col, row))
                   and not overlaps(here, self.flame_box(col, row)) for col, row in self.vents[self.state.room])

    def _blades_near(self, enemy: Enemy, reach: float) -> list[tuple[Blade, int]]:
        """Blades on the foe's floor no further than ``reach`` from it, with the side each is on."""
        b, near = enemy.body, []
        for blade in self.state.blades:
            _, top, _, bottom = blade.box()
            if top < b.y and bottom > b.top and abs(blade.x - b.x) - b.half_width - BLADE_HALF <= reach:
                near.append((blade, 1 if blade.x > b.x else -1))
        return near

    def _blade_ahead(self, enemy: Enemy, direction: int) -> bool:
        """A blade close ahead slides on the way the foe is going: it would only catch up with it."""
        return any(side == direction and blade.vx * direction > 0
                   for blade, side in self._blades_near(enemy, self.cfg.enemies.blade_wary))

    def _dodge_blade(self, enemy: Enemy) -> bool:
        """A blade comes sliding at the foe: hop or leap over it, or back away. False when none comes."""
        e, b = self.cfg.enemies, enemy.body
        if enemy.kind in (Kind.WARDEN, Kind.CHARIOT):
            return False                                         # flames and blades cannot hurt these
        wary = e.blade_wary + (self.cfg.hazards.blade_speed * e.golem_crouch if enemy.kind is Kind.GOLEM else 0)
        coming = [side for blade, side in self._blades_near(enemy, wary) if blade.vx * side < 0]
        if not coming:
            return False
        side = coming[0]
        b.facing = side
        if enemy.kind in HOPPERS and self._hop(enemy, side):
            return True
        if enemy.kind is Kind.GOLEM and enemy.leap_timer <= 0:
            planner = self.planner(enemy.kind)
            here = planner.foothold(b.x, b.y)
            if here is not None and planner.hop(here, side * e.golem_speed, e.golem_jump):
                enemy.planned_vx = side * e.golem_speed
                self._begin(enemy, "leap", e.golem_crouch)
                return True
        speed = {Kind.CROW: e.crow_speed, Kind.GOLEM: e.golem_speed, Kind.ARCHER: e.archer_speed}[enemy.kind]
        self._walk(enemy, -side, speed)
        b.facing = side
        return True

    # ------------------------------------------------------------- routes
    def _moves(self, kind: Kind) -> Moves:
        """What this kind of foe can do on its way to Mei Lee."""
        e, p = self.cfg.enemies, self.cfg.player
        hw, height = SIZES[kind]
        if kind is Kind.GOLEM:
            n = max(1, e.golem_leap_choices)
            speeds = [e.golem_speed + (e.golem_leap_speed - e.golem_speed) * i / max(1, n - 1) for i in range(n)]
            return Moves(hw, height, e.golem_speed, p.gravity, p.max_fall,
                         hops=tuple((v, e.golem_jump) for v in speeds), leap=True,
                         hop_pause=e.golem_crouch + e.golem_leap_every / 2, drop=ROWS,
                         kick=e.golem_barrel_every / 2 if e.golem_barrel_every > 0 else 0.0)
        speed = {Kind.CROW: e.crow_speed, Kind.ARCHER: e.archer_speed, Kind.WARDEN: e.warden_speed}[kind]
        return Moves(hw, height, speed, p.gravity, p.max_fall, hops=((e.hop_speed, e.hop_jump),),
                     hop_pause=e.hop_every / 2, hop_drop=e.hop_drop, drop=e.hop_drop,
                     climb_speed=e.crow_climb if kind is Kind.CROW else 0.0, climb_width=p.climb_width,
                     kick=e.kick_every / 2 if e.kick_every > 0 else 0.0)

    def planner(self, kind: Kind) -> Planner:
        """The ways this kind of foe can take in the room as it is now."""
        work = self.cfg.enemies.route_work
        if self._work_time != self.state.time:                  # a new tick: each planner may work again
            self._work_time = self.state.time
            for each in self._planners.values():
                each.work = work
        planner = self._planners.get(kind)
        if planner is None:
            planner = self._planners[kind] = Planner(self.enemy_view, self._moves(kind), self.cfg.hazards.vent_height,
                                                     work)
        return planner

    def _follow_route(self, enemy: Enemy, speed: float) -> bool:
        """Make for Mei Lee's floor along a planned route when walking straight at her would not get there.

        False when the foe is on her floor already, or knows no way there: its own ways take over then.
        """
        planner, e = self.planner(enemy.kind), self.cfg.enemies
        here, there = self._footholds(enemy)
        if here is None or there is None or here in planner.segment(there):
            enemy.route = []
            return False
        route = enemy.route
        while route and here == route[0].end and (route[0].how is not How.WALK or self._arrived(enemy, route)):
            route.pop(0)
        on_way = bool(route) and (here == route[0].start or (route[0].how is How.WALK and here == route[0].end))
        if on_way and (planner.x(route[0].start) is None or planner.x(route[0].end) is None):
            on_way = False                       # planned in another room, or before this one changed
        if not on_way or enemy.route_timer <= 0:
            enemy.route = route = planner.route(here, planner.segment(there), e.route_search) or []
            enemy.route_timer = 0.0 if planner.unfinished else e.route_every     # unfinished: go on next tick
            if not route:
                return False
        self._take_step(enemy, route, speed)
        return True

    def _footholds(self, enemy: Enemy) -> tuple[tuple[int, int] | None, tuple[int, int] | None]:
        """The places the foe and Mei Lee stand on (or above), as the foe's planner sees them."""
        planner, b, pb = self.planner(enemy.kind), enemy.body, self.state.player.body
        return planner.foothold(b.x, b.y), planner.foothold(pb.x, pb.y)

    def _below_her(self, enemy: Enemy) -> bool:
        """Mei Lee is up on something (a barrel, a ladder, mid-jump) over the foe's own floor."""
        here, there = self._footholds(enemy)
        return here is not None and there is not None and here in self.planner(enemy.kind).segment(there)

    def _arrived(self, enemy: Enemy, route: list[Step]) -> bool:
        """At the end of the walk that starts the route: lined up, if a hop, leap or climb comes next."""
        step, b = route[0], enemy.body
        x = self.planner(enemy.kind).x(step.end)
        assert x is not None
        direction = step.end[0] - step.start[0]
        nxt = route[1] if len(route) > 1 else None
        if nxt is not None and nxt.how is How.WALK and nxt.end[0] - nxt.start[0] == direction:
            return (b.x - x) * direction >= -ALIGN              # walking on: no need to stop
        if abs(b.x - x) <= ALIGN:
            b.x = x
            return True
        return False

    def _take_step(self, enemy: Enemy, route: list[Step], speed: float) -> None:
        """Walk, kick, wait, hop, leap or climb as the first leg of the route says."""
        step, b, e = route[0], enemy.body, self.cfg.enemies
        planner = self.planner(enemy.kind)
        start = planner.x(step.start)
        target = planner.x(step.end) if step.how is How.WALK else start
        assert start is not None and target is not None
        if step.how is How.DROP:
            self._stride(enemy, 1 if step.vx > 0 else -1, speed)
            return
        if step.how is How.WALK or abs(b.x - target) > ALIGN:
            if abs(b.x - target) > EPS:
                self._stride(enemy, 1 if target > b.x else -1, speed)
            else:
                b.vx, enemy.mode = 0.0, Mode.STAND
            return
        b.x, b.vx, enemy.mode = target, 0.0, Mode.STAND             # lined up: take off
        if step.how is How.CLIMB:
            b.x, enemy.mode, enemy.climb_dir = ladder_x(step.start[0]), Mode.CLIMB, round(step.vx)
            b.half_width = self.cfg.player.climb_width / 2
            route.pop(0)
        elif step.how is How.HOP and enemy.hop_timer <= 0:
            b.facing = 1 if step.vx > 0 else -1
            b.vx, b.vy, b.grounded, b.apex = step.vx, -e.hop_jump, False, b.y
            enemy.leap_vx, enemy.mode, enemy.anim, enemy.action = step.vx, Mode.AIR, 0.0, ""
            enemy.hop_timer = e.hop_every
            self.state.events.append("hop")
        elif step.how is How.LEAP and enemy.leap_timer <= 0:
            b.facing, enemy.planned_vx = (1 if step.vx > 0 else -1), step.vx
            self._begin(enemy, "leap", e.golem_crouch)

    def _stride(self, enemy: Enemy, direction: int, speed: float) -> None:
        """One step of a planned walk: wait for a flame, kick a barrel aside, or walk on."""
        b, view = enemy.body, self.enemy_view
        b.facing = direction
        probe = math.floor((b.x + direction * (b.half_width + 1)) / TILE)
        row = round(b.y / TILE)
        if view.kind(probe, row - 1) is Tile.BARREL:
            if not self._kick_aside(enemy, direction, probe, row - 1):
                b.vx, enemy.mode = 0.0, Mode.STAND             # wait until it can kick again
        elif self._flame_ahead(enemy, direction) or self._blade_ahead(enemy, direction):
            b.vx, enemy.mode = 0.0, Mode.STAND
        else:
            b.vx, enemy.mode = direction * speed, Mode.RUN

    def _hop(self, enemy: Enemy, direction: int) -> bool:
        """Hop forward if the arc lands on firm, safe ground at least a tile on.

        It may come down lower (off a crate or a ledge, ``enemies.hop_drop`` tiles at most) only when
        Mei Lee is not above it, so it never gives up the height it needs to reach her.
        """
        e, b = self.cfg.enemies, enemy.body
        if enemy.hop_timer > 0:
            return False
        enemy.hop_timer = e.hop_every
        landing = self._hop_landing(b, direction)
        may_drop = self.state.player.body.y >= b.y - SAME_LEVEL
        lowest = b.y + (e.hop_drop * TILE if may_drop else 0.0) + EPS
        if landing is None or (landing.x - b.x) * direction < TILE or landing.y > lowest \
                or self._hazard_boxes(landing):
            return False
        b.vx, b.vy, b.grounded, b.apex = direction * e.hop_speed, -e.hop_jump, False, b.y
        enemy.leap_vx, enemy.mode, enemy.anim, enemy.action = b.vx, Mode.AIR, 0.0, ""
        self.state.events.append("hop")
        return True

    def _hop_landing(self, b: Body, direction: int) -> Body | None:
        """Where a hop from here would come down (played out on the sealed view), or None if it never
        lands or grazes spikes on the way."""
        e, p = self.cfg.enemies, self.cfg.player
        trial = replace(b, vx=direction * e.hop_speed, vy=-e.hop_jump, grounded=False, apex=b.y)
        for _ in range(round(HOP_LOOKAHEAD / HOP_STEP)):
            trial.vx = direction * e.hop_speed
            landed = move(trial, self.enemy_view, HOP_STEP, p.gravity, p.max_fall).landed
            if spiked(self.enemy_view, trial):
                return None
            if landed:
                return trial
        return None

    def _reach(self, kind: Kind) -> int:
        e = self.cfg.enemies
        return {Kind.CROW: e.crow_reach, Kind.GOLEM: e.golem_reach, Kind.WARDEN: e.warden_reach,
                Kind.ARCHER: e.archer_reach, Kind.CHARIOT: e.archer_reach}[kind]

    def _try_windup(self, enemy: Enemy) -> bool:
        """Start a blow when Mei Lee is in reach on the same floor."""
        b, pb = enemy.body, self.state.player.body
        dx = pb.x - b.x
        if abs(pb.y - b.y) > SAME_LEVEL or enemy.cooldown > 0 or not self.player_vulnerable():
            return False
        if abs(dx) > b.half_width + self._reach(enemy.kind) + pb.half_width - 2:
            return False
        e = self.cfg.enemies
        b.facing = 1 if dx >= 0 else -1
        b.vx = 0.0
        enemy.mode, enemy.anim, enemy.action = Mode.WINDUP, 0.0, "punch"
        enemy.timer = {Kind.CROW: e.crow_windup, Kind.GOLEM: e.golem_windup, Kind.WARDEN: e.warden_windup,
                       Kind.ARCHER: e.archer_windup, Kind.CHARIOT: e.archer_windup}[enemy.kind]
        return True

    def _fighter_think(self, enemy: Enemy) -> None:
        """Crows and Golems: close in on Mei Lee; Crows take ladders to reach her."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        speed = e.crow_speed if enemy.kind is Kind.CROW else e.golem_speed
        dx = pb.x - b.x
        if (abs(pb.y - b.y) <= SAME_LEVEL and self._try_windup(enemy)) or self._follow_route(enemy, speed):
            return
        if abs(pb.y - b.y) <= SAME_LEVEL:
            if self._try_windup(enemy):
                return
            if abs(dx) > b.half_width + pb.half_width + 4:
                self._walk(enemy, 1 if dx > 0 else -1, speed)
            else:
                b.facing, b.vx, enemy.mode = (1 if dx >= 0 else -1), 0.0, Mode.STAND
            return
        if enemy.kind is Kind.CROW and not self._below_her(enemy):
            target = self._choose_ladder(enemy)
            if target is not None:
                col, direction = target
                lx = ladder_x(col)
                if abs(b.x - lx) <= 1.5:
                    b.x, b.vx, enemy.mode, enemy.climb_dir = lx, 0.0, Mode.CLIMB, direction
                    b.half_width = self.cfg.player.climb_width / 2
                else:
                    self._walk(enemy, 1 if lx > b.x else -1, speed)
                return
        if abs(dx) > 4:
            self._walk(enemy, 1 if dx > 0 else -1, speed)
        else:
            b.vx, enemy.mode = 0.0, Mode.STAND

    def _golem_think(self, enemy: Enemy) -> None:
        """Close in; leap to Mei Lee's floor or over what is in the way; drop down to her; roll barrels at her."""
        b, pb, e, view = enemy.body, self.state.player.body, self.cfg.enemies, self.enemy_view
        dx, rise = pb.x - b.x, b.y - pb.y
        direction = 1 if dx > 0 else -1
        if (abs(rise) <= SAME_LEVEL and self._try_windup(enemy)) or self._follow_route(enemy, e.golem_speed):
            return
        if abs(rise) <= SAME_LEVEL:
            if self._try_windup(enemy):
                return
            if (enemy.barrel_timer <= 0 < e.golem_barrel_every and abs(dx) > BARREL_RANGE
                    and self.player_vulnerable() and self._room_for_barrel(enemy, direction)):
                b.facing, b.vx = direction, 0.0
                self._begin(enemy, "barrel", e.golem_heave)
                enemy.barrel_timer = e.golem_barrel_every
                return
            if abs(dx) <= b.half_width + pb.half_width + 4:
                b.facing, b.vx, enemy.mode = direction, 0.0, Mode.STAND
                return
            ahead = math.floor((b.x + direction * (b.half_width + 1)) / TILE)
            row = round(b.y / TILE) - 1
            if view.kind(ahead, row) is Tile.BARREL and enemy.barrel_timer <= 0:
                self._roll_barrel(ahead, row, direction, hostile=True)      # a standing barrel: send it at her
                enemy.barrel_timer = e.golem_barrel_every
                b.facing, b.vx = direction, 0.0
                enemy.mode, enemy.timer, enemy.anim, enemy.action = Mode.STRIKE, STRIKE_SHOW_TIME * 2, 0.0, "barrel"
                return
            if is_solid(view, ahead, row) and enemy.leap_timer <= 0 and self._headroom(b):
                b.facing = direction                                    # over the crate or step in the way
                self._begin(enemy, "leap", e.golem_crouch)
                return
            self._walk(enemy, direction, e.golem_speed)
            return
        reach = e.golem_jump ** 2 / (2 * self.cfg.player.gravity) - 4
        if 0 < rise <= reach and abs(dx) <= 80 and enemy.leap_timer <= 0 and self._headroom(b):
            b.facing, b.vx = direction, 0.0                             # up to her floor
            self._begin(enemy, "leap", e.golem_crouch)
            return
        if abs(dx) > 4:
            self._walk(enemy, direction, e.golem_speed, drop=rise < 0)    # down to her floor
        else:
            b.vx, enemy.mode = 0.0, Mode.STAND

    def _begin(self, enemy: Enemy, action: str, time: float) -> None:
        enemy.mode, enemy.action, enemy.timer, enemy.anim = Mode.WINDUP, action, time, 0.0
        enemy.body.vx = 0.0

    def _headroom(self, b: Body) -> bool:
        """Nothing solid over a Golem's head for the height of its leap."""
        top = math.floor((b.top - EPS) / TILE)
        rise = math.ceil(self.cfg.enemies.golem_jump ** 2 / (2 * self.cfg.player.gravity) / TILE)
        return not any(is_solid(self.enemy_view, c, r) for c in b.columns() for r in range(top - rise, top + 1))

    def _room_for_barrel(self, enemy: Enemy, direction: int) -> bool:
        b = enemy.body
        col = math.floor((b.x + direction * (b.half_width + 2 * BARREL_HALF + 1)) / TILE)
        row = round(b.y / TILE) - 1
        return not is_solid(self.enemy_view, col, row) and supports(self.enemy_view, col, row + 1)

    def _golem_leap(self, enemy: Enemy) -> None:
        """Spring toward Mei Lee: up to her floor if she is above, over the obstacle if not."""
        b, pb, e, g = enemy.body, self.state.player.body, self.cfg.enemies, self.cfg.player.gravity
        rise = max(0.0, b.y - pb.y)
        apex = e.golem_jump ** 2 / (2 * g)
        flight = e.golem_jump / g + math.sqrt(max(0.0, 2 * (apex - min(rise, apex)) / g))
        dx = pb.x - b.x
        vx = max(-e.golem_leap_speed, min(e.golem_leap_speed, dx / flight))
        if abs(vx) < e.golem_speed:
            vx = math.copysign(e.golem_speed, dx or b.facing)
        if enemy.planned_vx:
            vx, enemy.planned_vx = enemy.planned_vx, 0.0                # the leap its route calls for
        b.vx, b.vy, b.grounded, b.apex = vx, -e.golem_jump, False, b.y
        b.facing = 1 if vx > 0 else -1
        enemy.leap_vx = vx
        enemy.mode, enemy.anim, enemy.action = Mode.AIR, 0.0, ""
        enemy.leap_timer = e.golem_leap_every
        self.state.events.append("leap")

    def _golem_lands(self, enemy: Enemy) -> None:
        """The ground shakes: Mei Lee close by on the same floor is thrown off her feet, or crushed."""
        s, b, pb, e = self.state, enemy.body, self.state.player.body, self.cfg.enemies
        enemy.mode, enemy.anim, b.vx = Mode.STAND, 0.0, 0.0
        s.shake = SHAKE_TIME
        s.events.append("quake")
        if not self.player_vulnerable() or not pb.grounded or abs(pb.y - b.y) > SAME_LEVEL:
            return
        if overlaps(b.box(), pb.box()):
            self._hurt_player(b.x, "crushed")
        elif abs(pb.x - b.x) <= e.quake_reach:
            self._stumble_player(b.x)

    def _stumble_player(self, source_x: float) -> None:
        """Thrown off her feet for a moment; this does not count as a blow."""
        p, b = self.state.player, self.state.player.body
        self._set_height(self.cfg.player.height)
        p.mode, p.timer, p.anim = Mode.DOWN, self.cfg.enemies.quake_stun, 0.0
        b.vx = (1 if b.x >= source_x else -1) * self.cfg.combat.knockback * 0.6
        self.state.events.append("stumble")

    def _golem_release(self, enemy: Enemy) -> None:
        """Roll the barrel held overhead at Mei Lee."""
        b, e = enemy.body, self.cfg.enemies
        if not self._room_for_barrel(enemy, b.facing):
            return
        x = b.x + b.facing * (b.half_width + BARREL_HALF + 1)
        body = barrel_body(x, b.y, b.facing, e.golem_barrel_speed)
        self.state.barrels.append(RollingBarrel(body, self.cfg.items.barrel_time, hostile=True))
        self.state.events.append("roll")

    def _segment(self, col: int, row: int) -> tuple[int, int]:
        """Top and bottom rows of the ladder through (col, row)."""
        view, top, bottom = self.enemy_view, row, row
        while top - 1 >= 0 and view.kind(col, top - 1) is Tile.LADDER:
            top -= 1
        while bottom + 1 < ROWS and view.kind(col, bottom + 1) is Tile.LADDER:
            bottom += 1
        return top, bottom

    def _choose_ladder(self, enemy: Enemy) -> tuple[int, int] | None:
        """The nearest ladder on this floor that leads toward Mei Lee, and the climb direction."""
        b, view = enemy.body, self.enemy_view
        direction = -1 if self.state.player.body.y < b.y else 1
        feet = round(b.y / TILE)
        best: tuple[float, int] | None = None
        for col in range(COLUMNS):
            if direction < 0:
                if feet - 1 < 0 or view.kind(col, feet - 1) is not Tile.LADDER:
                    continue
                top, _ = self._segment(col, feet - 1)
                if top == 0 or view.kind(col, top - 1) in SOLID:
                    continue
            else:
                if view.kind(col, feet) is not Tile.LADDER or view.kind(col, feet - 1) is Tile.LADDER:
                    continue
                _, bottom = self._segment(col, feet)
                if bottom >= ROWS - 1 or not supports(view, col, bottom + 1):
                    continue
            if not self._walkable(b.column, col, feet):
                continue
            distance = abs(ladder_x(col) - b.x)
            if best is None or distance < best[0]:
                best = (distance, col)
        return (best[1], direction) if best else None

    def _walkable(self, start: int, end: int, feet: int) -> bool:
        view = self.enemy_view
        step = 1 if end >= start else -1
        for col in range(start, end + step, step):
            if not supports(view, col, feet) or view.kind(col, feet - 1) is Tile.SPIKES:
                return False
            if any(is_solid(view, col, r) for r in range(feet - 4, feet)):
                return False
        return True

    def _enemy_climb(self, enemy: Enemy, dt: float) -> None:
        b = enemy.body
        result = climb(b, self.enemy_view, enemy.climb_dir * self.cfg.enemies.crow_climb * dt)
        if result.stepped_off:
            enemy.mode, b.grounded, b.apex = Mode.STAND, True, b.y
        elif result.fell:
            enemy.mode, b.grounded, b.apex = Mode.STAND, False, b.y
        elif result.blocked:
            enemy.climb_dir = -enemy.climb_dir
        if enemy.mode is not Mode.CLIMB:
            self._widen(b, SIZES[enemy.kind][0], self.enemy_view)

    def _warden_think(self, enemy: Enemy, dt: float) -> None:
        """Keep some distance and throw discs, high and low in turn; strike when close."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        dx = pb.x - b.x
        b.facing = 1 if dx >= 0 else -1
        enemy.throw_timer -= dt
        if self._try_windup(enemy):
            return
        if enemy.throw_timer <= 0 and abs(dx) > 24 and self.player_vulnerable():
            enemy.throw_timer = e.warden_throw_every
            high = enemy.throws % 2 == 0
            enemy.throws += 1
            y = b.y - 24 if high else b.y - 5
            self.state.discs.append(Disc(b.x + b.facing * (b.half_width + 3), y, b.facing * e.disc_speed, high))
            self.state.events.append("throw")
            enemy.mode, enemy.timer, enemy.anim, b.vx = Mode.STRIKE, STRIKE_SHOW_TIME * 2, 0.0, 0.0
            return
        if self._follow_route(enemy, e.warden_speed):
            return
        if abs(dx) > e.warden_keep_away:
            self._walk(enemy, b.facing, e.warden_speed)
        else:
            b.vx, enemy.mode = 0.0, Mode.STAND

    def _archer_think(self, enemy: Enemy, dt: float) -> None:
        """Keep the range, turn to face Mei Lee and loose a bolt at chest height when she is on the same floor."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        dx = pb.x - b.x
        b.facing = 1 if dx >= 0 else -1
        enemy.throw_timer -= dt
        if self._try_windup(enemy):
            return
        same_floor = abs(pb.y - b.y) < SAME_LEVEL * 4
        if enemy.throw_timer <= 0 and same_floor and abs(dx) > 20 and self.player_vulnerable():
            enemy.throw_timer = e.archer_shoot_every
            enemy.throws += 1
            y = b.y - ARCHER_AIM
            self.state.discs.append(Disc(b.x + b.facing * (b.half_width + 4), y, b.facing * e.bolt_speed, True,
                                         "bolt"))
            self.state.events.append("shoot")
            enemy.mode, enemy.timer, enemy.anim, b.vx = Mode.STRIKE, STRIKE_SHOW_TIME * 2, 0.0, 0.0
            return
        if self._follow_route(enemy, e.archer_speed):
            return
        if abs(dx) > e.archer_keep_away:
            self._walk(enemy, b.facing, e.archer_speed)
        elif abs(dx) < e.archer_keep_away / 2:
            self._walk(enemy, -b.facing, e.archer_speed)          # step back to keep the range
            b.facing = 1 if dx >= 0 else -1
        else:
            b.vx, enemy.mode = 0.0, Mode.STAND

    def _run_over(self, roller: Body) -> bool:
        """Something rolling (a barrel, the chariot) runs Mei Lee down only while she is on her feet.

        In the air she always clears it: a jump at any moment gets her over.
        """
        p = self.state.player
        if not overlaps(roller.box(), p.body.box()):
            p.cleared.discard(id(roller))                  # passed by: the next pass counts again
            return False
        if p.mode is Mode.AIR or not p.body.grounded or id(roller) in p.cleared:
            p.cleared.add(id(roller))                      # jumped over it: landing on its far side is safe
            return False
        return self.player_vulnerable()

    def _chariot_think(self, enemy: Enemy, dt: float) -> None:
        """Race from wall to wall, trampling Mei Lee unless she is above it; the rider shoots bolts."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        if b.facing == 0:
            b.facing = 1
        ahead = math.floor((b.x + b.facing * (b.half_width + 2)) / TILE)
        row = math.floor((b.y - 2) / TILE)
        near_edge = not CHARIOT_MARGIN <= b.x + b.facing * b.half_width <= FIELD_W - CHARIOT_MARGIN
        kind = self.enemy_view.kind(ahead, row)
        if not near_edge and kind is Tile.CRATE:
            self._smash_crate(ahead, row, by_player=False)          # straight through a crate
        elif not near_edge and kind is Tile.BARREL:
            self._roll_barrel(ahead, row, b.facing, hostile=True)   # a barrel bowls on ahead of it
        elif near_edge or is_solid(self.enemy_view, ahead, row):
            b.facing = -b.facing                                    # wheel round at the wall
        b.vx, enemy.mode = b.facing * e.chariot_speed, Mode.RUN
        enemy.throw_timer -= dt
        facing_her = (pb.x - b.x) * b.facing > 0
        if enemy.throw_timer <= 0 and facing_her and abs(pb.y - b.y) < SAME_LEVEL * 4 and self.player_vulnerable():
            enemy.throw_timer = e.chariot_shoot_every
            self.state.discs.append(Disc(b.x + b.facing * 6, b.y - CHARIOT_AIM, b.facing * e.bolt_speed, True, "bolt"))
            self.state.events.append("shoot")
        if self._run_over(b):
            self._hurt_player(b.x, "trampled")

    def _enemy_strike(self, enemy: Enemy) -> None:
        b, e = enemy.body, self.cfg.enemies
        f = b.facing
        reach = self._reach(enemy.kind)
        y0, y1 = {Kind.CROW: (28, 20), Kind.GOLEM: (22, 6), Kind.WARDEN: (32, 8), Kind.ARCHER: (26, 16),
                  Kind.CHARIOT: (30, 18)}[enemy.kind]
        x1 = b.x + f * (b.half_width + reach)
        box = (min(b.x, x1), b.y - y0, max(b.x, x1), b.y - y1)
        self.state.events.append("swing")
        enemy.cooldown = {Kind.CROW: e.crow_cooldown, Kind.GOLEM: e.golem_cooldown,
                          Kind.WARDEN: e.warden_cooldown, Kind.ARCHER: e.archer_cooldown,
                          Kind.CHARIOT: e.archer_cooldown}[enemy.kind]
        if self.player_vulnerable() and overlaps(box, self.state.player.body.box()):
            self._hurt_player(b.x, "struck")

    def _update_discs(self, dt: float) -> None:
        s = self.state
        for disc in list(s.discs):
            disc.x += disc.vx * dt
            col, row = math.floor(disc.x / TILE), math.floor(disc.y / TILE)
            if not 0 <= disc.x <= FIELD_W or is_solid(self.enemy_view, col, row):
                s.discs.remove(disc)
            elif self.player_vulnerable() and overlaps(disc.box(), s.player.body.box()):
                s.discs.remove(disc)
                self._hurt_player(disc.x, disc.kind)

    # --------------------------------------------------------------- rooms
    def _build_views(self) -> None:
        s = self.state
        cleared = s.cleared[s.room]
        self.view = RoomView(self.room, s.collected[s.room], s.open_groups, cleared=cleared)
        self.enemy_view = RoomView(self.room, s.collected[s.room], s.open_groups, sealed=True, cleared=cleared)
        self._planners: dict[Kind, Planner] = {}            # worked out again for the room as it is now
        self._work_time = -1.0                               # the tick the planners were last given work

    def _enter_room(self) -> None:
        s = self.state
        s.visited.add(s.room)
        s.room_time = 0.0
        s.vents_set_off.clear()
        kept = s.kept.pop(s.room, None) if self.room.persist else None
        s.enemies.clear()
        s.discs.clear()
        s.barrels.clear()
        s.bursts.clear()
        self._build_views()
        room = self.room
        s.blades = [Blade(ladder_x(c), r * TILE + TILE / 2, self.cfg.hazards.blade_speed)
                    for c, r in room.positions(Marker.BLADE)]
        if kept is not None:                            # back in a room that kept its foes
            s.enemies, s.pending = kept.enemies, kept.pending
        else:
            s.pending = self._first_foes(room)

    def _first_foes(self, room: Room) -> list[Pending]:
        """The foes of a room Mei Lee has not met yet, and how long after she comes in they appear."""
        e = self.cfg.enemies
        delays = {Kind.CROW: e.crow_entry, Kind.GOLEM: 0.0, Kind.WARDEN: WARDEN_ENTRY,   # Golems wait as statues
                  Kind.ARCHER: e.archer_entry, Kind.CHARIOT: e.chariot_entry}
        return [(MARKER_KIND[m], c, r, delays[MARKER_KIND[m]]) for m, c, r in room.markers if m in MARKER_KIND]

    # ------------------------------------------------- rooms that keep their foes
    def _leave_room(self, side: str, target: str) -> None:
        """Before Mei Lee goes through ``side``: a room that keeps its foes stores them, and its awake
        foes follow her if she goes sideways into a room of the same group."""
        s = self.state
        if not self.room.persist:
            s.arriving = []
            return
        for follower in s.arriving:                     # those still on their way have reached this room
            self._step_in(follower)
        follow = side in ("left", "right") and target in realm(self.rooms, s.room)
        going = [e for e in s.enemies if follow and e.mode not in (Mode.STATUE, Mode.DEFEATED)]
        s.kept[s.room] = Kept([e for e in s.enemies if e not in going],
                              [(k, c, r, max(0.0, due - s.room_time)) for k, c, r, due in s.pending])
        exit_x = FIELD_W if side == "right" else 0.0
        s.arriving = [Follower(e, self._follow_time(e, exit_x),
                               e.body.half_width + 1.0 if side == "right" else FIELD_W - e.body.half_width - 1.0)
                      for e in going]
        s.enemies = []

    def _call_chariot(self) -> None:
        """The weakened Warden's war chariot charges in from the room of this group it is in, met before or not."""
        s = self.state
        group = realm(self.rooms, s.room)
        for side in ("right", "left"):
            key = self.room.exits.get(side)
            while key in group and key != s.room:
                kept = s.kept.setdefault(key, Kept([], self._first_foes(self.rooms[key])))
                chariots = [e for e in kept.enemies if e.kind is Kind.CHARIOT]
                chariots += [self._new_enemy(k, c, r) for k, c, r, _ in kept.pending if k is Kind.CHARIOT]
                kept.enemies = [e for e in kept.enemies if e.kind is not Kind.CHARIOT]
                kept.pending = [entry for entry in kept.pending if entry[0] is not Kind.CHARIOT]
                for e in chariots:
                    edge = e.body.half_width + 1.0
                    s.arriving.append(Follower(e, s.room_time + self.cfg.enemies.follow_delay,
                                               FIELD_W - edge if side == "right" else edge))
                key = self.rooms[key].exits.get(side)

    def _follow_time(self, enemy: Enemy, exit_x: float) -> float:
        """How long ``enemy`` takes to reach the edge Mei Lee left by (getting up first if it is down)."""
        speed = getattr(self.cfg.enemies, f"{enemy.kind.name.lower()}_speed")
        busy = enemy.timer if enemy.mode in (Mode.DOWN, Mode.STAGGER, Mode.WINDUP, Mode.STRIKE) else 0.0
        return max(self.cfg.enemies.follow_delay, busy + abs(exit_x - enemy.body.x) / speed)

    def _followers_arrive(self) -> None:
        s = self.state
        for follower in [f for f in s.arriving if f.due <= s.room_time]:
            s.arriving.remove(follower)
            self._step_in(follower)
            s.events.append("enemy")

    def _step_in(self, follower: Follower) -> None:
        """Put a following foe just inside the edge, standing on the floor below where it left."""
        s, enemy = self.state, follower.enemy
        b = enemy.body
        b.x = follower.x
        column = math.floor(b.x / TILE)
        row = max(1, round(b.y / TILE))
        while row < ROWS and not (supports(self.enemy_view, column, row)
                                  and not is_solid(self.enemy_view, column, row - 1)):
            row += 1
        if row < ROWS:
            b.y = float(row * TILE)
        b.vx = b.vy = 0.0
        b.grounded, b.apex = True, b.y
        b.facing = 1 if s.player.body.x >= b.x else -1
        if enemy.mode is Mode.DOWN:
            enemy.hp = self._max_hp(enemy.kind)
        enemy.mode, enemy.timer, enemy.climb_dir, enemy.anim = Mode.STAND, 0.0, 0, 0.0
        s.enemies.append(enemy)

    def _use_exits(self) -> None:
        s, b = self.state, self.state.player.body
        exits = self.room.exits
        middle = b.y - b.height / 2
        moves = (("left", b.x < 0, FIELD_W, 0), ("right", b.x >= FIELD_W, -FIELD_W, 0),
                 ("up", middle < 0, 0, FIELD_H), ("down", middle > FIELD_H, 0, -FIELD_H))
        for side, crossed, dx, dy in moves:
            if crossed and side in exits:
                self._leave_room(side, exits[side])
                s.room = exits[side]
                b.x += dx
                b.y += dy
                b.apex += dy
                s.events.append("room")
                self._enter_room()
                return
