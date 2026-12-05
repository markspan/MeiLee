"""Pose selection: measured poses come out for the measured states."""

from __future__ import annotations

from brucelee.animation import frame_for
from brucelee.sprites import ActorKind
from brucelee.world import Action, Body


def body(action: Action, facing: int = 1, stride: float = 0.0, vx: float = 0.0, vy: float = 0.0) -> Body:
    return Body(0.0, 0.0, vx=vx, vy=vy, facing=facing, action=action, stride=stride)


def test_player_poses_match_measurements() -> None:
    assert frame_for(ActorKind.PLAYER, body(Action.STAND), False).pose == 2
    assert frame_for(ActorKind.PLAYER, body(Action.RUN, 1, 0.0), False).pose == 18
    assert frame_for(ActorKind.PLAYER, body(Action.RUN, 1, 0.6), False).pose == 20
    assert frame_for(ActorKind.PLAYER, body(Action.RUN, -1, 0.0), False).pose == 14
    assert frame_for(ActorKind.PLAYER, body(Action.STAND), True).pose == 6
    assert frame_for(ActorKind.PLAYER, body(Action.DUCK), False).pose == 66


def test_enemy_poses_match_measurements() -> None:
    assert frame_for(ActorKind.NINJA, body(Action.RUN, -1, 0.0), False).pose == 154
    assert frame_for(ActorKind.NINJA, body(Action.STAND, -1), True).pose == 188
    assert frame_for(ActorKind.NINJA, body(Action.CLIMB), False).pose == 208
    assert frame_for(ActorKind.YAMO, body(Action.RUN, -1, 0.6), False).pose == 86
    assert frame_for(ActorKind.YAMO, body(Action.STAND, -1), True).pose == 74
    assert frame_for(ActorKind.YAMO, body(Action.STAND, -1), False).pose == 70


def test_unmeasured_direction_is_mirrored() -> None:
    frame = frame_for(ActorKind.NINJA, body(Action.STAND, 1), True)
    assert frame.pose == 188 and frame.mirror
