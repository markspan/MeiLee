"""Building blocks with a will of their own (the rules' side): drums, crumbling ledges, ice and icicles.

Pure Python with no pygame. :class:`MeiLee.world.Game` keeps their state in a
:class:`BlockState` that starts afresh in every room.

* A **drum** throws Mei Lee high into the air when she lands on it; hold down
  to land softly. It carries foes like stone.
* A **crumbling ledge** is a wooden platform that shakes once a figure stands
  on it, drops away a moment later and grows back after a while.
* **Ice** is stone Mei Lee cannot stop on.
* An **icicle** hangs from a ceiling. It trembles when Mei Lee comes under
  it, falls, and breaks on whatever it hits, foes included. Another grows.

Paper lanterns only give light; the renderer hangs them up.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .level import TILE

ICICLE_HALF, ICICLE_LENGTH = 2.5, 13.0             # an icicle's half width and length (px)

Place = tuple[int, int]                            # column, row


@dataclass(slots=True)
class Icicle:
    """One icicle, hanging from the top edge of its tile."""

    column: int
    row: int
    shaking: float | None = None                   # how long it has trembled (s), once it does
    drop: float = 0.0                              # how far it has fallen (px)
    speed: float = 0.0                             # falling (px/s)
    growing: float = 0.0                           # time until a broken one has grown back (s)

    @property
    def x(self) -> float:
        return self.column * TILE + TILE / 2

    @property
    def tip(self) -> float:
        """The height of its point (px)."""
        return self.row * TILE + ICICLE_LENGTH + self.drop

    @property
    def falling(self) -> bool:
        return self.speed > 0

    def box(self) -> tuple[float, float, float, float]:
        return self.x - ICICLE_HALF, self.tip - ICICLE_LENGTH, self.x + ICICLE_HALF, self.tip


@dataclass(slots=True)
class BlockState:
    """What the moving blocks of the room are doing."""

    icicles: list[Icicle] = field(default_factory=list)
    trodden: dict[Place, float] = field(default_factory=dict)   # crumbling ledges: time since a figure stood there (s)
    fallen: set[Place] = field(default_factory=set)             # ... and the ones that have dropped away
