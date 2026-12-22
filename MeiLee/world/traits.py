"""The kinds of foes: their size, strength, reach and pace."""

from __future__ import annotations

from dataclasses import dataclass

from ..config import Config
from ..level import Marker
from .state import Kind

#: Body sizes per kind: half width, height (px).
SIZES = {Kind.CROW: (5.0, 30.0), Kind.GOLEM: (9.0, 44.0), Kind.WARDEN: (7.0, 40.0), Kind.ARCHER: (5.0, 31.0),
         Kind.CHARIOT: (20.0, 34.0)}
MARKER_KIND = {Marker.CROW: Kind.CROW, Marker.GOLEM: Kind.GOLEM, Marker.WARDEN: Kind.WARDEN,
               Marker.ARCHER: Kind.ARCHER, Marker.CHARIOT: Kind.CHARIOT}
HOPPERS = frozenset({Kind.CROW, Kind.ARCHER, Kind.WARDEN})  # these hop obstacles (Golems leap)
WARDEN_ENTRY = 1.0             # the Warden steps out this long after Mei Lee arrives (s)


@dataclass(frozen=True, slots=True)
class Traits:
    """What sets one kind of foe apart in a fight."""

    hp: int                             # blows' worth of damage it takes to knock it down
    speed: float                        # on foot (px/s)
    entry: float                        # it appears this long after Mei Lee comes in (s)
    reach: float                        # of its strike, beyond its body (px)
    windup: float                       # before the strike lands (s)
    cooldown: float                     # after a strike, before the next (s)
    strike: tuple[float, float]         # top and bottom of its strike, above its feet (px)
    score: int                          # points for knocking it down
    might: int = 1                      # blows that one of its strikes counts as


def traits_of(cfg: Config) -> dict[Kind, Traits]:
    e, sc = cfg.enemies, cfg.score
    return {
        Kind.CROW: Traits(e.crow_hp, e.crow_speed, e.crow_entry, e.crow_reach, e.crow_windup, e.crow_cooldown,
                          (28, 20), sc.crow_down),
        Kind.GOLEM: Traits(e.golem_hp, e.golem_speed, 0.0, e.golem_reach, e.golem_windup, e.golem_cooldown,
                           (22, 6), sc.golem_down),                         # no entry: Golems wait as statues
        Kind.WARDEN: Traits(e.warden_hp, e.warden_speed, WARDEN_ENTRY, e.warden_reach, e.warden_windup,
                            e.warden_cooldown, (32, 8), sc.warden_down, e.warden_might),
        Kind.ARCHER: Traits(e.archer_hp, e.archer_speed, e.archer_entry, e.archer_reach, e.archer_windup,
                            e.archer_cooldown, (26, 16), sc.archer_down),
        Kind.CHARIOT: Traits(e.chariot_hp, e.chariot_speed, e.chariot_entry, e.archer_reach, e.archer_windup,
                             e.archer_cooldown, (30, 18), sc.chariot_down),
    }
