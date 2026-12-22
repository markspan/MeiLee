"""Mei Lee herself.

She runs, jumps (steerable in the air), climbs ladders and vines, ducks, punches when standing and does a flying
kick when fire is pressed while moving or in the air.
"""

from __future__ import annotations

import math

from ..items import Burst
from ..level import TILE, Tile
from ..physics import (
    EPS,
    FRICTION,
    Body,
    Box,
    climb,
    fits,
    floor_beside,
    ladder_below,
    ladder_overlaps,
    ladder_x,
    overlaps,
    widen,
)
from .state import GUARDED, UNTOUCHABLE, Controls, Mode, Phase, Player
from .system import System

EPS_X = 0.01                   # sideways tolerance when lining up with a net column (px)
HURT_LIFT = 60.0               # a blow lifts Mei Lee off her feet this fast (px/s)


class Hero(System):
    """Mei Lee: moving, fighting, falling and getting up again."""

    def update(self, c: Controls, pressed: bool, jump: bool, dt: float) -> None:
        """One tick of whatever Mei Lee is doing; ``pressed`` and ``jump`` are fresh presses of fire and up."""
        p, b, width = self.state.player, self.state.player.body, self.cfg.player.width
        p.invulnerable = max(0.0, p.invulnerable - dt)
        if (p.mode not in (Mode.CLIMB, Mode.DOWN) and b.half_width < width / 2
                and not widen(b, width / 2, self.view) and ladder_overlaps(self.view, b)):
            p.mode, b.vx, b.vy = Mode.CLIMB, 0.0, 0.0      # still in a shaft: back on the ladder
        match p.mode:
            case Mode.DOWN:
                self._down(dt)
            case Mode.CLIMB:
                self._climb(c, dt)
            case Mode.PUNT:
                self.game.voyage.punts(c, jump, dt)
            case Mode.SWIM:
                self.game.voyage.swims(dt)
            case Mode.SEARCH:
                self.game.voyage.searches(dt)
            case Mode.TROPHY:
                self.game.voyage.holds_up(dt)
            case Mode.PUNCH:
                self._punch(dt)
            case Mode.KICK:
                self._kick(dt)
            case Mode.RECOVER:
                self._recover(dt)
            case Mode.AIR:
                self._fly(c, pressed, dt)
            case _:
                self._on_foot(c, pressed, jump, dt)

    def _kick(self, dt: float) -> None:
        p, b, cb = self.state.player, self.state.player.body, self.cfg.combat
        self.strikes(self.attack_box("kick"), cb.kick_damage)
        result = self.game.physics(b, dt)
        p.anim += dt
        if result.landed or b.grounded:
            p.mode, p.timer, b.vx = Mode.RECOVER, cb.kick_recover, 0.0
            self._check_fall(result.fall)

    def _recover(self, dt: float) -> None:
        p, b = self.state.player, self.state.player.body
        p.timer -= dt
        b.vx = 0.0
        self.game.physics(b, dt)
        if p.timer <= 0:
            p.mode = Mode.STAND

    def _fly(self, c: Controls, pressed: bool, dt: float) -> None:
        """In the air: steer, catch a ladder, or kick."""
        p, b, h = self.state.player, self.state.player.body, c.horizontal
        if c.up and ladder_overlaps(self.view, b):
            self.start_climb()
            return
        if pressed and not self.game.peaceful():
            self._start_kick(h)
            return
        if h:
            b.vx, b.facing = h * self.cfg.player.air_speed, h
        p.anim += dt
        result = self.game.physics(b, dt)
        if result.landed and not self.game.contraptions.drum_throws(c):
            p.mode = Mode.STAND
            self._check_fall(result.fall)

    def _on_foot(self, c: Controls, pressed: bool, jump: bool, dt: float) -> None:
        """Standing, running or ducking."""
        p, b, pc, h = self.state.player, self.state.player.body, self.cfg.player, c.horizontal
        ducking = p.mode is Mode.DUCK
        if not b.grounded:
            self.set_height(pc.height)
            p.mode = Mode.AIR
            self.game.physics(b, dt)
            return
        if pressed and self._fire(h, ducking):
            return
        if not ducking and ((c.up and ladder_overlaps(self.view, b))
                            or (c.down and not jump and ladder_below(self.view, b))):
            self.start_climb()
            return
        if jump and not ducking:
            self.jump(h)
        elif c.down:
            p.mode, b.vx = Mode.DUCK, 0.0
            self.set_height(pc.duck_height)
        elif ducking and not fits(b, self.view, pc.height):
            b.vx = 0.0
        else:
            self.set_height(pc.height)
            b.vx = self.game.contraptions.slide(b.vx, h * pc.run_speed, dt)
            if h:
                b.facing = h
                p.anim += dt
            p.mode = Mode.RUN if h else Mode.STAND
        result = self.game.physics(b, dt)
        if result.landed:
            self._check_fall(result.fall)

    def _fire(self, h: int, ducking: bool) -> bool:
        """Fire on the ground: search by the river, else a flying kick on the move or a punch when standing."""
        if self.game.peaceful():
            self.game.voyage.start_search(h)
        elif h:
            self._start_kick(h)
        elif not ducking:
            self._start_punch()
        else:
            return False
        return True

    def jump(self, h: int) -> None:
        p, pc = self.state.player, self.cfg.player
        p.body.take_off(h * pc.run_speed, -pc.jump_speed)
        if h:
            p.body.facing = h
        p.mode, p.anim = Mode.AIR, 0.0
        self.state.events.append("jump")

    def start_climb(self) -> None:
        p, b = self.state.player, self.state.player.body
        self.set_height(self.cfg.player.height)
        p.mode, b.vx, b.vy = Mode.CLIMB, 0.0, 0.0
        b.x = ladder_x(b.column)
        b.half_width = self.cfg.player.climb_width / 2

    def _climb(self, c: Controls, dt: float) -> None:
        p, b, pc = self.state.player, self.state.player.body, self.cfg.player
        b.vx = b.vy = 0.0
        h = c.horizontal
        if p.slide:                                       # finish a move to the next net column first
            if self._climb_sideways(b, p.slide, pc.climb_speed * dt):
                p.anim += dt
                if abs(b.x - ladder_x(b.column)) < EPS_X:
                    p.slide = 0
                return
            p.slide = 0
        if h:
            level = floor_beside(self.view, b, h, pc.step_off_snap)
            if level is not None:
                b.y, b.facing, b.grounded, b.apex = level, h, True, level
                p.mode = Mode.RUN
                return
            if self._climb_sideways(b, h, pc.climb_speed * dt):
                p.anim += dt
                p.slide = 0 if abs(b.x - ladder_x(b.column)) < EPS_X else h
                return
        direction = int(c.down) - int(c.up)
        if not direction:
            return
        p.anim += dt
        result = climb(b, self.view, direction * pc.climb_speed * dt)
        if result.blocked and direction < 0:              # a ceiling over this net column: slide to an open one
            above = math.floor((b.top - EPS) / TILE)
            for side in (-1, 1):
                col = b.column + side
                if (self.view.kind(col, above) in (Tile.LADDER, Tile.AIR)
                        and self._climb_sideways(b, side, pc.climb_speed * dt)):
                    p.slide = side
                    break
        if result.stepped_off:
            p.mode, b.grounded, b.apex = Mode.STAND, True, b.y
        elif result.fell:
            p.mode, b.grounded, b.apex = Mode.AIR, False, b.y

    def _climb_sideways(self, b: Body, h: int, step: float) -> bool:
        """Across a wide net: move to the next climbable column if it holds the whole body."""
        centre = ladder_x(b.column)
        target_col = b.column + h if (b.x - centre) * h >= -EPS_X else b.column
        if not all(self.view.kind(target_col, r) is Tile.LADDER for r in b.rows()):
            return False
        target = ladder_x(target_col)
        b.x = min(b.x + step, target) if h > 0 else max(b.x - step, target)
        return True

    def _start_punch(self) -> None:
        p = self.state.player
        p.mode, p.timer, p.anim = Mode.PUNCH, self.cfg.combat.punch_time, 0.0
        p.body.vx = 0.0
        p.hit.clear()
        self.state.events.append("punch")

    def _punch(self, dt: float) -> None:
        p, cb = self.state.player, self.cfg.combat
        p.timer -= dt
        p.anim += dt
        p.body.vx = 0.0
        if cb.punch_time * 0.2 <= p.timer <= cb.punch_time * 0.75:
            box = self.attack_box("punch")
            self.strikes(box, cb.punch_damage)
            self.game.foes.return_fire(box, p.body.facing)
            self.game.goods.struck((box[0], box[1], box[2], p.body.y - 1))       # low enough for a crate
        self.game.physics(p.body, dt)
        if p.timer <= 0:
            p.mode = Mode.STAND

    def _start_kick(self, h: int) -> None:
        p, b, cb = self.state.player, self.state.player.body, self.cfg.combat
        self.set_height(self.cfg.player.height)
        if h:
            b.facing = h
        b.vx = b.facing * cb.kick_speed
        if b.grounded:
            b.take_off(b.vx, -cb.kick_lift)
        p.mode, p.anim = Mode.KICK, 0.0
        p.hit.clear()
        self.state.events.append("kick")

    def attack_box(self, kind: str) -> Box:
        """What a "punch" or a "kick" reaches from here."""
        b, cb = self.state.player.body, self.cfg.combat
        f = b.facing
        if kind == "punch":
            x0 = b.x + f * b.half_width
            x1 = x0 + f * cb.punch_reach
            y0, y1 = b.y - b.height * 0.85, b.y - b.height * 0.45
        else:
            x0, x1 = b.x, b.x + f * (b.half_width + cb.kick_reach)
            y0, y1 = b.y - b.height * 0.65, b.y - 2
        return min(x0, x1), y0, max(x0, x1), y1

    def strikes(self, box: Box, damage: int) -> None:
        p = self.state.player
        for enemy in self.state.enemies:
            if enemy.ident in p.hit or enemy.mode in UNTOUCHABLE:
                continue
            if overlaps(box, enemy.body.box()):
                p.hit.add(enemy.ident)
                if enemy.mode in GUARDED:                     # the crouched Warden: it glances off his scales
                    self.game.foes.glances_off(enemy, box)
                else:
                    self.game.foes.damage(enemy, damage, p.body.facing)
        if p.mode is Mode.KICK:
            self.game.goods.struck(box)

    def set_height(self, height: float) -> None:
        self.state.player.body.height = float(height)

    def _check_fall(self, fall: float) -> None:
        if fall > self.cfg.player.hurt_fall and self.vulnerable():
            self.hurt(None, "fall")

    def hurt(self, source_x: float | None, cause: str, might: int = 1) -> None:
        """A hit that counts as ``might`` blows: down, away from ``source_x``; the last blow of this life costs it."""
        s, p, cb = self.state, self.state.player, self.cfg.combat
        b = p.body
        if s.charms > 0:                                  # a paper charm takes the blow instead
            s.charms -= 1
            p.invulnerable = self.cfg.items.charm_grace
            s.bursts.append(Burst("charm", b.x, b.y - b.height / 2, s.time))
            s.events += ["charm", cause]
            return
        s.blows += might
        s.events += ["hurt", cause]
        if self.dying():
            s.lives -= 1
            s.events.append("death")
        self.set_height(self.cfg.player.height)
        direction = (1 if b.x >= source_x else -1) if source_x is not None else -b.facing
        p.mode, p.timer, p.anim = Mode.DOWN, cb.down_time, 0.0
        b.vx = direction * cb.knockback
        if b.grounded:
            b.take_off(b.vx, -HURT_LIFT)

    def stumble(self, source_x: float) -> None:
        """Thrown off her feet for a moment; this does not count as a blow."""
        p, b = self.state.player, self.state.player.body
        self.set_height(self.cfg.player.height)
        p.mode, p.timer, p.anim = Mode.DOWN, self.cfg.enemies.quake_stun, 0.0
        b.vx = (1 if b.x >= source_x else -1) * self.cfg.combat.knockback * 0.6
        self.state.events.append("stumble")

    def _down(self, dt: float) -> None:
        s, p = self.state, self.state.player
        b = p.body
        p.timer -= dt
        p.anim += dt
        b.vx *= max(0.0, 1.0 - FRICTION * dt)
        self.game.physics(b, dt)
        if p.timer <= 0 and b.grounded:
            if self.dying():
                if s.lives <= 0:
                    s.phase, s.phase_timer = Phase.GAME_OVER, 0.0
                    s.events.append("game over")
                else:
                    self._begin_again()
                return
            p.mode, b.vx = Mode.STAND, 0.0
            p.invulnerable = self.cfg.combat.invulnerable_time

    def _begin_again(self) -> None:
        """A new life, back where Mei Lee began. Seals, gates, score and treasures stay as they are."""
        s = self.state
        self.game.passage.leave("", self.game.start[0])     # rooms that keep their foes keep them; nobody follows
        s.blows, s.room = 0, self.game.start[0]
        s.player = Player(self.game.start_body(), invulnerable=self.cfg.combat.invulnerable_time,
                          fire_held=s.player.fire_held, up_held=s.player.up_held)
        s.events.append("room")
        self.game.passage.enter()

    def run_over(self, roller: Body) -> bool:
        """Something rolling (a barrel, the chariot) runs Mei Lee down only while she is on her feet.

        In the air she always clears it: a jump at any moment gets her over.
        """
        p = self.state.player
        if not overlaps(roller.box(), p.body.box()):
            p.cleared.discard(id(roller))                  # passed by: the next pass counts again
            return False
        if p.mode is Mode.AIR or not p.body.grounded or id(roller) in p.cleared:
            p.cleared.add(id(roller))                      # jumped over it: landing on its far side is safe
            return False
        return self.vulnerable()

    def vulnerable(self) -> bool:
        """Whether a blow would count now."""
        p, s = self.state.player, self.state
        return (p.mode is not Mode.DOWN and p.invulnerable <= 0 and s.phase is Phase.PLAYING
                and not s.warden_defeated)

    def blows_left(self) -> int:
        """Blows Mei Lee can still take in this life."""
        return max(0, self.cfg.game.blows_per_life - self.state.blows)

    def dying(self) -> bool:
        """Mei Lee has taken the last blow of this life (and lies there for a moment yet)."""
        return not self.blows_left() and not self.state.warden_defeated
