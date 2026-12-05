"""Pose and frame selection follows the rules' state."""

from __future__ import annotations

import pytest

from jade_ascent.animation import (
    HURT_TIME,
    KICK_CHAMBER,
    RUN_CYCLE,
    RUN_FRAMES,
    enemy_flash,
    enemy_pose,
    player_pose,
    player_visible,
)
from jade_ascent.physics import Body
from jade_ascent.world import Enemy, Kind, Mode, Player


def mei(mode: Mode, **body: float) -> Player:
    return Player(Body(0.0, 0.0, **body), mode=mode)


def test_player_poses() -> None:
    assert player_pose(mei(Mode.STAND)).name == "stand"
    assert player_pose(mei(Mode.DUCK)).name == "duck"
    assert player_pose(mei(Mode.RECOVER)).name == "land"
    assert player_pose(mei(Mode.CLIMB)).name == "climb"


@pytest.mark.parametrize("vy, name", [(-150, "jump"), (0, "peak"), (150, "fall")])
def test_airborne_poses_follow_the_arc(vy: float, name: str) -> None:
    assert player_pose(mei(Mode.AIR, vy=vy)).name == name


def test_running_cycles_through_eight_frames() -> None:
    p = mei(Mode.RUN)
    frames = []
    for k in range(RUN_FRAMES):
        p.anim = (k + 0.5) * RUN_CYCLE / RUN_FRAMES
        frames.append(player_pose(p).frame)
    assert frames == list(range(RUN_FRAMES))


def test_a_punch_winds_up_strikes_and_recovers() -> None:
    p = mei(Mode.PUNCH)
    frames = []
    for elapsed in (0.02, 0.12, 0.22):
        p.anim, p.timer = elapsed, 0.25 - elapsed
        frames.append(player_pose(p).frame)
    assert frames == [0, 1, 2]


def test_a_kick_chambers_then_extends() -> None:
    p = mei(Mode.KICK)
    p.anim = KICK_CHAMBER / 2
    assert player_pose(p).frame == 0
    p.anim = KICK_CHAMBER * 2
    assert player_pose(p).name == "kick" and player_pose(p).frame == 1


def test_a_knock_down_plays_hurt_down_getup() -> None:
    p = mei(Mode.DOWN, grounded=True)
    p.anim, p.timer = HURT_TIME / 2, 1.0
    assert player_pose(p).name == "hurt"
    p.anim = 0.5
    assert player_pose(p).name == "down"
    p.timer = 0.1
    assert player_pose(p).name == "getup"


def test_facing_carries_into_the_pose() -> None:
    assert player_pose(mei(Mode.STAND, facing=-1)).facing == -1


def test_standing_figures_breathe() -> None:
    frames = {player_pose(mei(Mode.STAND), t / 10).frame for t in range(20)}
    assert len(frames) == 4


def test_enemy_poses() -> None:
    crow = Enemy(1, Kind.CROW, Body(0, 0, grounded=True), 2, mode=Mode.WINDUP)
    assert enemy_pose(crow).name == "windup"
    crow.mode = Mode.STRIKE
    assert enemy_pose(crow).name == "strike"
    crow.mode, crow.anim = Mode.DOWN, 1.0
    assert enemy_pose(crow).name == "down"
    crow.mode, crow.anim = Mode.STAGGER, 0.0
    assert enemy_flash(crow)


def test_the_warden_draws_back_then_throws() -> None:
    warden = Enemy(1, Kind.WARDEN, Body(0, 0, grounded=True), 9, mode=Mode.STRIKE, timer=0.3, throws=1)
    assert enemy_pose(warden).name == "throw" and enemy_pose(warden).frame == 0
    warden.anim = 0.2
    assert enemy_pose(warden).frame == 1


def test_mei_blinks_while_invulnerable() -> None:
    p = mei(Mode.STAND)
    p.invulnerable = 1.0
    seen = {player_visible(p, t / 100) for t in range(20)}
    assert seen == {True, False}
    p.invulnerable = 0.0
    assert player_visible(p, 0.05)
