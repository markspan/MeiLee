"""What all kinds of foes have in common in a fight."""

from __future__ import annotations

from typing import ClassVar

from ..physics import TileView, overlaps
from .state import Enemy, Kind, Mode
from .system import System

STRIKE_SHOW_TIME = 0.15        # how long an enemy holds its strike pose (s)
SAME_LEVEL = 6.0               # feet closer than this count as the same floor (px)


class Tactics(System):
    """How one kind of foe fights; this base strikes when it can and does nothing else."""

    kind: ClassVar[Kind]
    fireproof: ClassVar[bool] = False           # flames, spikes and blades cannot hurt it

    def think(self, enemy: Enemy, dt: float) -> None:
        """What to do next, standing on firm ground with nothing else to do."""
        raise NotImplementedError

    def tick(self, enemy: Enemy, dt: float) -> None:
        """Every tick, whatever the foe is doing."""

    def watch(self, enemy: Enemy) -> None:
        """As a statue."""

    def release(self, enemy: Enemy) -> None:
        """The wind-up is over: here it comes."""
        self.strike(enemy)
        enemy.begin(Mode.STRIKE, STRIKE_SHOW_TIME)

    def air_view(self, enemy: Enemy) -> TileView:
        """The room as it is to this foe in a hop or a leap."""
        return self.enemy_view

    def lands(self, enemy: Enemy) -> None:
        """Down from a hop or a leap."""
        enemy.begin(Mode.STAND, enemy.timer)
        enemy.body.vx = 0.0

    def weighs(self, enemy: Enemy, damage: int) -> int:
        """What a blow of ``damage`` takes off its strength."""
        return damage

    def flinches(self, enemy: Enemy, direction: int) -> None:
        """Struck, but still on its feet: it reels back in ``direction``."""
        enemy.begin(Mode.STAGGER, self.cfg.enemies.stagger_time)
        enemy.body.vx = direction * self.cfg.combat.knockback

    def singed(self, enemy: Enemy) -> None:
        """Struck by fire that Mei Lee sent back, and still on its feet."""

    def reels(self, enemy: Enemy) -> None:
        """Struck, but still on its feet."""

    def falls(self, enemy: Enemy) -> None:
        """Struck down."""
        self.game.foes.knock_down(enemy)

    def try_windup(self, enemy: Enemy) -> bool:
        """Start a blow when Mei Lee is in reach on the same floor."""
        b, pb, traits = enemy.body, self.state.player.body, self.game.foes.traits[enemy.kind]
        dx = pb.x - b.x
        if abs(pb.y - b.y) > SAME_LEVEL or enemy.cooldown > 0 or not self.game.hero.vulnerable():
            return False
        if abs(dx) > b.half_width + traits.reach + pb.half_width - 2:
            return False
        b.facing, b.vx = (1 if dx >= 0 else -1), 0.0
        enemy.begin(Mode.WINDUP, traits.windup, "punch")
        return True

    def strike(self, enemy: Enemy) -> None:
        """A blow ahead, between the heights this kind strikes at."""
        b, traits = enemy.body, self.game.foes.traits[enemy.kind]
        self.strike_box(enemy, b.facing * (b.half_width + traits.reach), *traits.strike)

    def strike_box(self, enemy: Enemy, reach: float, top: float, bottom: float) -> None:
        """Strike whoever is within ``reach`` (negative: to the left), ``top`` to ``bottom`` above the feet."""
        b = enemy.body
        self.state.events.append("swing")
        enemy.cooldown = self.game.foes.traits[enemy.kind].cooldown
        box = (min(b.x, b.x + reach), b.y - top, max(b.x, b.x + reach), b.y - bottom)
        if self.game.hero.vulnerable() and overlaps(box, self.state.player.body.box()):
            self.game.hero.hurt(b.x, "struck", self.game.foes.traits[enemy.kind].might)
