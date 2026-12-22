"""The stone Golems."""

from __future__ import annotations

import math

from ..items import BARREL_HALF, RollingBarrel, barrel_body
from ..level import TILE, Tile
from ..physics import EPS, Body, is_solid, overlaps, supports
from .state import Enemy, Kind, Mode
from .tactics import SAME_LEVEL, STRIKE_SHOW_TIME, Tactics

BARREL_RANGE = 56.0            # a Golem rolls barrels at Mei Lee only when she is further away than this (px)
SHAKE_TIME = 0.4               # how long the ground shakes when a Golem lands (s)


class Golem(Tactics):
    """Sleeps as a statue; awake it strikes low, leaps to Mei Lee's floor, drops down to her and rolls barrels."""

    kind = Kind.GOLEM

    def watch(self, enemy: Enemy) -> None:
        """A Golem statue wakes when Mei Lee comes past it on its floor, or close above or below."""
        e, b, p = self.cfg.enemies, enemy.body, self.state.player.body
        if abs(p.x - b.x) <= e.golem_wake_range and abs(p.y - b.y) <= e.golem_wake_height:
            enemy.begin(Mode.STAGGER, e.golem_wake_time)
            b.facing = 1 if p.x >= b.x else -1
            enemy.leap_timer = e.golem_leap_every / 2
            self.state.events.append("awaken")

    def think(self, enemy: Enemy, dt: float) -> None:
        """Close in; leap to Mei Lee's floor or over what is in the way; drop down to her; roll barrels at her."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        dx, rise = pb.x - b.x, b.y - pb.y
        direction = 1 if dx > 0 else -1
        if (abs(rise) <= SAME_LEVEL and self.try_windup(enemy)) or self.game.footwork.follow_route(enemy):
            return
        if abs(rise) <= SAME_LEVEL:
            self._close_in(enemy, dx, direction)
            return
        reach = e.golem_jump ** 2 / (2 * self.cfg.player.gravity) - 4
        if 0 < rise <= reach and abs(dx) <= 80 and enemy.leap_timer <= 0 and self._headroom(b):
            b.facing, b.vx = direction, 0.0                             # up to her floor
            enemy.begin(Mode.WINDUP, e.golem_crouch, "leap")
        elif abs(dx) > 4:
            self.game.footwork.walk(enemy, direction, drop=rise < 0)    # down to her floor
        else:
            enemy.halt()

    def _close_in(self, enemy: Enemy, dx: float, direction: int) -> None:
        """On her floor: roll a barrel, clear or leap over what is in the way, or walk up to her."""
        b, pb, e, view = enemy.body, self.state.player.body, self.cfg.enemies, self.enemy_view
        if (enemy.barrel_timer <= 0 < e.golem_barrel_every and abs(dx) > BARREL_RANGE
                and self.game.hero.vulnerable() and self._room_for_barrel(enemy, direction)):
            b.facing, b.vx = direction, 0.0
            enemy.begin(Mode.WINDUP, e.golem_heave, "barrel")
            enemy.barrel_timer = e.golem_barrel_every
            return
        if abs(dx) <= b.half_width + pb.half_width + 4:
            b.facing = direction
            enemy.halt()
            return
        ahead = math.floor((b.x + direction * (b.half_width + 1)) / TILE)
        row = round(b.y / TILE) - 1
        if view.kind(ahead, row) is Tile.BARREL and enemy.barrel_timer <= 0:
            self.game.goods.roll_barrel(ahead, row, direction, hostile=True)      # a standing barrel: send it at her
            enemy.barrel_timer = e.golem_barrel_every
            b.facing, b.vx = direction, 0.0
            enemy.begin(Mode.STRIKE, STRIKE_SHOW_TIME * 2, "barrel")
            return
        if is_solid(view, ahead, row) and enemy.leap_timer <= 0 and self._headroom(b):
            b.facing = direction                                    # over the crate or step in the way
            enemy.begin(Mode.WINDUP, e.golem_crouch, "leap")
            return
        self.game.footwork.walk(enemy, direction)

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

    def release(self, enemy: Enemy) -> None:
        if enemy.action == "leap":
            self._leap(enemy)
            return
        if enemy.action == "barrel":
            self._roll(enemy)
            enemy.begin(Mode.STRIKE, STRIKE_SHOW_TIME)
            return
        super().release(enemy)

    def _leap(self, enemy: Enemy) -> None:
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
        b.take_off(vx, -e.golem_jump)
        b.facing = 1 if vx > 0 else -1
        enemy.leap_vx = vx
        enemy.begin(Mode.AIR, enemy.timer, "")
        enemy.leap_timer = e.golem_leap_every
        self.state.events.append("leap")

    def _roll(self, enemy: Enemy) -> None:
        """Roll the barrel held overhead at Mei Lee."""
        b, e = enemy.body, self.cfg.enemies
        if not self._room_for_barrel(enemy, b.facing):
            return
        x = b.x + b.facing * (b.half_width + BARREL_HALF + 1)
        body = barrel_body(x, b.y, b.facing, e.golem_barrel_speed)
        self.state.barrels.append(RollingBarrel(body, self.cfg.items.barrel_time, hostile=True))
        self.state.events.append("roll")

    def lands(self, enemy: Enemy) -> None:
        """The ground shakes: Mei Lee close by on the same floor is thrown off her feet, or crushed."""
        s, b, pb, e = self.state, enemy.body, self.state.player.body, self.cfg.enemies
        super().lands(enemy)
        s.shake = SHAKE_TIME
        s.events.append("quake")
        if not self.game.hero.vulnerable() or not pb.grounded or abs(pb.y - b.y) > SAME_LEVEL:
            return
        if overlaps(b.box(), pb.box()):
            self.game.hero.hurt(b.x, "crushed")
        elif abs(pb.x - b.x) <= e.quake_reach:
            self.game.hero.stumble(b.x)
