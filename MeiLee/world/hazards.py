"""Spikes, flame vents and blades."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ..level import COLUMNS, FIELD_W, TILE, Cell, Tile
from ..physics import Body, Box, headroom, is_solid, overlaps, supports
from ..routes import SPIKE_INSET
from .state import BLADE_HALF, Blade, Enemy, Mode
from .system import System
from .view import jump_rows

if TYPE_CHECKING:
    from .game import Game


class Hazards(System):
    """Spikes, flame vents and sliding blades: what they do, and who should mind them."""

    def __init__(self, game: Game) -> None:
        super().__init__(game)
        self.jump_rows = jump_rows(game.cfg)

    def touch(self, body: Body) -> bool:
        """Whether spikes, flames or blades touch the body."""
        box = body.box()
        for row in range(body.rows().start - 1, body.rows().stop + 1):
            for col in body.columns():
                tile = self.view.kind(col, row)
                if tile is Tile.SPIKES and overlaps(box, (col * TILE + 1, row * TILE + SPIKE_INSET,
                                                          col * TILE + 7, row * TILE + TILE)):
                    return True
        for col, row in self.game.vents[self.state.room]:
            if self.vent_burning((col, row)) and overlaps(box, self.flame_box(col, row)):
                return True
        return any(overlaps(box, blade.box()) for blade in self.state.blades)

    def hurt_hero(self) -> None:
        """Mei Lee touches a hazard."""
        if self.game.hero.vulnerable() and self.touch(self.state.player.body):
            self.game.hero.hurt(None, "hazard")

    def update_vents(self, dt: float) -> None:
        """Any figure over a resting vent sets it off; one that has burnt out and rested is ready again."""
        s, hz = self.state, self.cfg.hazards
        bodies = [s.player.body] + [e.body for e in s.enemies if e.mode not in (Mode.STATUE, Mode.DEFEATED)]
        boxes = [body.box() for body in bodies]
        for col, row in self.game.vents[s.room]:
            since = self.vent_since((col, row))
            if since is not None and since >= hz.vent_delay + hz.vent_active + hz.vent_rest:
                del s.vents_set_off[col, row]
                since = None
            if since is None and any(overlaps(box, self.flame_box(col, row)) for box in boxes):
                s.vents_set_off[col, row] = s.room_time
            elif since is not None and since - dt < hz.vent_delay <= since:
                s.events.append("flame")

    def vent_since(self, vent: Cell) -> float | None:
        """Time since a figure set the vent off, or None while it rests."""
        start = self.state.vents_set_off.get(vent)
        return None if start is None else self.state.room_time - start

    def vent_burning(self, vent: Cell) -> bool:
        """The flame burns from ``vent_delay`` after a figure stepped over the vent, for ``vent_active``."""
        since, hz = self.vent_since(vent), self.cfg.hazards
        return since is not None and hz.vent_delay <= since < hz.vent_delay + hz.vent_active

    def vent_hot(self, col: int, row: int) -> bool:
        """The vent has been set off and not burnt out yet: a foe waits for it to go out before stepping on."""
        since = self.vent_since((col, row))
        hz = self.cfg.hazards
        return since is not None and since < hz.vent_delay + hz.vent_active

    def flame_box(self, column: int, row: int) -> Box:
        """What the flame of the vent at (column, row) fills."""
        return column * TILE + 1, (row - self.cfg.hazards.vent_height) * TILE, column * TILE + 7, row * TILE

    def flame_ahead(self, enemy: Enemy, direction: int) -> bool:
        """A step on would take the foe into a burning flame that does not touch it yet."""
        b = enemy.body
        here, ahead = b.box(), (b.left + direction * 2, b.top, b.right + direction * 2, b.y)
        return any(self.vent_hot(col, row) and overlaps(ahead, self.flame_box(col, row))
                   and not overlaps(here, self.flame_box(col, row)) for col, row in self.game.vents[self.state.room])

    def update_blades(self, dt: float) -> None:
        """Blades slide to and fro over their floor."""
        for blade in self.state.blades:
            nx = blade.x + blade.vx * dt
            lead = math.floor((nx + math.copysign(BLADE_HALF, blade.vx)) / TILE)
            row = math.floor(blade.y / TILE)
            if (is_solid(self.enemy_view, lead, row) or not supports(self.enemy_view, lead, row + 1)
                    or not BLADE_HALF <= nx <= FIELD_W - BLADE_HALF
                    or self._low_ahead(lead, row, 1 if blade.vx > 0 else -1)):
                blade.vx = -blade.vx
            else:
                blade.x = nx

    def _low_ahead(self, col: int, row: int, direction: int) -> bool:
        """A ceiling too low to jump under on the blade's way, within ``hazards.blade_clearance`` tiles."""
        for c in range(col, col + direction * (self.cfg.hazards.blade_clearance + 1), direction):
            if not 0 <= c < COLUMNS or is_solid(self.enemy_view, c, row) or not supports(self.enemy_view, c, row + 1):
                return False                               # its way ends here, under an open sky
            if not headroom(self.view, c, row, self.jump_rows):
                return True
        return False

    def blades_near(self, enemy: Enemy, reach: float) -> list[tuple[Blade, int]]:
        """Blades on the foe's floor no further than ``reach`` from it, with the side each is on."""
        b, near = enemy.body, []
        for blade in self.state.blades:
            _, top, _, bottom = blade.box()
            if top < b.y and bottom > b.top and abs(blade.x - b.x) - b.half_width - BLADE_HALF <= reach:
                near.append((blade, 1 if blade.x > b.x else -1))
        return near

    def blade_ahead(self, enemy: Enemy, direction: int) -> bool:
        """A blade close ahead slides on the way the foe is going: it would only catch up with it."""
        return any(side == direction and blade.vx * direction > 0
                   for blade, side in self.blades_near(enemy, self.cfg.enemies.blade_wary))
