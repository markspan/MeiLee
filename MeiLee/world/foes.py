"""The foes: when they appear, what they are doing, and what a blow does to them."""

from __future__ import annotations

import math
from typing import TYPE_CHECKING

from ..items import Burst
from ..level import FIELD_W, TILE
from ..physics import FRICTION, Body, Box, climb, is_solid, ladder_x, overlaps, supports, widen
from .crow import Crow
from .golem import Golem
from .state import BUSY, UNTOUCHABLE, Disc, Enemy, Kind, Mode
from .system import System
from .tactics import Tactics
from .terracotta import Archer, Chariot
from .traits import SIZES, traits_of
from .warden import Warden

if TYPE_CHECKING:
    from .game import Game

class Foes(System):
    """The foes in the room and what they have in flight. What each kind makes of its chances is in its tactics."""

    def __init__(self, game: Game) -> None:
        super().__init__(game)
        self.traits = traits_of(game.cfg)
        self.tactics: dict[Kind, Tactics] = {each.kind: each(game) for each in (Crow, Golem, Warden, Archer, Chariot)}
        self._ident = 0

    def spawn(self) -> None:
        """Foes whose time has come appear."""
        s = self.state
        due = [entry for entry in s.pending if entry[3] <= s.room_time]
        for entry in due:
            s.pending.remove(entry)
            kind, col, row, _ = entry
            if kind is Kind.WARDEN and s.warden_defeated:
                continue
            s.enemies.append(self.new(kind, col, row))
            s.events.append("enemy")

    def new(self, kind: Kind, col: int, row: int) -> Enemy:
        """A fresh foe standing in the cell (col, row)."""
        e = self.cfg.enemies
        hw, height = SIZES[kind]
        self._ident += 1
        body = Body(ladder_x(col), float((row + 1) * TILE), hw, height, grounded=True)
        body.apex = body.y
        body.facing = 1 if self.state.player.body.x >= body.x else -1
        enemy = Enemy(self._ident, kind, body, self.traits[kind].hp)
        enemy.throw_timer = (e.archer_shoot_every / 2 if kind in (Kind.ARCHER, Kind.CHARIOT)
                             else e.warden_rest / 2)
        enemy.barrel_timer = e.golem_barrel_every / 2 if kind is Kind.GOLEM else 0.0
        enemy.leap_timer = e.golem_leap_every / 2
        if kind is Kind.GOLEM and e.golem_statues:
            enemy.mode = Mode.STATUE
        return enemy

    def update(self, dt: float) -> None:
        for enemy in self.state.enemies:
            self._update(enemy, dt)

    def _update(self, enemy: Enemy, dt: float) -> None:
        tactics = self.tactics[enemy.kind]
        enemy.tick(dt)
        tactics.tick(enemy, dt)
        if enemy.mode is Mode.STATUE:
            tactics.watch(enemy)
            return
        if enemy.mode in BUSY:
            self._wait(enemy, tactics, dt)
            return
        if enemy.mode is Mode.DEFEATED:
            enemy.body.vx = 0.0
            self.game.physics(enemy.body, dt, self.enemy_view)
            return
        if enemy.mode is Mode.CLIMB:
            self._climb(enemy, dt)
        elif enemy.mode is Mode.AIR:
            self._fly(enemy, tactics, dt)
        else:
            self._act(enemy, tactics, dt)
        if not tactics.fireproof and self.game.hazards.touch(enemy.body):
            enemy.anim, enemy.body.vx = 0.0, 0.0
            self.knock_down(enemy)
            self.state.events.append("knockdown")

    def _wait(self, enemy: Enemy, tactics: Tactics, dt: float) -> None:
        """Until the timer runs out; then a wind-up turns into its strike, and anything else is over."""
        b = enemy.body
        enemy.timer -= dt
        b.vx = b.vx * max(0.0, 1.0 - FRICTION * dt) if enemy.mode is Mode.STAGGER else 0.0
        self.game.physics(b, dt, self.enemy_view)
        if enemy.timer > 0:
            return
        if enemy.mode is Mode.WINDUP:
            tactics.release(enemy)
            return
        if enemy.mode is Mode.DOWN:
            enemy.hp = self.traits[enemy.kind].hp
        enemy.mode = Mode.STAND

    def _fly(self, enemy: Enemy, tactics: Tactics, dt: float) -> None:
        """A leap or a hop keeps its sideways speed until it lands."""
        enemy.body.vx = enemy.leap_vx
        result = self.game.physics(enemy.body, dt, tactics.air_view(enemy))
        if result.landed or enemy.body.grounded:
            tactics.lands(enemy)

    def _act(self, enemy: Enemy, tactics: Tactics, dt: float) -> None:
        if not enemy.body.grounded:
            enemy.body.vx = 0.0
        elif not self.game.footwork.dodge_blade(enemy):
            tactics.think(enemy, dt)
        self.game.physics(enemy.body, dt, self.enemy_view)

    def _climb(self, enemy: Enemy, dt: float) -> None:
        b = enemy.body
        result = climb(b, self.enemy_view, enemy.climb_dir * self.cfg.enemies.crow_climb * dt)
        if result.stepped_off:
            enemy.mode, b.grounded, b.apex = Mode.STAND, True, b.y
        elif result.fell:
            enemy.mode, b.grounded, b.apex = Mode.STAND, False, b.y
        elif result.blocked:
            enemy.climb_dir = -enemy.climb_dir
        if enemy.mode is not Mode.CLIMB:
            widen(b, SIZES[enemy.kind][0], self.enemy_view)

    def damage(self, enemy: Enemy, damage: int, direction: int) -> None:
        """A blow lands: the foe reels in ``direction``, or goes down when its strength is spent."""
        s, tactics = self.state, self.tactics[enemy.kind]
        enemy.hp -= tactics.weighs(enemy, damage)
        if enemy.hp > 0:
            self.game.add_score(self.cfg.score.hit)
            s.events.append("hit")
            tactics.flinches(enemy, direction)
            tactics.reels(enemy)
            return
        s.events.append("knockdown")
        enemy.anim = 0.0
        enemy.body.vx = 0.0
        tactics.falls(enemy)
        self.game.add_score(self.traits[enemy.kind].score)

    def knock_down(self, enemy: Enemy) -> None:
        """Down for ``down_time``; in the Warden's rooms the ``boss_falls``-th fall is for good."""
        e = self.cfg.enemies
        enemy.falls += 1
        if self.state.room in self.game.boss_rooms and 0 < e.boss_falls <= enemy.falls:
            enemy.mode, enemy.timer, enemy.route = Mode.DEFEATED, 0.0, []
        else:
            enemy.mode, enemy.timer = Mode.DOWN, e.down_time

    def glances_off(self, enemy: Enemy, box: Box) -> None:
        """The crouched or roaring Warden: a blow glances off his scales."""
        s, b = self.state, enemy.body
        x = b.left if s.player.body.x < b.x else b.right
        s.bursts.append(Burst("glance", x, (max(box[1], b.top) + min(box[3], b.y)) / 2, s.time))
        s.events.append("deny")

    def return_fire(self, box: Box, facing: int) -> None:
        """Mei Lee's fist meets a fireball: back it goes, faster than it came."""
        s, e = self.state, self.cfg.enemies
        for disc in s.discs:
            if disc.kind == "fire" and not disc.returned and disc.vx * facing < 0 and overlaps(box, disc.box()):
                disc.vx, disc.returned = -disc.vx * e.warden_return, True
                s.bursts.append(Burst("glance", disc.x, disc.y, s.time))
                s.events.append("deflect")

    def _singe(self, disc: Disc) -> bool:
        """Fire that Mei Lee sent back reaches a foe."""
        for enemy in self.state.enemies:
            if enemy.mode not in UNTOUCHABLE and overlaps(disc.box(), enemy.body.box()):
                self.state.bursts.append(Burst("embers", disc.x, disc.y, self.state.time))
                self.damage(enemy, self.cfg.enemies.warden_singe, 1 if disc.vx > 0 else -1)
                if enemy.mode not in UNTOUCHABLE:
                    self.tactics[enemy.kind].singed(enemy)
                return True
        return False

    def _spent(self, disc: Disc) -> bool:
        """A missile has left the room, hit a wall or the floor, or run off the edge of its floor."""
        col, row = math.floor(disc.x / TILE), math.floor(disc.y / TILE)
        if not 0 <= disc.x <= FIELD_W or is_solid(self.enemy_view, col, row):
            return True
        return disc.kind == "wave" and not supports(self.enemy_view, col, row + 1)

    def update_discs(self, dt: float) -> None:
        """Fireballs and bolts fly on until they hit something."""
        s = self.state
        for disc in list(s.discs):
            if disc not in s.discs:
                continue                                             # gone with the act that has just ended
            disc.x += disc.vx * dt
            disc.y += disc.vy * dt
            if self._spent(disc):
                s.discs.remove(disc)
                if disc.kind == "rain":
                    s.bursts.append(Burst("embers", disc.x, disc.y, s.time))
            elif disc.returned:
                if self._singe(disc) and disc in s.discs:
                    s.discs.remove(disc)
            elif self.game.hero.vulnerable() and overlaps(disc.box(), s.player.body.box()):
                s.discs.remove(disc)
                self.game.hero.hurt(disc.x, disc.kind, disc.might)
