"""Seals, hidden jade and gates: a group of gates opens once every room that unlocks it has given up all it has."""

from __future__ import annotations

from ..level import Tile
from ..physics import overlaps, tile_box
from .system import System


class Locks(System):
    """Jade seals and hidden jade, and the gates they open."""

    def collect_seals(self) -> None:
        """Mei Lee takes every seal she touches."""
        b = self.state.player.body
        box = b.box()
        for row in b.rows():
            for col in b.columns():
                if self.view.kind(col, row) is Tile.SEAL and overlaps(box, tile_box(col, row, 1)):
                    self._collect(col, row)

    def _collect(self, col: int, row: int) -> None:
        s = self.state
        s.collected[s.room].add((col, row))
        self.game.add_score(self.cfg.score.seal)
        s.events.append("seal")
        self.open_gates()
        self.game.build_views()

    def open_gates(self) -> None:
        """Open the gate groups this room helps with, once all their rooms have given up their seals and gems."""
        s = self.state
        if self.game.seals_left() or self.game.gems_left():
            return
        for group in sorted(self.room.unlocks - s.open_groups):
            if all(not self.game.seals_left(k) and not self.game.gems_left(k)
                   for k, r in self.game.rooms.items() if group in r.unlocks):
                s.open_groups.add(group)
                self.game.add_score(self.cfg.score.gate)
                s.events.append("gate")
                self.game.build_views()
