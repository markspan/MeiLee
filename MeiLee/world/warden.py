"""The Dragon Warden and his dance.

His fight has acts (``enemies.warden_acts``), and his strength is shared out over them: an act Mei Lee has won stays
won. In each act he dances the same round of figures, so it can be learnt. Every beat of a figure shows itself before
it comes and has its own answer: duck a high fireball or punch it back, jump a low one, run from under a pounce and
jump the flames it sends along the floor, stand clear of a rain of fire. After a figure he is out of breath, and that is
the time to strike. Between figures he stalks Mei Lee, claws, kicks behind him and crouches under blows; while he turns
his long body round he can do nothing at all.
"""

from __future__ import annotations

import math

from ..config import EnemyConfig
from ..items import Burst, Loot, Treasure, treasure_body
from ..level import FIELD_W, SOLID, TILE, Tile
from ..physics import TileView, overlaps
from .golem import SHAKE_TIME
from .state import Disc, Enemy, Kind, Mode
from .tactics import SAME_LEVEL, STRIKE_SHOW_TIME, Tactics

HIND_KICK = (17.0, 5.0)        # top and bottom of the Warden's backward kick, above his feet (px)
THROW_TIME = 0.3               # how long he holds the pose of breathing fire (s)
LANDED_TIME = 0.15             # how long he crouches where a pounce has landed (s)
FIRE_HIGH, FIRE_LOW, FIRE_WAVE = 24.0, 5.0, 4.0        # heights of his fire above his feet (px)
ROAR_REACH = 90.0              # his roar throws Mei Lee off her feet this close by, but does not hurt (px)
RAIN_GAP = 44.0                # between two fireballs of a rain (px): room to stand in
RAIN_STEP = 26.0               # each falls from this much higher than the one before (px)
SIDE_STEP = 6.0                # he does not turn for Mei Lee this close to his middle (px)
SORE_TIME = 0.1                # how long his scales flash after a blow that does not stop him (s)


