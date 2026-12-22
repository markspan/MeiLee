"""What a game consists of: Mei Lee, her foes, what flies and slides about, and everything found so far.

Plain data; the rules that change it are in the other modules of this package.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto

from ..blocks import BlockState
from ..items import Burst, RollingBarrel, Treasure
from ..level import Cell
from ..physics import Body, Box
from ..river import Punt
from ..routes import Step

DISC_HALF = (3.0, 2.0)         # half width and half height of a disc (px)
BLADE_HALF = 3.0               # half size of a blade (px)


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
    """What a figure is doing."""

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
    DEFEATED = auto()       # down for good: the Warden, or a foe at the summit that fell too often
    PUNT = auto()           # Mei Lee stands in the punt and poles it
    SEARCH = auto()         # Mei Lee kneels and searches the spot where she is
    TROPHY = auto()         # Mei Lee holds up the jade she has found
    SWIM = auto()           # Mei Lee fell in the river and swims back to the punt
    DAZED = auto()          # the Warden out of breath: blows count for more
    ROAR = auto()           # the Warden has lost an act: blows glance off
    STATUE = auto()         # a Golem asleep as a stone statue until Mei Lee passes


class Kind(Enum):
    """The kinds of foe."""

    CROW = auto()
    GOLEM = auto()
    WARDEN = auto()
    ARCHER = auto()
    CHARIOT = auto()


class Phase(Enum):
    """Where the game as a whole stands."""

    PLAYING = auto()
    GAME_OVER = auto()
    VICTORY = auto()


#: A foe in one of these modes waits for its timer before it does anything else.
BUSY = frozenset({Mode.DOWN, Mode.STAGGER, Mode.WINDUP, Mode.STRIKE, Mode.DUCK, Mode.DAZED, Mode.ROAR})
#: No blow reaches a foe in one of these modes.
UNTOUCHABLE = frozenset({Mode.DOWN, Mode.DEFEATED, Mode.STATUE})
#: Blows glance off a foe in one of these modes.
GUARDED = frozenset({Mode.DUCK, Mode.ROAR})


@dataclass(slots=True)
class Player:
    """Mei Lee."""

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
class Dance:
    """How far the Warden is in his fight, which he dances in acts, each a round of figures."""

    act: int = 1
    figure: int = 0             # figures danced in this act
    beats: str = ""             # what is still to come of this figure (``enemies.warden_acts``)
    dancing: bool = False       # in the middle of a figure: blows hurt him but do not stop him
    aim: int = 0                # row of the floor he pounces to
    facing: int = 0             # the way he faced last tick (0: not known yet)
    turning: float = 0.0        # share of a turn still to go: 1 as it begins, 0 when he is round
    sore: float = 0.0           # time his scales still flash after a blow (s)


@dataclass(slots=True)
class Enemy:
    """One foe."""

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
    action: str = ""            # what a wind-up leads to: "punch", "leap", "barrel"; the Warden's are in warden.py
    leap_timer: float = 0.0     # Golems: time until the next leap
    barrel_timer: float = 0.0   # time until the next barrel it rolls or kicks
    hop_timer: float = 0.0      # time until it may hop again
    leap_vx: float = 0.0        # Golems: sideways speed held through a leap (px/s)
    planned_vx: float = 0.0     # Golems: sideways speed of the leap its route calls for (0: aim at Mei Lee)
    route: list[Step] = field(default_factory=list)   # its way to Mei Lee's floor, when it is not on it
    route_timer: float = 0.0    # time until it plans that way again
    falls: int = 0              # times it was knocked down (at the summit the last one is for good)
    mend: float = 0.0           # the Warden: strength regained but not yet a whole hit (hits)
    duck_timer: float = 0.0     # the Warden: time until he may crouch under a blow again
    dance: Dance = field(default_factory=Dance)       # the Warden: where he is in his fight

    def tick(self, dt: float) -> None:
        """Time passes: every rest runs down."""
        self.anim += dt
        self.cooldown = max(0.0, self.cooldown - dt)
        self.leap_timer = max(0.0, self.leap_timer - dt)
        self.barrel_timer = max(0.0, self.barrel_timer - dt)
        self.hop_timer = max(0.0, self.hop_timer - dt)
        self.route_timer = max(0.0, self.route_timer - dt)
        self.duck_timer = max(0.0, self.duck_timer - dt)

    def begin(self, mode: Mode, timer: float = 0.0, action: str | None = None) -> None:
        """Start something new, for ``timer`` seconds; ``action`` None leaves the last one standing."""
        self.mode, self.timer, self.anim = mode, timer, 0.0
        if action is not None:
            self.action = action

    def halt(self) -> None:
        self.mode, self.body.vx = Mode.STAND, 0.0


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
    """A missile in flight: the Dragon Warden's fire or a crossbow bolt."""

    x: float
    y: float
    vx: float
    high: bool
    kind: str = "fire"          # "fire", "bolt", "wave" (flames along the floor) or "rain" (falling fire)
    might: int = 1              # blows it counts as
    vy: float = 0.0
    returned: bool = False      # Mei Lee has punched it back: it is a danger to her foes now

    def box(self) -> Box:
        hw, hh = DISC_HALF
        return self.x - hw, self.y - hh, self.x + hw, self.y + hh


@dataclass(slots=True)
class Blade:
    """A blade sliding along the floor."""

    x: float
    y: float
    vx: float

    def box(self) -> Box:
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
    blocks: BlockState = field(default_factory=BlockState)       # drums, ledges and icicles in this room
    pending: list[Pending] = field(default_factory=list)
    kept: dict[str, Kept] = field(default_factory=dict)          # rooms that keep their foes, as left
    arriving: list[Follower] = field(default_factory=list)       # foes following Mei Lee into this room
    collected: dict[str, set[Cell]] = field(default_factory=dict)
    cleared: dict[str, set[Cell]] = field(default_factory=dict)    # crates smashed, barrels rolled
    read: dict[str, set[Cell]] = field(default_factory=dict)       # books read
    searched: dict[str, set[Cell]] = field(default_factory=dict)   # hiding places looked into
    punt: Punt | None = None            # the punt, in rooms with water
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
    vents_set_off: dict[Cell, float] = field(default_factory=dict)   # vent -> room_time a figure stepped on
    events: list[str] = field(default_factory=list)      # for sound and tests
