"""The terracotta army: archers and the war chariot."""

from __future__ import annotations

import math

from ..level import FIELD_W, TILE, Tile
from ..physics import is_solid
from .state import Disc, Enemy, Kind, Mode
from .tactics import SAME_LEVEL, STRIKE_SHOW_TIME, Tactics

ARCHER_AIM = 22.0              # a crossbow bolt flies this high above the archer's feet (px)
CHARIOT_AIM = 26.0             # ... and this high above the chariot's wheels (px)
CHARIOT_MARGIN = 12.0          # the chariot turns this close to the room's edges (px)


class Archer(Tactics):
    """A terracotta archer: keeps its range and shoots bolts at chest height."""

    kind = Kind.ARCHER

    def think(self, enemy: Enemy, dt: float) -> None:
        """Keep the range, turn to face Mei Lee and loose a bolt at chest height when she is on the same floor."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        dx = pb.x - b.x
        b.facing = 1 if dx >= 0 else -1
        enemy.throw_timer -= dt
        if self.try_windup(enemy):
            return
        same_floor = abs(pb.y - b.y) < SAME_LEVEL * 4
        if enemy.throw_timer <= 0 and same_floor and abs(dx) > 20 and self.game.hero.vulnerable():
            enemy.throw_timer = e.archer_shoot_every
            enemy.throws += 1
            y = b.y - ARCHER_AIM
            self.state.discs.append(Disc(b.x + b.facing * (b.half_width + 4), y, b.facing * e.bolt_speed, True,
                                         "bolt"))
            self.state.events.append("shoot")
            b.vx = 0.0
            enemy.begin(Mode.STRIKE, STRIKE_SHOW_TIME * 2)
            return
        if self.game.footwork.follow_route(enemy):
            return
        if abs(dx) > e.archer_keep_away:
            self.game.footwork.walk(enemy, b.facing)
        elif abs(dx) < e.archer_keep_away / 2:
            self.game.footwork.walk(enemy, -b.facing)          # step back to keep the range
            b.facing = 1 if dx >= 0 else -1
        else:
            enemy.halt()


class Chariot(Tactics):
    """The war chariot: races from wall to wall over whoever is on the floor."""

    kind = Kind.CHARIOT

    def think(self, enemy: Enemy, dt: float) -> None:
        """Race from wall to wall, trampling Mei Lee unless she is above it; the rider shoots bolts."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        if b.facing == 0:
            b.facing = 1
        ahead = math.floor((b.x + b.facing * (b.half_width + 2)) / TILE)
        row = math.floor((b.y - 2) / TILE)
        near_edge = not CHARIOT_MARGIN <= b.x + b.facing * b.half_width <= FIELD_W - CHARIOT_MARGIN
        kind = self.enemy_view.kind(ahead, row)
        if not near_edge and kind is Tile.CRATE:
            self.game.goods.smash_crate(ahead, row, by_player=False)          # straight through a crate
        elif not near_edge and kind is Tile.BARREL:
            self.game.goods.roll_barrel(ahead, row, b.facing, hostile=True)   # a barrel bowls on ahead of it
        elif near_edge or is_solid(self.enemy_view, ahead, row):
            b.facing = -b.facing                                    # wheel round at the wall
        b.vx, enemy.mode = b.facing * e.chariot_speed, Mode.RUN
        enemy.throw_timer -= dt
        facing_her = (pb.x - b.x) * b.facing > 0
        if enemy.throw_timer <= 0 and facing_her and abs(pb.y - b.y) < SAME_LEVEL * 4 and self.game.hero.vulnerable():
            enemy.throw_timer = e.chariot_shoot_every
            self.state.discs.append(Disc(b.x + b.facing * 6, b.y - CHARIOT_AIM, b.facing * e.bolt_speed, True, "bolt"))
            self.state.events.append("shoot")
        if self.game.hero.run_over(b):
            self.game.hero.hurt(b.x, "trampled")
