"""How foes get to Mei Lee."""

from __future__ import annotations

import math
from dataclasses import replace
from typing import TYPE_CHECKING

from ..level import COLUMNS, ROWS, SOLID, TILE, Cell, Tile
from ..physics import EPS, Body, is_solid, ladder_x, move, supports
from ..routes import How, Moves, Planner, Step, spiked
from .state import Enemy, Kind, Mode
from .system import System
from .tactics import SAME_LEVEL, STRIKE_SHOW_TIME
from .traits import HOPPERS, SIZES

if TYPE_CHECKING:
    from .game import Game

HOP_LOOKAHEAD = 1.5            # how long a planned hop is played out before giving up (s)
HOP_STEP = 1 / 50              # time step of that play-out (s): the game's own
ALIGN = 1.5                    # a foe lines up this closely with the place it hops, leaps or climbs from (px)


class Footwork(System):
    """How foes get about: walking, hopping, climbing, and planned routes to Mei Lee's floor."""

    def __init__(self, game: Game) -> None:
        super().__init__(game)
        self.forget()

    def forget(self) -> None:
        """The room has changed: every way through it is worked out again."""
        self._planners: dict[Kind, Planner] = {}
        self._work_time = -1.0                      # the tick the planners were last given work

    def _speed(self, enemy: Enemy) -> float:
        return self.game.foes.traits[enemy.kind].speed

    def walk(self, enemy: Enemy, direction: int, drop: bool = False) -> None:
        """Walk on, but never into spikes or a wall, nor off a ledge unless ``drop``.

        A Crow, an archer or the Warden that finds the way barred kicks a barrel in its path at Mei
        Lee, or hops over what is in the way (a crate, a barrel, a step, a gap or spikes) when a hop
        lands it safely further on.
        """
        b, view = enemy.body, self.enemy_view
        b.facing = direction
        probe = math.floor((b.x + direction * (b.half_width + 1)) / TILE)
        row = round(b.y / TILE)
        head = math.floor((b.top + EPS) / TILE)
        if ((not drop and not supports(view, probe, row)) or view.kind(probe, row - 1) is Tile.SPIKES
                or any(is_solid(view, probe, r) for r in range(head, row))):
            enemy.halt()
            if enemy.kind in HOPPERS and not self._kick_barrel(enemy, direction, probe, row - 1):
                self._hop(enemy, direction)
        elif self.game.hazards.flame_ahead(enemy, direction) or self.game.hazards.blade_ahead(enemy, direction):
            enemy.halt()                     # wait for the flame to go out, or the blade
        else:
            b.vx, enemy.mode = direction * self._speed(enemy), Mode.RUN

    def _kick_barrel(self, enemy: Enemy, direction: int, col: int, row: int) -> bool:
        """A standing barrel in the way, with Mei Lee beyond it on this floor: send it rolling at her."""
        b, pb = enemy.body, self.state.player.body
        if abs(pb.y - b.y) > SAME_LEVEL or (pb.x - b.x) * direction <= 0 or not self.game.hero.vulnerable():
            return False
        return self._kick_aside(enemy, direction, col, row)

    def _kick_aside(self, enemy: Enemy, direction: int, col: int, row: int) -> bool:
        """Send a standing barrel in the way rolling on ahead (a Golem rolls it, the rest kick it)."""
        e = self.cfg.enemies
        every = e.golem_barrel_every if enemy.kind is Kind.GOLEM else e.kick_every
        if self.enemy_view.kind(col, row) is not Tile.BARREL or every <= 0 or enemy.barrel_timer > 0:
            return False
        self.game.goods.roll_barrel(col, row, direction, hostile=True)
        enemy.barrel_timer = every
        enemy.body.facing, enemy.body.vx = direction, 0.0
        enemy.begin(Mode.STRIKE, STRIKE_SHOW_TIME * 2, "barrel" if enemy.kind is Kind.GOLEM else "kick")
        if enemy.kind is not Kind.GOLEM:
            self.state.events.append("kick")
        return True

    def dodge_blade(self, enemy: Enemy) -> bool:
        """A blade comes sliding at the foe: hop or leap over it, or back away. False when none comes."""
        e, b = self.cfg.enemies, enemy.body
        if enemy.kind in (Kind.WARDEN, Kind.CHARIOT):
            return False                                         # these do not mind blades
        wary = e.blade_wary + (self.cfg.hazards.blade_speed * e.golem_crouch if enemy.kind is Kind.GOLEM else 0)
        coming = [side for blade, side in self.game.hazards.blades_near(enemy, wary) if blade.vx * side < 0]
        if not coming:
            return False
        side = coming[0]
        b.facing = side
        if enemy.kind in HOPPERS and self._hop(enemy, side):
            return True
        if enemy.kind is Kind.GOLEM and enemy.leap_timer <= 0:
            planner = self.planner(enemy.kind)
            here = planner.foothold(b.x, b.y)
            if here is not None and planner.hop(here, side * e.golem_speed, e.golem_jump):
                enemy.planned_vx = side * e.golem_speed
                b.vx = 0.0
                enemy.begin(Mode.WINDUP, e.golem_crouch, "leap")
                return True
        self.walk(enemy, -side)
        b.facing = side
        return True

    def _hop(self, enemy: Enemy, direction: int) -> bool:
        """Hop forward if the arc lands on firm, safe ground at least a tile on.

        It may come down lower (off a crate or a ledge, ``enemies.hop_drop`` tiles at most) only when
        Mei Lee is not above it, so it never gives up the height it needs to reach her.
        """
        e, b = self.cfg.enemies, enemy.body
        if enemy.hop_timer > 0:
            return False
        enemy.hop_timer = e.hop_every
        landing = self.hop_landing(b, direction)
        may_drop = self.state.player.body.y >= b.y - SAME_LEVEL
        lowest = b.y + (e.hop_drop * TILE if may_drop else 0.0) + EPS
        if landing is None or (landing.x - b.x) * direction < TILE or landing.y > lowest \
                or self.game.hazards.touch(landing):
            return False
        self._spring(enemy, direction * e.hop_speed)
        return True

    def _spring(self, enemy: Enemy, vx: float) -> None:
        """Off the ground in a hop."""
        enemy.body.take_off(vx, -self.cfg.enemies.hop_jump)
        enemy.leap_vx = vx
        enemy.begin(Mode.AIR, enemy.timer, "")
        self.state.events.append("hop")

    def hop_landing(self, b: Body, direction: int) -> Body | None:
        """Where a hop from here would come down (played out on the sealed view), or None if it never
        lands or grazes spikes on the way."""
        e, p = self.cfg.enemies, self.cfg.player
        trial = replace(b, vx=direction * e.hop_speed, vy=-e.hop_jump, grounded=False, apex=b.y)
        for _ in range(round(HOP_LOOKAHEAD / HOP_STEP)):
            trial.vx = direction * e.hop_speed
            landed = move(trial, self.enemy_view, HOP_STEP, p.gravity, p.max_fall).landed
            if spiked(self.enemy_view, trial):
                return None
            if landed:
                return trial
        return None

    def _moves(self, kind: Kind) -> Moves:
        """What this kind of foe can do on its way to Mei Lee."""
        e, p = self.cfg.enemies, self.cfg.player
        hw, height = SIZES[kind]
        if kind is Kind.GOLEM:
            n = max(1, e.golem_leap_choices)
            speeds = [e.golem_speed + (e.golem_leap_speed - e.golem_speed) * i / max(1, n - 1) for i in range(n)]
            return Moves(hw, height, e.golem_speed, p.gravity, p.max_fall,
                         hops=tuple((v, e.golem_jump) for v in speeds), leap=True,
                         hop_pause=e.golem_crouch + e.golem_leap_every / 2, drop=ROWS,
                         kick=e.golem_barrel_every / 2 if e.golem_barrel_every > 0 else 0.0)
        speed = self.game.foes.traits[kind].speed
        return Moves(hw, height, speed, p.gravity, p.max_fall, hops=((e.hop_speed, e.hop_jump),),
                     hop_pause=e.hop_every / 2, hop_drop=e.hop_drop, drop=e.hop_drop,
                     climb_speed=e.crow_climb if kind is Kind.CROW else 0.0, climb_width=p.climb_width,
                     kick=e.kick_every / 2 if e.kick_every > 0 else 0.0)

    def planner(self, kind: Kind) -> Planner:
        """The ways this kind of foe can take in the room as it is now."""
        work = self.cfg.enemies.route_work
        if self._work_time != self.state.time:                  # a new tick: each planner may work again
            self._work_time = self.state.time
            for each in self._planners.values():
                each.work = work
        planner = self._planners.get(kind)
        if planner is None:
            planner = self._planners[kind] = Planner(self.enemy_view, self._moves(kind), self.cfg.hazards.vent_height,
                                                     work)
        return planner

    def follow_route(self, enemy: Enemy) -> bool:
        """Make for Mei Lee's floor along a planned route when walking straight at her would not get there.

        False when the foe is on her floor already, or knows no way there: its own ways take over then.
        """
        planner, e = self.planner(enemy.kind), self.cfg.enemies
        here, there = self._footholds(enemy)
        if here is None or there is None or here in planner.segment(there):
            enemy.route = []
            return False
        route = enemy.route
        while route and here == route[0].end and (route[0].how is not How.WALK or self._arrived(enemy, route)):
            route.pop(0)
        on_way = bool(route) and (here == route[0].start or (route[0].how is How.WALK and here == route[0].end))
        if on_way and (planner.x(route[0].start) is None or planner.x(route[0].end) is None):
            on_way = False                       # planned in another room, or before this one changed
        if not on_way or enemy.route_timer <= 0:
            enemy.route = route = planner.route(here, planner.segment(there), e.route_search) or []
            enemy.route_timer = 0.0 if planner.unfinished else e.route_every     # unfinished: go on next tick
            if not route:
                return False
        self._take_step(enemy, route)
        return True

    def _footholds(self, enemy: Enemy) -> tuple[Cell | None, Cell | None]:
        """The places the foe and Mei Lee stand on (or above), as the foe's planner sees them."""
        planner, b, pb = self.planner(enemy.kind), enemy.body, self.state.player.body
        return planner.foothold(b.x, b.y), planner.foothold(pb.x, pb.y)

    def below_her(self, enemy: Enemy) -> bool:
        """Mei Lee is up on something (a barrel, a ladder, mid-jump) over the foe's own floor."""
        here, there = self._footholds(enemy)
        return here is not None and there is not None and here in self.planner(enemy.kind).segment(there)

    def _arrived(self, enemy: Enemy, route: list[Step]) -> bool:
        """At the end of the walk that starts the route: lined up, if a hop, leap or climb comes next."""
        step, b = route[0], enemy.body
        x = self.planner(enemy.kind).x(step.end)
        assert x is not None
        direction = step.end[0] - step.start[0]
        nxt = route[1] if len(route) > 1 else None
        if nxt is not None and nxt.how is How.WALK and nxt.end[0] - nxt.start[0] == direction:
            return (b.x - x) * direction >= -ALIGN              # walking on: no need to stop
        if abs(b.x - x) <= ALIGN:
            b.x = x
            return True
        return False

    def _take_step(self, enemy: Enemy, route: list[Step]) -> None:
        """Walk, kick, wait, hop, leap or climb as the first leg of the route says."""
        step, b, e = route[0], enemy.body, self.cfg.enemies
        planner = self.planner(enemy.kind)
        start = planner.x(step.start)
        target = planner.x(step.end) if step.how is How.WALK else start
        assert start is not None and target is not None
        if step.how is How.DROP:
            self._stride(enemy, 1 if step.vx > 0 else -1)
            return
        if step.how is How.WALK or abs(b.x - target) > ALIGN:
            if abs(b.x - target) > EPS:
                self._stride(enemy, 1 if target > b.x else -1)
            else:
                enemy.halt()
            return
        b.x, b.vx, enemy.mode = target, 0.0, Mode.STAND             # lined up: take off
        if step.how is How.CLIMB:
            b.x, enemy.mode, enemy.climb_dir = ladder_x(step.start[0]), Mode.CLIMB, round(step.vx)
            b.half_width = self.cfg.player.climb_width / 2
            route.pop(0)
        elif step.how is How.HOP and enemy.hop_timer <= 0:
            b.facing = 1 if step.vx > 0 else -1
            enemy.hop_timer = e.hop_every
            self._spring(enemy, step.vx)
        elif step.how is How.LEAP and enemy.leap_timer <= 0:
            b.facing, enemy.planned_vx = (1 if step.vx > 0 else -1), step.vx
            enemy.begin(Mode.WINDUP, e.golem_crouch, "leap")

    def _stride(self, enemy: Enemy, direction: int) -> None:
        """One step of a planned walk: wait for a flame, kick a barrel aside, or walk on."""
        b, view = enemy.body, self.enemy_view
        b.facing = direction
        probe = math.floor((b.x + direction * (b.half_width + 1)) / TILE)
        row = round(b.y / TILE)
        if view.kind(probe, row - 1) is Tile.BARREL:
            if not self._kick_aside(enemy, direction, probe, row - 1):
                enemy.halt()             # wait until it can kick again
        elif self.game.hazards.flame_ahead(enemy, direction) or self.game.hazards.blade_ahead(enemy, direction):
            enemy.halt()
        else:
            b.vx, enemy.mode = direction * self._speed(enemy), Mode.RUN

    def choose_ladder(self, enemy: Enemy) -> Cell | None:
        """The nearest ladder on this floor that leads toward Mei Lee, and the climb direction."""
        b, view = enemy.body, self.enemy_view
        direction = -1 if self.state.player.body.y < b.y else 1
        feet = round(b.y / TILE)
        best: tuple[float, int] | None = None
        for col in range(COLUMNS):
            if direction < 0:
                if feet - 1 < 0 or view.kind(col, feet - 1) is not Tile.LADDER:
                    continue
                top, _ = self._segment(col, feet - 1)
                if top == 0 or view.kind(col, top - 1) in SOLID:
                    continue
            else:
                if view.kind(col, feet) is not Tile.LADDER or view.kind(col, feet - 1) is Tile.LADDER:
                    continue
                _, bottom = self._segment(col, feet)
                if bottom >= ROWS - 1 or not supports(view, col, bottom + 1):
                    continue
            if not self._walkable(b.column, col, feet):
                continue
            distance = abs(ladder_x(col) - b.x)
            if best is None or distance < best[0]:
                best = (distance, col)
        return (best[1], direction) if best else None

    def _segment(self, col: int, row: int) -> Cell:
        """Top and bottom rows of the ladder through (col, row)."""
        view, top, bottom = self.enemy_view, row, row
        while top - 1 >= 0 and view.kind(col, top - 1) is Tile.LADDER:
            top -= 1
        while bottom + 1 < ROWS and view.kind(col, bottom + 1) is Tile.LADDER:
            bottom += 1
        return top, bottom

    def _walkable(self, start: int, end: int, feet: int) -> bool:
        view = self.enemy_view
        step = 1 if end >= start else -1
        for col in range(start, end + step, step):
            if not supports(view, col, feet) or view.kind(col, feet - 1) is Tile.SPIKES:
                return False
            if any(is_solid(view, col, r) for r in range(feet - 4, feet)):
                return False
        return True
