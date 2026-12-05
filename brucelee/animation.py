"""Which tape pose a figure shows, from its state in :mod:`brucelee.world`.

Pure function of the rules' state, so it is testable without pygame. Where
the right-facing state of an action has not been measured, the left-facing
pose is mirrored (and the other way round); the result says when.
"""

from __future__ import annotations

from dataclasses import dataclass

from .sprites import CYCLES, ActorKind, Anim
from .world import Action, Body

CYCLE_STEP = 2            # a two-step cycle alternates state and state + 2


@dataclass(frozen=True, slots=True)
class Frame:
    """A pose number and whether to mirror it."""

    pose: int
    mirror: bool = False


def _cycle(state: Anim, phase: float) -> int:
    return state + CYCLE_STEP * (int(phase * 2) % 2) if state in CYCLES else state


def frame_for(kind: ActorKind, body: Body, striking: bool) -> Frame:
    """The pose to draw for ``body`` (``striking``: an attack is under way)."""
    left = body.facing < 0
    mirror = False
    if striking or body.action is Action.STRIKE:
        if kind is ActorKind.NINJA:
            state, mirror = Anim.STRIKE_LEFT, not left
        else:
            state = Anim.PUNCH_LEFT if left else Anim.PUNCH_RIGHT
        return Frame(kind.pose(_cycle(state, body.stride)), mirror)
    match body.action:
        case Action.RUN:
            state = Anim.WALK_LEFT if left else Anim.WALK_RIGHT
        case Action.AIR:
            state = Anim.LEAP if body.vx else (Anim.JUMP if body.vy < 0 else Anim.JUMP_RISE)
            mirror = left
        case Action.CLIMB:
            state = Anim.CLIMB
        case Action.DUCK:
            state, mirror = Anim.DUCK, left
        case _:
            state = Anim.STAND_LEFT if left else Anim.STAND_RIGHT
    return Frame(kind.pose(_cycle(state, body.stride)), mirror)
