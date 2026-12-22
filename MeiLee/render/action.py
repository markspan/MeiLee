"""Painting the figures and the fight."""

from __future__ import annotations

import math

import pygame

from ..animation import (
    Pose,
    dragon_pose,
    dragon_turn,
    enemy_flash,
    enemy_pose,
    player_flash,
    player_pose,
    player_visible,
    punting_pose,
    turned_front,
)
from ..bursts import draw_burst
from ..level import ROWS, TILE
from ..palette import mix
from ..physics import is_solid, supports
from ..world import SHAKE_TIME, Enemy, Game, Kind, Mode
from .kit import Painter

HELD_BARREL = 62                       # units above a Golem's feet where the barrel it heaves sits
HIND_LEGS = 33                      # the Dragon Warden's hind legs are this far behind him (units)
JAWS = (13.0, 35.0)                    # where the fire gathers before he breathes it: ahead and above his feet (units)
CROWN = 47.0                           # stars circle this far above the feet of the dazed Warden (units)
WARNING = 150.0                        # a falling fire's mark on the floor shows from this height on (units)
STYLE = {Kind.CROW: "crow", Kind.GOLEM: "golem", Kind.ARCHER: "archer", Kind.CHARIOT: "chariot"}


class ActionPainter(Painter):
    """The figures and what flies between them."""

    def shadows(self, field: pygame.Surface, game: Game) -> None:
        s, d = game.state, self.d
        bodies = [e.body for e in s.enemies] + ([] if s.player.mode in (Mode.PUNT, Mode.SWIM) else [s.player.body])
        for b in bodies:
            if b.grounded:
                self.kit.shadow(field, b.x * d, b.y * d, b.half_width * 2 + 8)
        for enemy in s.enemies:                                # under the Dragon Warden's hind legs
            if enemy.kind is not Kind.WARDEN:
                continue
            if enemy.body.grounded:
                behind = turned_front(enemy.dance.turning) * HIND_LEGS
                self.kit.shadow(field, (enemy.body.x - enemy.body.facing * behind) * d, enemy.body.y * d, 26)
            else:                                              # a pounce: here is where he is above
                self.kit.shadow(field, enemy.body.x * d, self._floor_below(game, enemy.body.x, enemy.body.y) * d, 34)
        for disc in s.discs:
            if disc.kind == "rain":
                self._warning(field, game, disc.x, disc.y)

    @staticmethod
    def _floor_below(game: Game, x: float, y: float, ledges: bool = True) -> float:
        """The first floor under a point, or the first without counting ledges."""
        column, holds = math.floor(x / TILE), supports if ledges else is_solid
        rows = range(max(0, math.ceil(y / TILE)), ROWS)
        return next((row for row in rows if holds(game.enemy_view, column, row)), ROWS) * TILE

    def _warning(self, field: pygame.Surface, game: Game, x: float, y: float) -> None:
        """A glow on the floor where fire is about to fall, brighter as it comes nearer."""
        d, floor = self.d, self._floor_below(game, x, y, ledges=False)
        near = 1 - (floor - y) / WARNING
        if near <= 0:
            return
        half = (12 - 5 * near) * d
        box = pygame.Rect(0, 0, round(2 * half), max(2, round(3 * d)))
        glow = pygame.Surface(box.size, pygame.SRCALPHA)
        pygame.draw.ellipse(glow, (255, 120, 40, round(60 + 170 * near)), box)
        pygame.draw.ellipse(glow, (255, 214, 120, round(60 + 190 * near)), box, max(1, d // 2))
        field.blit(glow, (round(x * d - half), round(floor * d) - box.height // 2))

    def foes(self, field: pygame.Surface, game: Game, t: float) -> None:
        for enemy in game.state.enemies:
            if enemy.kind is Kind.WARDEN:
                self._warden(field, enemy, game.cfg.enemies.warden_turn, t)
            else:
                self._foe(field, enemy, game.room.theme, t)

    def _warden(self, field: pygame.Surface, enemy: Enemy, turn_time: float, t: float) -> None:
        """The Dragon Warden: his long body, his front, and what shows how it stands with him."""
        b, d, flash, dance = enemy.body, self.d, enemy_flash(enemy), enemy.dance
        x, y, pose = b.x * d, b.y * d, enemy_pose(enemy, t)
        if dance.turning > 0 and enemy.mode is not Mode.DEFEATED:
            self.figures.blit(field, "warden_turn", dragon_turn(dance.turning, b.facing, t, turn_time), x, y, flash)
            width = turned_front(dance.turning)
            seen = pose if width > 0 else Pose(pose.name, pose.frame, -pose.facing)
            self.figures.squeezed(field, "warden", seen, x, y, abs(width), flash)
        else:
            self.figures.blit(field, "warden_body", dragon_pose(enemy, t), x, y, flash)
            self.figures.blit(field, "warden", pose, x, y, flash)
        self._embers(field, enemy, t)
        if enemy.mode is Mode.WINDUP and enemy.action in ("fire", "rain"):
            self._gathering_fire(field, enemy, t)
        elif enemy.mode is Mode.DAZED:
            self._stars(field, enemy, t)

    def _gathering_fire(self, field: pygame.Surface, enemy: Enemy, t: float) -> None:
        """Light grows between his jaws while he draws breath."""
        b, d = enemy.body, self.d
        centre = ((b.x + b.facing * JAWS[0]) * d, (b.y - JAWS[1]) * d)
        size = (1.5 + 9 * min(1.0, enemy.anim / 0.45) + 0.6 * math.sin(t * 40)) * d
        glow = pygame.Surface((round(4 * size), round(4 * size)), pygame.SRCALPHA)
        for share, colour in ((1.0, (90, 26, 6)), (0.6, (110, 60, 14)), (0.3, (120, 104, 50))):
            pygame.draw.circle(glow, colour, (2 * size, 2 * size), size * share)
        field.blit(glow, (round(centre[0] - 2 * size), round(centre[1] - 2 * size)), special_flags=pygame.BLEND_RGB_ADD)

    def _stars(self, field: pygame.Surface, enemy: Enemy, t: float) -> None:
        """Stars circle over his head: he is out of breath, strike now."""
        b, d = enemy.body, self.d
        for k in range(4):
            a = t * 5 + k * math.pi / 2
            x, y = (b.x + b.facing * 8 + 11 * math.cos(a)) * d, (b.y - CROWN + 3 * math.sin(a)) * d
            size = (2.6 + 0.7 * math.sin(a)) * d
            points = [(x + math.sin(i * math.pi / 5) * size * (1 if i % 2 else 0.42),
                       y + math.cos(i * math.pi / 5) * size * (1 if i % 2 else 0.42)) for i in range(10)]
            pygame.draw.polygon(field, (120, 70, 20), [(px, py + max(1, d // 3)) for px, py in points])
            pygame.draw.polygon(field, (255, 224, 110), points)

    def _embers(self, field: pygame.Surface, enemy: Enemy, t: float) -> None:
        """The further the fight, the more sparks rise from his coat."""
        b, d = enemy.body, self.d
        if enemy.mode is Mode.DEFEATED:
            return
        for k in range(9 * (enemy.dance.act - 1)):
            age = (t * (0.7 + 0.07 * (k % 5)) + k * 0.381) % 1.0
            x = b.x - b.facing * ((k * 37) % 74 - 12) + 3 * math.sin(t * 3 + k)
            colour = mix((255, 220, 120), (170, 40, 20), age)
            pygame.draw.circle(field, colour, (x * d, (b.y - 14 - (k * 13) % 14 - 34 * age) * d),
                               max(1.0, 1.1 * d * (1 - age)))

    def _foe(self, field: pygame.Surface, enemy: Enemy, theme: str, t: float) -> None:
        b, d, flash = enemy.body, self.d, enemy_flash(enemy)
        style = "golem_statue" if enemy.mode is Mode.STATUE else STYLE[enemy.kind]
        self.figures.blit(field, style, enemy_pose(enemy, t), b.x * d, b.y * d, flash)
        if enemy.mode is Mode.WINDUP and enemy.action == "barrel":     # a barrel held overhead
            barrel = self.props.barrel(theme)
            x = (b.x + b.facing * 2) * d - barrel.get_width() / 2
            field.blit(barrel, (round(x), round((b.y - HELD_BARREL) * d) - barrel.get_height()))

    def missiles(self, field: pygame.Surface, game: Game, t: float) -> None:
        d = self.d
        for disc in game.state.discs:
            places = [(disc.x, disc.y)]
            if disc.kind == "bolt":
                sprite, (ax, ay) = self.figures.bolt(disc.vx < 0)
            elif disc.kind == "wave":                          # tongues of flame, one behind the other
                sprite, (ax, ay) = self.figures.disc(int(t * 18), 1)
                back = -1 if disc.vx > 0 else 1
                places += [(disc.x + back * 4.5 * k, disc.y + 0.4 * k - math.sin(t * 30 + k)) for k in (1, 2)]
            else:
                sprite, (ax, ay) = self.figures.disc(int(t * 18), 1 if disc.vy > 0 else 2 if disc.vx < 0 else 0)
            for x, y in places:
                field.blit(sprite, (round(x * d - ax), round(y * d - ay)))

    def mei_lee(self, field: pygame.Surface, game: Game, t: float, bob: float) -> None:
        """Mei Lee, on foot or in the punt that the water lifts by ``bob`` units."""
        s, d = game.state, self.d
        p, b = s.player, s.player.body
        if p.mode is Mode.PUNT and s.punt is not None:
            pose = punting_pose(p, s.punt, game.cfg.river.stroke_time, t)
            self.figures.blit(field, "mei_punting", pose, b.x * d, (b.y + bob) * d)
        elif player_visible(p, t):
            self.figures.blit(field, "mei", player_pose(p, t), b.x * d, b.y * d, player_flash(p))

    def bursts(self, field: pygame.Surface, game: Game, t: float) -> None:
        for burst in game.state.bursts:
            draw_burst(field, burst, t, self.d, self.text)

    def shake(self, field: pygame.Surface, game: Game, t: float) -> None:
        """A Golem has landed: the room shakes."""
        if game.state.shake > 0:
            amount = max(1, round(self.d * 2.5 * game.state.shake / SHAKE_TIME))
            field.scroll(round(math.sin(t * 93) * amount), round(math.cos(t * 71) * amount * 0.6))
