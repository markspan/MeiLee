"""The Crows."""

from __future__ import annotations

from ..physics import ladder_x
from .footwork import ALIGN
from .state import Enemy, Kind, Mode
from .tactics import SAME_LEVEL, Tactics


class Crow(Tactics):
    """Closes in on Mei Lee, by the ladders if need be, and swings its staff."""

    kind = Kind.CROW

    def think(self, enemy: Enemy, dt: float) -> None:
        b, pb, footwork = enemy.body, self.state.player.body, self.game.footwork
        dx, same_floor = pb.x - b.x, abs(pb.y - b.y) <= SAME_LEVEL
        if (same_floor and self.try_windup(enemy)) or footwork.follow_route(enemy):
            return
        if same_floor:
            if abs(dx) > b.half_width + pb.half_width + 4:
                footwork.walk(enemy, 1 if dx > 0 else -1)
            else:
                b.facing = 1 if dx >= 0 else -1
                enemy.halt()
            return
        ladder = None if footwork.below_her(enemy) else footwork.choose_ladder(enemy)
        if ladder is not None:
            self._make_for(enemy, *ladder)
        elif abs(dx) > 4:
            footwork.walk(enemy, 1 if dx > 0 else -1)
        else:
            enemy.halt()

    def _make_for(self, enemy: Enemy, col: int, direction: int) -> None:
        """To the ladder in column ``col``, and up or down it."""
        b, x = enemy.body, ladder_x(col)
        if abs(b.x - x) > ALIGN:
            self.game.footwork.walk(enemy, 1 if x > b.x else -1)
            return
        b.x, b.vx, enemy.mode, enemy.climb_dir = x, 0.0, Mode.CLIMB, direction
        b.half_width = self.cfg.player.climb_width / 2
