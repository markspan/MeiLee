"""Which pose and frame a figure shows, from its state in :mod:`MeiLee.world`.

Pure functions of the rules' state, so they are testable without pygame.
Each figure's ``anim`` clock restarts when it starts a new move, so a
punch, kick, wind-up or knock-down plays from its first frame; running and
climbing cycle with the clock; standing figures breathe with the game time.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from .river import Punt
from .world import Enemy, Kind, Mode, Player

RUN_FRAMES = 8
RUN_CYCLE = 0.5                     # s for Mei Lee's full running stride
ENEMY_CYCLE = {Kind.CROW: 0.55, Kind.GOLEM: 1.0, Kind.WARDEN: 0.8, Kind.ARCHER: 0.9, Kind.CHARIOT: 0.45}
DANCE_CYCLE = 1.6                   # s for one phrase of the Dragon Warden's dance
DANCE_WAVES = 2                     # waves that pass along his body in a phrase
DANCE_BEATS = 24                    # frames of a phrase
TURN_FRAMES = 10                    # frames of his long body coming round
TURN_STARTS = 4                     # beats of the phrase a drawn turn can begin on
TURN_THIN = 0.4                     # his front is never seen narrower than this share of its width
TURN_FRONT = 0.45                   # share of the Warden's turn in which his front is round; the body swings after it
DAZE_FRAMES = 8
DAZE_CYCLE = 1.1                    # s for one sway of the dazed Warden's head
ROAR_FRAME_TIME = 0.07              # s per frame of his roar
CLIMB_FRAMES = 4
CLIMB_FRAME_TIME = 0.13             # s per climbing frame
POLE_FRAMES = 10                    # frames of one stroke of the punt's pole
SWIM_FRAME_TIME = 0.12              # s per swimming frame
SEARCH_FRAME_TIME = 0.11            # s per frame of rummaging in a hiding place
RAISE_FRAME_TIME = 0.18             # s per frame of holding up a piece of jade
BREATH_FRAMES = 4
BREATH_FRAME_TIME = 0.32            # s per breathing frame
RISE_SPEED = 70.0                   # px/s: faster upward is "jump", downward is "fall", else "peak"
KICK_CHAMBER = 0.05                 # s the knee is drawn up before the kick shoots out
KICK_EXTEND = 0.3                   # s the leg stays out
HURT_TIME = 0.18                    # s of being thrown back before lying down
GETUP_TIME = 0.35                   # s left on the down timer when Mei Lee rises to a knee
THROW_COCK = 0.12                   # s the Warden draws back before letting go
BLINK_RATE = 12                     # blinks per second while invulnerable
FLASH_TIME = 0.07                   # s a struck figure flashes white


@dataclass(frozen=True, slots=True)
class Pose:
    """A named pose, its frame and which way the figure faces."""

    name: str
    frame: int = 0
    facing: int = 1


def _cycle(clock: float, cycle: float, frames: int) -> int:
    return int(clock / cycle * frames) % frames


def _breath(time: float, offset: float = 0.0) -> int:
    return int(time / BREATH_FRAME_TIME + offset) % BREATH_FRAMES


def player_pose(player: Player, time: float = 0.0) -> Pose:
    b = player.body
    f = b.facing
    match player.mode:
        case Mode.RUN:
            return Pose("run", _cycle(player.anim, RUN_CYCLE, RUN_FRAMES), f)
        case Mode.AIR:
            name = "jump" if b.vy < -RISE_SPEED else "fall" if b.vy > RISE_SPEED else "peak"
            return Pose(name, 0, f)
        case Mode.CLIMB:
            return Pose("climb", int(player.anim / CLIMB_FRAME_TIME) % CLIMB_FRAMES, f)
        case Mode.DUCK:
            return Pose("duck", 0, f)
        case Mode.PUNCH:
            done = player.anim / max(player.anim + player.timer, 1e-6)
            return Pose("punch", 0 if done < 0.28 else 1 if done < 0.72 else 2, f)
        case Mode.KICK:
            return Pose("kick", 0 if player.anim < KICK_CHAMBER else 1 if player.anim < KICK_EXTEND else 2, f)
        case Mode.RECOVER:
            return Pose("land", 0, f)
        case Mode.DOWN:
            if player.anim < HURT_TIME:
                return Pose("hurt", 0, f)
            return Pose("getup" if player.timer < GETUP_TIME and b.grounded else "down", 0, f)
        case Mode.SWIM:
            return Pose("swim", int(player.anim / SWIM_FRAME_TIME) % 4, f)
        case Mode.SEARCH:
            return Pose("search", int(player.anim / SEARCH_FRAME_TIME) % 4, f)
        case Mode.TROPHY:
            return Pose("raise", int(player.anim / RAISE_FRAME_TIME) % 4, f)
    return Pose("stand", _breath(time), f)


def punting_pose(player: Player, punt: Punt, stroke_time: float, time: float = 0.0) -> Pose:
    """Mei Lee aboard the punt: leaning on her pole, or resting with it in her hands."""
    if punt.stroke > 0:
        return Pose("pole", _cycle(punt.stroke, stroke_time, POLE_FRAMES), -1)
    return Pose("stand", _breath(time), player.body.facing)


def player_visible(player: Player, time: float) -> bool:
    """False on the off beats of the blinking after Mei Lee gets up."""
    return player.invulnerable <= 0 or int(time * BLINK_RATE) % 2 == 0


def player_flash(player: Player) -> bool:
    return player.mode is Mode.DOWN and player.anim < FLASH_TIME


def enemy_pose(enemy: Enemy, time: float = 0.0) -> Pose:
    b = enemy.body
    f = b.facing
    match enemy.mode:
        case Mode.STATUE:
            return Pose("stand", 0, f)
        case Mode.RUN:
            return Pose("run", _cycle(enemy.anim, ENEMY_CYCLE[enemy.kind], RUN_FRAMES), f)
        case Mode.CLIMB:
            return Pose("climb", int(enemy.anim / CLIMB_FRAME_TIME) % CLIMB_FRAMES, f)
        case Mode.WINDUP:
            if enemy.action in ("fire", "rain"):                  # he draws breath, then holds it
                return Pose("inhale" if enemy.action == "fire" else "rear", int(enemy.action == "fire" and
                                                                             enemy.anim >= THROW_COCK), f)
            return Pose({"leap": "crouch", "pounce": "crouch", "barrel": "heave", "hind": "brace"}
                        .get(enemy.action, "windup"), 0, f)
        case Mode.DAZED:
            return Pose("dazed", _cycle(enemy.anim, DAZE_CYCLE, DAZE_FRAMES), f)
        case Mode.ROAR:
            return Pose("roar", int(enemy.anim / ROAR_FRAME_TIME) % 2, f)
        case Mode.DUCK:
            return Pose("duck", 0, f)
        case Mode.AIR:
            return Pose("leap" if b.vy < -RISE_SPEED else "fall", 0, f)
        case Mode.STRIKE:
            if enemy.action == "hind":
                return Pose("brace", 1, f)
            if enemy.kind is Kind.ARCHER and enemy.timer > 0.15:
                return Pose("shoot", 0, f)
            if enemy.action in ("fire", "rain", "landed"):
                return Pose({"fire": "throw", "rain": "rear", "landed": "crouch"}[enemy.action], 1, f)
            return Pose("strike", 0, f)
        case Mode.STAGGER:
            return Pose("stagger", 0, f)
        case Mode.DOWN:
            return Pose("stagger" if enemy.anim < HURT_TIME else "down", 0, f)
        case Mode.DEFEATED:
            return Pose("stagger" if enemy.anim < HURT_TIME * 2 else "down", 0, f)
    if not b.grounded:
        return Pose("fall", 0, f)
    return Pose("stand", _breath(time, enemy.ident * 1.7), f)


def dragon_pose(enemy: Enemy, time: float = 0.0) -> Pose:
    """The Dragon Warden's long body behind the front dancer: its wave runs on whatever he does."""
    f = enemy.body.facing
    beat = _cycle(time, DANCE_CYCLE, DANCE_BEATS)
    if enemy.action == "hind" and enemy.mode in (Mode.WINDUP, Mode.STRIKE):
        return Pose("gather" if enemy.mode is Mode.WINDUP else "buck", 0, f)
    if enemy.mode is Mode.DEFEATED and enemy.anim >= HURT_TIME * 2:
        return Pose("down", 0, f)
    if (enemy.mode is Mode.WINDUP and enemy.action == "pounce") or enemy.action == "landed":
        return Pose("duck", beat, f)
    return Pose({Mode.RUN: "run", Mode.DUCK: "duck", Mode.DAZED: "limp"}.get(enemy.mode, "stand"), beat, f)


def dragon_turn(turning: float, facing: int, time: float, takes: float) -> Pose:
    """His long body on its way round to ``facing``, with ``turning`` (1 to 0) of a turn of ``takes`` seconds to go."""
    way = 1.0 - turning
    began = (time - way * takes) / DANCE_CYCLE * TURN_STARTS                # where in the dance the turn began
    return Pose("stand", round(began) % TURN_STARTS * TURN_FRAMES + min(TURN_FRAMES - 1, int(way * TURN_FRAMES)),
                facing)


def turned_front(turning: float) -> float:
    """How wide his front is seen in a turn: 1 facing the new way, below 0 still the old way."""
    way = min(1.0, (1.0 - turning) / TURN_FRONT)
    width = -math.cos(math.pi * way)
    return math.copysign(max(TURN_THIN, abs(width)), width)


def enemy_flash(enemy: Enemy) -> bool:
    return enemy.dance.sore > 0 or (enemy.mode in (Mode.STAGGER, Mode.DOWN, Mode.DEFEATED) and enemy.anim < FLASH_TIME)
