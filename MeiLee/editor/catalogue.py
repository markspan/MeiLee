"""Every block the editor offers: its map character, its name, what it does and where it may go."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum, auto

from ..level import GATE_GROUPS


class Place(Enum):
    """How a block finds its place when it is put down."""

    CELL = auto()            # exactly where the mouse is; can be drawn in lines and areas
    FLOOR = auto()           # drops to the floor below the mouse
    CEILING = auto()         # rises to the ceiling above it
    WATER = auto()           # floats on the river


class Only(Enum):
    """Of some blocks there can be only one; putting down another moves it."""

    MANY = auto()
    ONE_IN_ROOM = auto()
    ONE_IN_WORLD = auto()


@dataclass(frozen=True, slots=True)
class Block:
    """One thing that can be put on the map."""

    char: str                            # as in the room file
    name: str
    about: str
    group: str
    place: Place = Place.CELL
    tall: int = 1                        # free rows it needs, its own included
    wide: int = 1                        # free columns
    only: Only = Only.MANY

    @property
    def is_thing(self) -> bool:
        """Something that is put down and dragged about one at a time, not drawn in lines."""
        return self.place is not Place.CELL or self.tall > 1


BUILD, DANGERS, FOES, TREASURES, PROPS, HERO, GATES = (
    "BUILD", "DANGERS", "FOES", "TREASURES", "PROPS", "MEI LEE", "GATES")


def _figure(char: str, name: str, about: str, group: str, tall: int = 4, only: Only = Only.MANY) -> Block:
    return Block(char, name, about, group, Place.FLOOR, tall, 3, only)


BLOCKS: tuple[Block, ...] = (
    Block(".", "Air", "Nothing at all. The right mouse button paints this too.", BUILD),
    Block("#", "Stone", "Solid. Bricks and what grows on them are chosen under Room.", BUILD),
    Block("i", "Ice", "Solid and slippery: Mei Lee cannot stop on it at once.", BUILD),
    Block("d", "Drum", "Throws Mei Lee high up when she lands on it. Holding down lands softly.", BUILD),
    Block("=", "Platform", "Can be jumped through from below and stood on.", BUILD),
    Block("-", "Crumbling ledge", "A platform that drops away under your feet and comes back later.", BUILD),
    Block("H", "Ladder", "To climb. In the top or bottom row it leads to the next room.", BUILD),
    Block("%", "Net", "Climbs like a ladder.", BUILD),
    Block("~", "Vine", "Climbs like a ladder.", BUILD),
    Block("w", "Water", "The river. Needs one punt in the same room.", BUILD),
    Block("^", "Spikes", "Hurt whoever touches them. Keep the way over them open.", DANGERS),
    Block("v", "Flame vent", "Goes in the floor. Bursts into flame just after a figure steps over it.", DANGERS),
    Block("b", "Blade", "Slides along the floor from wall to wall.", DANGERS, Place.FLOOR),
    Block("j", "Icicle", "Hangs from a ceiling and falls when Mei Lee comes under it.", DANGERS, Place.CEILING, 2),
    _figure("c", "Crow", "Quick, climbs ladders and swings a staff.", FOES),
    _figure("g", "Golem", "A statue until Mei Lee passes. Strong, and it leaps.", FOES, 6),
    _figure("t", "Archer", "Keeps its distance and shoots bolts.", FOES),
    _figure("R", "Chariot", "Races from wall to wall over the floor.", FOES, 4, Only.ONE_IN_ROOM),
    _figure("W", "Dragon Warden", "The last foe. There is only one in the whole map.", FOES, 5, Only.ONE_IN_WORLD),
    Block("o", "Jade seal", "Gather them all to open the gates this room unlocks.", TREASURES),
    Block("a", "Paper charm", "Takes one blow for Mei Lee.", TREASURES),
    Block("f", "Peach", "An extra life.", TREASURES),
    Block("s", "Book", "A page of the chronicle on a lectern.", TREASURES, Place.FLOOR, 2),
    Block("h", "Hidden jade", "A hiding place with jade in it. Fire searches it.", TREASURES, Place.FLOOR, 2),
    Block("n", "Empty hiding place", "Looks just the same, but there is nothing in it.", TREASURES, Place.FLOOR, 2),
    Block("x", "Crate", "Can be stood on and smashed. May hold a treasure.", PROPS),
    Block("k", "Barrel", "A blow sends it rolling into whoever is in the way.", PROPS),
    Block("l", "Lantern", "Only light. Hangs from a ceiling or a platform.", PROPS, Place.CEILING, 3),
    _figure("P", "Start", "Where the game begins. There is one Mei Lee: a new place moves her.", HERO,
            only=Only.ONE_IN_WORLD),
    _figure("p", "Waypoint", "Once here, a new life begins here instead of at the start.", HERO, only=Only.ONE_IN_ROOM),
    Block("m", "Punt", "Her boat waits here. One in every room with water.", HERO, Place.WATER, 1, 1, Only.ONE_IN_ROOM),
    *(Block(g, f"Gate {g}", f"Opens once every room that unlocks {g} is cleared.", GATES) for g in GATE_GROUPS),
)
BY_CHAR = {block.char: block for block in BLOCKS}
GROUPS = tuple(dict.fromkeys(block.group for block in BLOCKS))
