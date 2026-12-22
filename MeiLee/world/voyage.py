"""Mei Lee on the river. The punt and the hiding places are described in :mod:`MeiLee.river`."""

from __future__ import annotations

from ..items import Burst
from ..level import TILE, Cell, Tile
from ..physics import ladder_overlaps, ladder_x, overlaps
from ..river import DECK, PUNT_HALF, STERN, SWIM_DEPTH, Punt, hide_box, mooring, punt_reach
from .state import Controls, Mode
from .system import System


class Voyage(System):
    """On the river: the punt, the water, and the search for hidden jade."""

    def update(self, c: Controls, dt: float) -> None:
        """Landing in the punt, or in the water; the punt glides on when Mei Lee has left it."""
        s, p = self.state, self.state.player
        b, punt, row = p.body, s.punt, self.game.rivers[s.room]
        if punt is None or row is None:
            return
        if p.mode is not Mode.PUNT and punt.vx:                         # it loses its way without her
            punt.vx = min(0.0, punt.vx + self.cfg.river.punt_glide * 2 * dt)
            limit = max(punt_reach(self.room, row, punt.x), PUNT_HALF)   # but stays in the room
            punt.x = max(min(limit, punt.x), punt.x + punt.vx * dt)
        if p.mode in (Mode.PUNT, Mode.SWIM) or b.vy < 0 or (p.mode is Mode.CLIMB and not c.down):
            return
        surface = row * TILE
        if surface - DECK <= b.y and abs(b.x - punt.x) <= PUNT_HALF:
            self._upright(Mode.PUNT)
            s.events.append("aboard")
            self._stand_in(punt, row)
        elif b.y > surface + 1 and self.view.kind(b.column, row) is Tile.WATER:
            self._upright(Mode.SWIM)
            b.y, b.vx, b.vy, b.grounded = surface + SWIM_DEPTH, 0.0, 0.0, False
            s.bursts.append(Burst("splash", b.x, surface, s.time))
            s.events.append("splash")

    def punts(self, c: Controls, jump: bool, dt: float) -> None:
        """Poling downstream: left pushes, the current carries nobody back; up is a jump ashore or a climb."""
        s, p = self.state, self.state.player
        b, punt, rc, row = p.body, s.punt, self.cfg.river, self.game.rivers[s.room]
        if punt is None or row is None:
            p.mode = Mode.AIR
            return
        h = c.horizontal
        if h:
            b.facing = h
        if c.up and ladder_overlaps(self.view, b):
            self.game.hero.start_climb()
            return
        if jump:
            self.game.hero.jump(h)
            return
        want = -rc.punt_speed if h < 0 else 0.0
        step = rc.punt_glide * dt
        punt.vx = max(want, punt.vx - step) if want < punt.vx else min(want, punt.vx + step)
        limit = punt_reach(self.room, row, punt.x)
        punt.x = max(limit, punt.x + punt.vx * dt)
        if punt.x == limit:
            punt.vx = 0.0
        if h < 0 and punt.vx < 0:
            before = int(punt.stroke / rc.stroke_time)
            punt.stroke += dt
            if int(punt.stroke / rc.stroke_time) != before:
                s.events.append("pole")
        else:
            punt.stroke = 0.0
        self._stand_in(punt, row)

    def _upright(self, mode: Mode) -> None:
        """Mei Lee at her full size, whatever she was doing."""
        p = self.state.player
        self.game.hero.set_height(self.cfg.player.height)
        p.body.half_width = self.cfg.player.width / 2
        p.mode, p.timer, p.anim = mode, 0.0, 0.0

    def _stand_in(self, punt: Punt, row: int) -> None:
        b = self.state.player.body
        b.x, b.y, b.vx, b.vy, b.grounded = punt.x + STERN, row * TILE - DECK, 0.0, 0.0, True
        b.apex = b.y

    def swims(self, dt: float) -> None:
        """Back to the punt, through whatever stands in the water; it is never far."""
        s, p = self.state, self.state.player
        b, punt = p.body, s.punt
        assert punt is not None
        away, step = punt.x + STERN - b.x, self.cfg.river.swim_speed * dt
        p.anim += dt
        if abs(away) > PUNT_HALF:
            b.facing = 1 if away > 0 else -1
            b.x += b.facing * step
            return
        p.mode = Mode.PUNT
        s.events.append("aboard")

    def moor(self, aboard: bool) -> None:
        """The punt in a new room: under Mei Lee's feet if she came in it, otherwise at the mooring."""
        s = self.state
        place = mooring(self.room)
        if place is None:
            s.punt = None
            if s.player.mode in (Mode.PUNT, Mode.SWIM):
                s.player.mode = Mode.AIR
        elif aboard and s.punt is not None:
            s.punt.x = s.player.body.x - STERN
        else:
            s.punt = Punt(place)

    def spot(self) -> Cell | None:
        """The hiding place within Mei Lee's reach that she has not searched yet (the nearest one)."""
        s, b = self.state, self.state.player.body
        reach = self.cfg.river.search_reach
        box = (b.left - reach, b.top, b.right + reach, b.y)
        near = [place for place in self.game.hides[s.room]
                if place not in s.searched[s.room] and overlaps(box, hide_box(*place))]
        return min(near, key=lambda place: abs(ladder_x(place[0]) - b.x), default=None)

    def start_search(self, h: int) -> None:
        """Kneel, turned to the nearest hiding place (or where she was going)."""
        s, p = self.state, self.state.player
        self.game.hero.set_height(self.cfg.player.height)
        spot = self.spot()
        if spot is not None and abs(ladder_x(spot[0]) - p.body.x) > 2:
            p.body.facing = 1 if ladder_x(spot[0]) > p.body.x else -1
        elif h:
            p.body.facing = h
        p.mode, p.timer, p.anim, p.body.vx = Mode.SEARCH, self.cfg.river.search_time, 0.0, 0.0
        s.events.append("search")

    def searches(self, dt: float) -> None:
        """Kneeling at a spot; when she is done the hiding place there gives up what it has."""
        s, p = self.state, self.state.player
        p.timer -= dt
        p.anim += dt
        p.body.vx = 0.0
        self.game.physics(p.body, dt)
        if p.timer > 0:
            return
        p.mode = Mode.STAND
        spot = self.spot()
        if spot is None:
            return
        col, row = spot
        s.searched[s.room].add(spot)
        x, y = ladder_x(col), (row + 1) * TILE - 7.0
        s.bursts.append(Burst("leaves", x, y, s.time))
        if spot not in self.game.gems[s.room]:
            s.events.append("empty")
            return
        p.mode, p.timer, p.anim = Mode.TROPHY, self.cfg.river.trophy_time, 0.0
        s.events.append("gem")
        self.game.add_score(self.cfg.score.gem)

    def holds_up(self, dt: float) -> None:
        """The jade held high for all to see; then, if it was the last piece, the gate opens."""
        p = self.state.player
        p.timer -= dt
        p.anim += dt
        p.body.vx = 0.0
        self.game.physics(p.body, dt)
        if p.timer <= 0:
            p.mode = Mode.STAND
            self.game.locks.open_gates()
