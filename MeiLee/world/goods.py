"""Things to smash, roll, find and read; what they are is in :mod:`MeiLee.items`."""

from __future__ import annotations

import math

from ..items import Burst, Loot, RollingBarrel, Treasure, barrel_body, crate_holds, treasure_body
from ..level import COLUMNS, FIELD_H, FIELD_W, ROWS, TILE, Tile
from ..physics import EPS, Box, ladder_x, move, overlaps
from .state import Kind, Mode
from .system import System


class Goods(System):
    """Crates, barrels, treasures and books."""

    def struck(self, box: Box) -> None:
        """A blow that reaches a crate smashes it; one that reaches a barrel sends it rolling."""
        x0, y0, x1, y1 = box
        for row in range(max(0, math.floor(y0 / TILE)), min(ROWS - 1, math.floor((y1 - EPS) / TILE)) + 1):
            for col in range(max(0, math.floor(x0 / TILE)), min(COLUMNS - 1, math.floor((x1 - EPS) / TILE)) + 1):
                tile = self.view.kind(col, row)
                if tile is Tile.CRATE:
                    self.smash_crate(col, row)
                elif tile is Tile.BARREL:
                    self.roll_barrel(col, row, self.state.player.body.facing)
        s, ic = self.state, self.cfg.items
        for barrel in s.barrels:                          # a Golem's barrel, struck: back it goes
            if barrel.hostile and overlaps(box, barrel.body.box()):
                barrel.hostile, barrel.timer = False, ic.barrel_time
                barrel.hit.clear()
                barrel.body.vx = s.player.body.facing * ic.barrel_speed
                self.game.add_score(self.cfg.score.hit)
                s.events += ["roll", "deflect"]

    def smash_crate(self, col: int, row: int, by_player: bool = True) -> None:
        """To splinters; what was hidden in it pops out."""
        s, ic = self.state, self.cfg.items
        s.cleared[s.room].add((col, row))
        self.game.build_views()
        if by_player:
            self.game.add_score(self.cfg.score.crate)
        s.events.append("smash")
        x, y = ladder_x(col), float((row + 1) * TILE)
        s.bursts.append(Burst("splinters", x, y - TILE / 2, s.time))
        loot = crate_holds(s.room, col, row, ic)
        if loot is not None:
            body = treasure_body(x, y)
            body.vy, body.apex = -ic.treasure_pop, y
            s.treasures[s.room].append(Treasure(loot, body, falls=True, born=s.time))

    def roll_barrel(self, col: int, row: int, direction: int, hostile: bool = False) -> None:
        """A standing barrel starts to roll; a ``hostile`` one is after Mei Lee."""
        s, ic = self.state, self.cfg.items
        s.cleared[s.room].add((col, row))
        self.game.build_views()
        speed = self.cfg.enemies.golem_barrel_speed if hostile else ic.barrel_speed
        body = barrel_body(ladder_x(col), float((row + 1) * TILE), direction, speed)
        s.barrels.append(RollingBarrel(body, ic.barrel_time, hostile=hostile))
        s.events.append("roll")

    def update_barrels(self, dt: float) -> None:
        s, pc = self.state, self.cfg.player
        for barrel in list(s.barrels):
            b = barrel.body
            speed = b.vx
            result = move(b, self.view, dt, pc.gravity, pc.max_fall)
            barrel.spin += speed * dt / b.half_width
            barrel.timer -= dt
            if not -TILE <= b.x <= FIELD_W + TILE or b.y > FIELD_H + 2 * TILE:
                s.barrels.remove(barrel)                       # rolled out of the room
                continue
            if result.hit_wall:
                self._crash(barrel, speed)
                continue
            b.vx = speed
            stopped = barrel.timer <= 0 or self.game.hazards.touch(b)
            if self._hits_hero(barrel) if barrel.hostile else self._bowls_over(barrel):
                stopped = True
            if stopped:
                self._burst_barrel(barrel)

    def _crash(self, barrel: RollingBarrel, speed: float) -> None:
        """Into a wall: a crate there breaks, a standing barrel rolls on, this one is done."""
        b = barrel.body
        ahead = math.floor((b.x + math.copysign(b.half_width + 1, speed)) / TILE)
        for row in b.rows():
            tile = self.view.kind(ahead, row)
            if tile is Tile.CRATE:
                self.smash_crate(ahead, row)
            elif tile is Tile.BARREL:
                self.roll_barrel(ahead, row, 1 if speed > 0 else -1, barrel.hostile)
        self._burst_barrel(barrel)

    def _hits_hero(self, barrel: RollingBarrel) -> bool:
        if not self.game.hero.run_over(barrel.body):
            return False
        self.game.hero.hurt(barrel.body.x, "barrel")
        return True

    def _bowls_over(self, barrel: RollingBarrel) -> bool:
        """Mei Lee's barrel fells every foe on its way; only the Warden stops it. True when it is stopped."""
        b, stopped = barrel.body, False
        for enemy in self.state.enemies:
            if enemy.ident in barrel.hit or enemy.mode in (Mode.DOWN, Mode.DEFEATED):
                continue
            if overlaps(b.box(), enemy.body.box()):
                barrel.hit.add(enemy.ident)
                withstands = enemy.kind is Kind.WARDEN
                damage = self.cfg.items.barrel_damage if withstands else enemy.hp
                self.game.foes.damage(enemy, damage, 1 if b.vx > 0 else -1)
                stopped = stopped or withstands
        return stopped

    def _burst_barrel(self, barrel: RollingBarrel) -> None:
        s = self.state
        s.barrels.remove(barrel)
        s.bursts.append(Burst("staves", barrel.body.x, barrel.body.y - barrel.body.height / 2, s.time))
        s.events.append("burst")

    def update_treasures(self, dt: float) -> None:
        """What popped out of a crate falls to the floor."""
        s, pc = self.state, self.cfg.player
        treasures = s.treasures[s.room]
        for treasure in list(treasures):
            if treasure.falls:
                move(treasure.body, self.view, dt, pc.gravity, pc.max_fall)
                if treasure.body.y > FIELD_H + 2 * TILE:
                    treasures.remove(treasure)                 # fell out of the room

    def collect_treasures(self) -> None:
        """Coins, peaches and charms within Mei Lee's reach are hers."""
        s, sc, ic = self.state, self.cfg.score, self.cfg.items
        box = s.player.body.box()
        treasures = s.treasures[s.room]
        for treasure in list(treasures):
            if not overlaps(box, treasure.body.box()):
                continue
            treasures.remove(treasure)
            x, y = treasure.body.x, treasure.body.y - treasure.body.height
            s.bursts.append(Burst("sparkle", x, y, s.time))
            s.events.append("treasure")
            if treasure.kind is Loot.COINS:
                self.game.add_score(sc.coins)
                s.bursts.append(Burst("points", x, y, s.time, sc.coins))
            elif treasure.kind is Loot.PEACH:
                s.lives += 1
                s.events.append("extra life")
            elif s.charms < ic.charms_max:
                s.charms += 1
            else:
                self.game.add_score(sc.treasure_spare)
                s.bursts.append(Burst("points", x, y, s.time, sc.treasure_spare))

    def read_books(self) -> None:
        """Touching a book Mei Lee has not read yet opens the next page of the chronicle."""
        s, p = self.state, self.state.player
        if p.mode is Mode.DOWN:
            return
        box = p.body.box()
        for col, row in self.game.books[s.room]:
            if (col, row) in s.read[s.room]:
                continue
            if overlaps(box, (col * TILE + 1, (row - 1) * TILE, col * TILE + TILE - 1, (row + 1) * TILE)):
                s.read[s.room].add((col, row))
                s.reading, s.pages_read = s.pages_read, s.pages_read + 1
                self.game.add_score(self.cfg.score.book)
                s.events.append("book")
                return
