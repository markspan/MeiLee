"""Drums, ice, crumbling ledges and icicles; what they are is in :mod:`MeiLee.blocks`."""

from __future__ import annotations

import math

from ..blocks import Icicle
from ..items import Burst
from ..level import TILE, Cell, Tile
from ..physics import Body, is_solid, ladder_x, overlaps
from .state import UNTOUCHABLE, Controls, Mode
from .system import System


class Contraptions(System):
    """Building blocks with a will of their own: drums, ice, crumbling ledges and icicles."""

    def drum_throws(self, c: Controls) -> bool:
        """Mei Lee has landed on a drum: up she goes, unless down is held."""
        p, b = self.state.player, self.state.player.body
        if c.down or not any(self.view.kind(*place) is Tile.DRUM for place in self._underfoot(b)):
            return False
        b.take_off(b.vx, -self.cfg.blocks.drum_jump)
        p.mode, p.anim = Mode.AIR, 0.0
        self.state.bursts.append(Burst("boom", b.x, b.y, self.state.time))
        self.state.events.append("drum")
        return True

    def slide(self, speed: float, want: float, dt: float) -> float:
        """Mei Lee's speed along the floor: what she wants at once, but on ice only little by little."""
        if not all(self.view.kind(*place) in (Tile.ICE, Tile.AIR) for place in self._underfoot(self.state.player.body)):
            return want
        step = self.cfg.blocks.ice_grip * dt
        return min(want, speed + step) if want > speed else max(want, speed - step)

    def update_ledges(self, dt: float) -> None:
        """Crumbling ledges give way under any figure's feet, and come back."""
        s, bc = self.state, self.cfg.blocks
        ledges, blocks = self.game.ledges[s.room], s.blocks
        if not ledges:
            return
        for body in (s.player.body, *(e.body for e in s.enemies if e.mode is not Mode.STATUE)):
            if body.grounded:
                for place in self._underfoot(body):
                    if place in ledges and place not in blocks.trodden:
                        blocks.trodden[place] = 0.0
                        s.events.append("creak")
        for place in list(blocks.trodden):
            blocks.trodden[place] += dt
            if blocks.trodden[place] >= bc.crumble_hold + bc.crumble_back:
                del blocks.trodden[place]
        fallen = {place for place, since in blocks.trodden.items() if since >= bc.crumble_hold}
        if fallen != blocks.fallen:
            for col, row in fallen - blocks.fallen:
                s.bursts.append(Burst("splinters", ladder_x(col), row * TILE + 3, s.time))
            if fallen - blocks.fallen:
                s.events.append("crumble")
            blocks.fallen = fallen
            self.game.build_views()

    def _underfoot(self, body: Body) -> list[Cell]:
        """The tiles a body stands on (or has just landed on)."""
        row = round(body.y / TILE)
        return [(col, row) for col in body.columns()]

    def update_icicles(self, dt: float) -> None:
        """Icicles tremble over Mei Lee's head, fall, and break on the first thing they meet."""
        bc, player = self.cfg.blocks, self.state.player.body
        for ice in self.state.blocks.icicles:
            if ice.growing > 0:
                ice.growing -= dt
            elif ice.shaking is None:
                near = abs(player.x - ice.x) <= bc.icicle_reach and player.y > ice.tip
                if near and self._open_below(ice, player.top):
                    ice.shaking = 0.0
                    self.state.events.append("crack")
            elif ice.shaking < bc.icicle_delay:
                ice.shaking += dt
            else:
                ice.speed = min(ice.speed + self.cfg.player.gravity * dt, self.cfg.player.max_fall)
                ice.drop += ice.speed * dt
                if self._icicle_hits(ice) or is_solid(self.view, ice.column, math.floor(ice.tip / TILE)):
                    self._break_icicle(ice)

    def _open_below(self, ice: Icicle, y: float) -> bool:
        """Nothing solid between the icicle and the height ``y``."""
        return not any(is_solid(self.view, ice.column, r) for r in range(ice.row, math.floor(y / TILE) + 1))

    def _icicle_hits(self, ice: Icicle) -> bool:
        box = ice.box()
        for enemy in self.state.enemies:
            if enemy.mode not in UNTOUCHABLE and overlaps(box, enemy.body.box()):
                self.game.foes.damage(enemy, self.cfg.blocks.icicle_damage, enemy.body.facing)
                return True
        if self.game.hero.vulnerable() and overlaps(box, self.state.player.body.box()):
            self.game.hero.hurt(ice.x, "icicle")
            return True
        return False

    def _break_icicle(self, ice: Icicle) -> None:
        self.state.bursts.append(Burst("shards", ice.x, ice.tip - 2, self.state.time))
        self.state.events.append("shatter")
        ice.shaking, ice.drop, ice.speed, ice.growing = None, 0.0, 0.0, self.cfg.blocks.icicle_back