def act_top(e: EnemyConfig, act: int) -> int:
    """The Warden's strength when ``act`` begins; that of the act after the last is 0."""
    acts = max(1, len(e.warden_acts))
    return max(0, e.warden_hp * (acts + 1 - act) // acts)


class WithoutLedges:
    """A room without the ledges and ladders above a row: a pounce comes down through them."""

    def __init__(self, view: TileView, row: int) -> None:
        self.view, self.row = view, row

    def kind(self, column: int, row: int) -> Tile:
        tile = self.view.kind(column, row)
        return Tile.AIR if row < self.row and tile not in SOLID else tile


class Warden(Tactics):
    """The Dragon Warden: dances his figures, stalks and strikes between them, and mends with time."""

    kind = Kind.WARDEN
    fireproof = True

    # -- time and strength

    def tick(self, enemy: Enemy, dt: float) -> None:
        """His turn goes on, and he gets strength back with time, a hit at a time, unless he is short of breath."""
        d, e = enemy.dance, self.cfg.enemies
        d.sore = max(0.0, d.sore - dt)
        d.turning = max(0.0, d.turning - dt / e.warden_turn) if e.warden_turn > 0 else 0.0
        self._notice_turn(enemy)
        top = act_top(e, d.act)
        if enemy.mode in (Mode.STAGGER, Mode.DEFEATED, Mode.DAZED) or enemy.hp >= top:
            enemy.mend = 0.0
            return
        enemy.mend += e.warden_mend * dt
        whole = math.floor(enemy.mend)
        enemy.hp, enemy.mend = min(top, enemy.hp + whole), enemy.mend - whole

    def _notice_turn(self, enemy: Enemy) -> None:
        """He faces the other way now, whatever made him: his body has to come round."""
        d = enemy.dance
        if d.facing not in (0, enemy.body.facing) and self.cfg.enemies.warden_turn > 0:
            d.turning = 1.0
        d.facing = enemy.body.facing

    def _tempo(self, enemy: Enemy) -> float:
        """How long his rests and wind-ups last in this act, as a share of the first act's."""
        return self.cfg.enemies.warden_haste ** (enemy.dance.act - 1)

    # -- what he does next

    def think(self, enemy: Enemy, dt: float) -> None:
        """Dance on; else stalk Mei Lee, crouch under a blow, claw or kick when she is close, until the next figure."""
        b, e, d = enemy.body, self.cfg.enemies, enemy.dance
        if d.turning > 0:
            enemy.halt()
            return
        if d.dancing:
            self._next_beat(enemy)
            return
        enemy.throw_timer -= dt
        if self._hind_windup(enemy) or self._turns(enemy):
            return
        if enemy.duck_timer <= 0 < e.warden_duck_every and self._blow_coming(enemy):
            b.vx = 0.0
            enemy.begin(Mode.DUCK, e.warden_duck)
            enemy.duck_timer = e.warden_duck_every
            return
        if self.try_windup(enemy):
            return
        if enemy.throw_timer <= 0 and self.game.hero.vulnerable() and self._begin_figure(enemy):
            return
        if self.game.footwork.follow_route(enemy):
            return
        if abs(self.state.player.body.x - b.x) > e.warden_keep_away:
            self.game.footwork.walk(enemy, b.facing)
        else:
            enemy.halt()

    def _turns(self, enemy: Enemy) -> bool:
        """Mei Lee is behind him: he brings his long body round, which takes a while."""
        b = enemy.body
        dx = self.state.player.body.x - b.x
        side = 1 if dx > 0 else -1
        if abs(dx) <= SIDE_STEP or side == b.facing:
            return False
        b.facing = side
        enemy.halt()
        self._notice_turn(enemy)
        return enemy.dance.turning > 0

    # -- the dance

    def _begin_figure(self, enemy: Enemy) -> bool:
        """The next figure of this act, or a pounce to Mei Lee's floor when she is on another."""
        d, acts, p = enemy.dance, self.cfg.enemies.warden_acts, self.state.player
        if not acts:
            return False
        settled = p.body.grounded or p.mode is Mode.CLIMB
        figures = acts[min(d.act, len(acts)) - 1].split()
        if settled and abs(p.body.y - enemy.body.y) > SAME_LEVEL:
            d.beats = "p"
        elif figures:
            d.beats = figures[d.figure % len(figures)]
            d.figure += 1
        else:
            return False
        d.dancing, enemy.action = True, ""
        self._next_beat(enemy)
        return True

    def _next_beat(self, enemy: Enemy) -> None:
        """Show what comes next; after the last beat he is out of breath."""
        e, d = self.cfg.enemies, enemy.dance
        if not d.beats:
            self._out_of_breath(enemy)
            return
        beat, tempo = d.beats[0], self._tempo(enemy)
        if beat != "r" and self._turns(enemy):
            return
        enemy.body.vx = 0.0
        if beat == "p":
            enemy.begin(Mode.WINDUP, e.warden_crouch * tempo, "pounce")
            return
        more = enemy.action == "fire" and beat != "r"
        breath = e.warden_beat if more else e.warden_breath
        enemy.begin(Mode.WINDUP, breath * tempo, "rain" if beat == "r" else "fire")
        if not more:
            self.state.events.append("inhale")

    def _out_of_breath(self, enemy: Enemy) -> None:
        """He stands there panting: every blow counts for more."""
        e, d = self.cfg.enemies, enemy.dance
        d.dancing, d.beats = False, ""
        enemy.body.vx = 0.0
        enemy.begin(Mode.DAZED, e.warden_open, "")
        enemy.throw_timer = e.warden_rest * self._tempo(enemy)
        self.state.events.append("dazed")

    def release(self, enemy: Enemy) -> None:
        """The wind-up is over: the beat it promised, or a blow with the claws or the hind legs."""
        d = enemy.dance
        if enemy.action == "hind":
            self._hind_kick(enemy)
            enemy.begin(Mode.STRIKE, STRIKE_SHOW_TIME * 2)
            return
        if not d.dancing:
            super().release(enemy)
            return
        beat, d.beats = d.beats[0], d.beats[1:]
        if beat == "p":
            self._pounce(enemy)
            return
        if beat == "r":
            self._rain()
        else:
            self._breathe(enemy, beat == "h")
        enemy.begin(Mode.STRIKE, THROW_TIME)

    def _breathe(self, enemy: Enemy, high: bool) -> None:
        """A fireball at the height of Mei Lee's head, or low along the floor."""
        b, e = enemy.body, self.cfg.enemies
        y = b.y - (FIRE_HIGH if high else FIRE_LOW)
        self.state.discs.append(Disc(b.x + b.facing * (b.half_width + 3), y, b.facing * e.disc_speed, high,
                                     might=e.warden_might))
        self.state.events.append("throw")

    def _rain(self) -> None:
        """Fire spat at the sky comes down: first where Mei Lee stands, then to either side."""
        e, x = self.cfg.enemies, self.state.player.body.x
        for k in range(e.warden_rain):
            at = x + RAIN_GAP * ((k + 1) // 2) * (-1 if k % 2 else 1)
            if TILE <= at <= FIELD_W - TILE:
                self.state.discs.append(Disc(at, -RAIN_STEP * k, 0.0, True, "rain", e.warden_might, e.rain_speed))
        self.state.events.append("throw")

    def _pounce(self, enemy: Enemy) -> None:
        """A great leap that comes down where Mei Lee stands now, on her floor."""
        b, pb, e, g = enemy.body, self.state.player.body, self.cfg.enemies, self.cfg.player.gravity
        apex = e.warden_pounce_jump ** 2 / (2 * g)
        rise = min(b.y - pb.y, apex)
        flight = e.warden_pounce_jump / g + math.sqrt(2 * (apex - rise) / g)
        vx = max(-e.warden_pounce_speed, min(e.warden_pounce_speed, (pb.x - b.x) / flight))
        b.take_off(vx, -e.warden_pounce_jump)
        enemy.leap_vx, enemy.dance.aim = vx, math.floor(pb.y / TILE)
        enemy.begin(Mode.AIR, 0.0)
        self.state.events.append("leap")

    def air_view(self, enemy: Enemy) -> TileView:
        return WithoutLedges(self.enemy_view, enemy.dance.aim) if enemy.dance.dancing else self.enemy_view

    def lands(self, enemy: Enemy) -> None:
        """Down from a pounce: the ground shakes, and flames run along the floor both ways."""
        super().lands(enemy)
        if not enemy.dance.dancing:
            return
        s, b, e, hero = self.state, enemy.body, self.cfg.enemies, self.game.hero
        s.shake = SHAKE_TIME
        s.events.append("quake")
        for side in (-1, 1):
            s.discs.append(Disc(b.x + side * (b.half_width + 3), b.y - FIRE_WAVE, side * e.wave_speed, False, "wave",
                                e.warden_might))
        if hero.vulnerable() and overlaps(b.box(), s.player.body.box()):
            hero.hurt(b.x, "crushed", e.warden_might)
        enemy.begin(Mode.STRIKE, LANDED_TIME, "landed")

    # -- blows between the figures

    def _hind_windup(self, enemy: Enemy) -> bool:
        """Mei Lee has slipped behind the Warden, near his hind legs: they gather for a kick."""
        b, pb, e = enemy.body, self.state.player.body, self.cfg.enemies
        behind = (b.x - pb.x) * b.facing
        if (not 0 < behind <= e.warden_hind_reach or abs(pb.y - b.y) > b.height / 2 or enemy.cooldown > 0
                or not self.game.hero.vulnerable()):
            return False
        b.vx = 0.0
        enemy.begin(Mode.WINDUP, e.warden_hind_windup, "hind")
        return True

    def _hind_kick(self, enemy: Enemy) -> None:
        """Both hind legs fly out behind, low: whoever stands or ducks there is struck, a jump clears them."""
        self.strike_box(enemy, -enemy.body.facing * self.cfg.enemies.warden_hind_reach, *HIND_KICK)

    def _blow_coming(self, enemy: Enemy) -> bool:
        """Mei Lee's punch reaches the foe, or her kick is about to, and has not struck it yet."""
        p = self.state.player
        if p.mode not in (Mode.PUNCH, Mode.KICK) or enemy.ident in p.hit:
            return False
        x0, y0, x1, y1 = self.game.hero.attack_box("punch" if p.mode is Mode.PUNCH else "kick")
        if p.mode is Mode.KICK:
            wary = self.cfg.enemies.warden_duck_wary
            x0, x1 = (x0, x1 + wary) if p.body.facing > 0 else (x0 - wary, x1)
        return overlaps((x0, y0, x1, y1), enemy.body.box())

    # -- being struck

    def weighs(self, enemy: Enemy, damage: int) -> int:
        """Out of breath he feels a blow more; but no blow reaches past the end of an act."""
        if enemy.mode is Mode.DAZED:
            damage *= self.cfg.enemies.warden_open_damage
        left = enemy.hp - act_top(self.cfg.enemies, enemy.dance.act + 1)
        return min(damage, left) if left > 0 else damage

    def flinches(self, enemy: Enemy, direction: int) -> None:
        """A blow stops him only between his figures; out of breath he just takes it."""
        enemy.dance.sore = SORE_TIME
        if enemy.mode is Mode.DAZED:
            b = enemy.body
            self.state.bursts.append(Burst("impact", b.x - direction * b.half_width, b.y - b.height / 2,
                                           self.state.time))
        elif not (enemy.dance.dancing or enemy.mode in (Mode.ROAR, Mode.AIR)):
            super().flinches(enemy, direction)

    def singed(self, enemy: Enemy) -> None:
        """His own fire in his face ends the figure he was dancing."""
        if enemy.body.grounded and enemy.mode is not Mode.ROAR:
            self._out_of_breath(enemy)

    def reels(self, enemy: Enemy) -> None:
        """Weak enough, he calls the war chariot in; at the end of an act he roars and the next one begins."""
        e, d = self.cfg.enemies, enemy.dance
        if enemy.hp < e.chariot_call * e.warden_hp:
            self.game.passage.call_chariot()
        ended = False
        while d.act < len(e.warden_acts) and enemy.hp <= act_top(e, d.act + 1):
            d.act, ended = d.act + 1, True
        if ended:
            self._roar(enemy)

    def _roar(self, enemy: Enemy) -> None:
        """An act is lost: his fire goes out, Mei Lee is blown back unhurt, and a charm flutters down."""
        s, b, pb, e, d = self.state, enemy.body, self.state.player.body, self.cfg.enemies, enemy.dance
        d.figure, d.beats, d.dancing = 0, "", False
        s.discs.clear()
        b.vx = 0.0
        enemy.begin(Mode.ROAR, e.warden_roar, "")
        enemy.throw_timer = e.warden_rest * self._tempo(enemy) / 2
        s.shake = SHAKE_TIME
        s.events.append("roar")
        if e.warden_charms:
            s.treasures[s.room].append(Treasure(Loot.CHARM, treasure_body(FIELD_W / 2, 2.0 * TILE), True, s.time))
        if self.game.hero.vulnerable() and pb.grounded and math.dist((pb.x, pb.y), (b.x, b.y)) <= ROAR_REACH:
            self.game.hero.stumble(b.x)

    def falls(self, enemy: Enemy) -> None:
        """For good: Mei Lee has won."""
        enemy.mode, enemy.dance.dancing = Mode.DEFEATED, False
        self.state.warden_defeated = True
        self.state.discs.clear()
