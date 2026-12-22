"""Things to find and use: crates, barrels, books, coins, peaches and charms (the rules' side).

Pure Python with no pygame. :class:`MeiLee.world.Game` keeps these in its
state and calls them each tick.

* A **crate** is a solid tile: Mei Lee can stand on it. A punch or a kick
  smashes it, and what it held (see :func:`crate_holds`) springs out.
* A **barrel** is a solid tile too, until a punch or a kick knocks it over:
  then it rolls (:class:`RollingBarrel`) the way she struck it, drops off
  ledges, knocks down every Crow and Golem in its path (and hurts the
  Warden), and bursts against a wall, in hazards, or after a while. A
  barrel that rolls into another standing barrel sends that one rolling.
  Golems roll barrels too, at Mei Lee: those knock her down unless she
  jumps them, and a punch or a kick sends one back the other way.
* A **book** on a lectern holds a page of the monastery's chronicle. The
  first book Mei Lee touches shows page one, the next page two, and so on;
  the game waits while she reads.
* **Treasures** (:class:`Treasure`): coins for points, a peach of long life
  for an extra life, and paper charms, each of which takes one blow for her.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from enum import Enum

from .config import ItemConfig
from .physics import Body

TREASURE_HALF = 3.0                    # half width of a treasure's box (px)
TREASURE_HEIGHT = 6.0                  # height of a treasure's box (px)
BARREL_HALF = 5.0                      # half width of a rolling barrel (px)
BARREL_HEIGHT = 10.0                   # height of a rolling barrel (px)
BURST_LIFE = 1.2                       # how long a burst of splinters, staves or sparkles lasts (s)


class Loot(Enum):
    """What a smashed crate or barrel leaves behind."""

    COINS = "coins"
    PEACH = "peach"
    CHARM = "charm"


@dataclass(slots=True)
class Treasure:
    """Something to pick up. Treasures placed in the map hover; ones from crates fall to the floor."""

    kind: Loot
    body: Body
    falls: bool = False
    born: float = 0.0                  # game time it appeared (for its little hop and glint)


@dataclass(slots=True)
class RollingBarrel:
    """A barrel on its way across the room."""

    body: Body
    timer: float                       # bursts when this runs out (s)
    spin: float = 0.0                  # how far it has turned (radians), for drawing
    hit: set[int] = field(default_factory=set)     # enemies it has bowled over
    hostile: bool = False              # rolled by a Golem: it knocks Mei Lee down instead


@dataclass(frozen=True, slots=True)
class Burst:
    """A short flourish for the eye only: splinters, staves, sparkles or points rising."""

    kind: str                          # "splinters", "staves", "sparkle", "charm", "glance", "points",
    #                                    "impact" (a blow that tells), "embers" (fire going out),
    #                                    "leaves" (searching), "splash",
    #                                    "boom" (a drum) or "shards" (an icicle)
    x: float
    y: float
    born: float                        # game time
    value: int = 0                     # the points shown, for "points"


def crate_holds(room: str, column: int, row: int, cfg: ItemConfig) -> Loot | None:
    """What the crate at this place holds: always the same for the same crate."""
    roll = random.Random(f"{room}:{column}:{row}").random()
    for loot, chance in ((Loot.PEACH, cfg.peach_chance), (Loot.CHARM, cfg.charm_chance),
                         (Loot.COINS, cfg.coin_chance)):
        if roll < chance:
            return loot
        roll -= chance
    return None


def treasure_body(x: float, y: float) -> Body:
    """A treasure's box with its foot at (x, y)."""
    return Body(x, y, TREASURE_HALF, TREASURE_HEIGHT)


def barrel_body(x: float, y: float, direction: int, speed: float) -> Body:
    """A barrel knocked over at (x, y), rolling ``direction`` (-1 or 1)."""
    body = Body(x, y, BARREL_HALF, BARREL_HEIGHT, vx=direction * speed, facing=direction, grounded=True)
    body.apex = y
    return body
