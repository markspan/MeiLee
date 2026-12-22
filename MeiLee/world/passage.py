"""Going from room to room.

Rooms that share a ``persist`` name keep their foes, and awake foes follow Mei Lee sideways between them.
"""

from __future__ import annotations

import math

from ..blocks import BlockState, Icicle
from ..level import FIELD_H, FIELD_W, ROWS, TILE, Marker, Room, realm
from ..physics import is_solid, ladder_x, supports
from .state import BUSY, Blade, Enemy, Follower, Kept, Kind, Mode, Pending
from .system import System
from .traits import MARKER_KIND


class Passage(System):
    """From room to room: what a room keeps, what is new in it, and who follows Mei Lee."""

    def use_exits(self) -> None:
        """Over an edge with an exit: on into the room beyond."""
        s, b = self.state, self.state.player.body
        exits = self.room.exits
        middle = b.y - b.height / 2
        moves = (("left", b.x < 0, FIELD_W, 0), ("right", b.x >= FIELD_W, -FIELD_W, 0),
                 ("up", middle < 0, 0, FIELD_H), ("down", middle > FIELD_H, 0, -FIELD_H))
        for side, crossed, dx, dy in moves:
            if crossed and side in exits:
                self.leave(side, exits[side])
                s.room = exits[side]
                b.x += dx
                b.y += dy
                b.apex += dy
                s.events.append("room")
                self.enter()
                return

    def leave(self, side: str, target: str) -> None:
        """Before Mei Lee goes through ``side``: a room that keeps its foes stores them, and its awake
        foes follow her if she goes sideways into a room of the same group."""
        s = self.state
        if not self.room.persist:
            s.arriving = []
            return
        for follower in s.arriving:                     # those still on their way have reached this room
            self._step_in(follower)
        follow = side in ("left", "right") and target in realm(self.game.rooms, s.room)
        going = [e for e in s.enemies if follow and e.mode not in (Mode.STATUE, Mode.DEFEATED)]
        s.kept[s.room] = Kept([e for e in s.enemies if e not in going],
                              [(k, c, r, max(0.0, due - s.room_time)) for k, c, r, due in s.pending])
        exit_x = FIELD_W if side == "right" else 0.0
        s.arriving = [Follower(e, self._follow_time(e, exit_x),
                               e.body.half_width + 1.0 if side == "right" else FIELD_W - e.body.half_width - 1.0)
                      for e in going]
        s.enemies = []

    def enter(self) -> None:
        """The room Mei Lee is in now, set out afresh (or as she left it, where foes are kept)."""
        s = self.state
        s.visited.add(s.room)
        s.room_time = 0.0
        s.vents_set_off.clear()
        kept = s.kept.pop(s.room, None) if self.room.persist else None
        s.enemies.clear()
        s.discs.clear()
        s.barrels.clear()
        s.bursts.clear()
        room = self.room
        s.blocks = BlockState([Icicle(col, row) for col, row in room.positions(Marker.ICICLE)])
        self.game.build_views()
        self.game.voyage.moor(aboard=s.player.mode is Mode.PUNT)
        for col, row in room.positions(Marker.WAYPOINT):       # from now on a new life begins here
            self.game.start = room.key, col, row
        s.blades = [Blade(ladder_x(c), r * TILE + TILE / 2, self.cfg.hazards.blade_speed)
                    for c, r in room.positions(Marker.BLADE)]
        if kept is not None:                            # back in a room that kept its foes
            s.enemies, s.pending = kept.enemies, kept.pending
        else:
            s.pending = self._first_foes(room)

    def _first_foes(self, room: Room) -> list[Pending]:
        """The foes of a room Mei Lee has not met yet, and how long after she comes in they appear."""
        traits = self.game.foes.traits
        return [(MARKER_KIND[m], c, r, traits[MARKER_KIND[m]].entry) for m, c, r in room.markers if m in MARKER_KIND]

    def call_chariot(self) -> None:
        """The weakened Warden's war chariot charges in from the room of this group it is in, met before or not."""
        s = self.state
        group = realm(self.game.rooms, s.room)
        for side in ("right", "left"):
            key = self.room.exits.get(side)
            while key in group and key != s.room:
                kept = s.kept.setdefault(key, Kept([], self._first_foes(self.game.rooms[key])))
                chariots = [e for e in kept.enemies if e.kind is Kind.CHARIOT and e.mode is not Mode.DEFEATED]
                chariots += [self.game.foes.new(k, c, r) for k, c, r, _ in kept.pending if k is Kind.CHARIOT]
                kept.enemies = [e for e in kept.enemies if not any(e is c for c in chariots)]
                kept.pending = [entry for entry in kept.pending if entry[0] is not Kind.CHARIOT]
                for e in chariots:
                    edge = e.body.half_width + 1.0
                    s.arriving.append(Follower(e, s.room_time + self.cfg.enemies.follow_delay,
                                               FIELD_W - edge if side == "right" else edge))
                key = self.game.rooms[key].exits.get(side)

    def _follow_time(self, enemy: Enemy, exit_x: float) -> float:
        """How long ``enemy`` takes to reach the edge Mei Lee left by (getting up first if it is down)."""
        busy = enemy.timer if enemy.mode in BUSY else 0.0
        walk = abs(exit_x - enemy.body.x) / self.game.foes.traits[enemy.kind].speed
        return max(self.cfg.enemies.follow_delay, busy + walk)

    def followers_arrive(self) -> None:
        """Foes that followed Mei Lee step in when their time comes."""
        s = self.state
        for follower in [f for f in s.arriving if f.due <= s.room_time]:
            s.arriving.remove(follower)
            self._step_in(follower)
            s.events.append("enemy")

    def _step_in(self, follower: Follower) -> None:
        """Put a following foe just inside the edge, standing on the floor below where it left."""
        s, enemy = self.state, follower.enemy
        b = enemy.body
        b.x = follower.x
        column = math.floor(b.x / TILE)
        row = max(1, round(b.y / TILE))
        while row < ROWS and not (supports(self.enemy_view, column, row)
                                  and not is_solid(self.enemy_view, column, row - 1)):
            row += 1
        if row < ROWS:
            b.y = float(row * TILE)
        b.vx = b.vy = 0.0
        b.grounded, b.apex = True, b.y
        b.facing = 1 if s.player.body.x >= b.x else -1
        if enemy.mode is Mode.DOWN:
            enemy.hp = self.game.foes.traits[enemy.kind].hp
        enemy.climb_dir = 0
        enemy.begin(Mode.STAND)
        s.enemies.append(enemy)
