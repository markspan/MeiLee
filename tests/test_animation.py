"""Pose and frame selection follows the rules' state."""

from __future__ import annotations

import pytest

from MeiLee.animation import (
    DANCE_BEATS,
    DANCE_CYCLE,
    HURT_TIME,
    KICK_CHAMBER,
    RUN_CYCLE,
    RUN_FRAMES,
    dragon_pose,
    dragon_turn,
    enemy_flash,
    enemy_pose,
    player_pose,
    player_visible,
    turned_front,
)
from MeiLee.physics import Body
from MeiLee.world import Enemy, Kind, Mode, Player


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


def test_the_dragons_body_dances_on_whatever_the_warden_does() -> None:
    warden = Enemy(1, Kind.WARDEN, Body(0, 0, grounded=True), 9)
    beats = [dragon_pose(warden, k * DANCE_CYCLE / DANCE_BEATS + 0.001).frame for k in range(DANCE_BEATS)]
    assert beats == list(range(DANCE_BEATS))
    warden.mode, warden.timer = Mode.STAGGER, 0.2
    assert dragon_pose(warden, 0.3).frame == dragon_pose(Enemy(1, Kind.WARDEN, Body(0, 0), 9), 0.3).frame
    warden.mode, warden.action = Mode.WINDUP, "hind"
    assert (enemy_pose(warden).name, dragon_pose(warden).name) == ("brace", "gather")
    warden.mode = Mode.STRIKE
    assert (enemy_pose(warden).frame, dragon_pose(warden).name) == (1, "buck")


def test_the_warden_draws_back_then_throws() -> None:
    warden = Enemy(1, Kind.WARDEN, Body(0, 0, grounded=True), 9, mode=Mode.WINDUP, action="fire")
    assert (enemy_pose(warden).name, enemy_pose(warden).frame) == ("inhale", 0)
    warden.anim = 0.2
    assert (enemy_pose(warden).name, enemy_pose(warden).frame) == ("inhale", 1)
    warden.mode = Mode.STRIKE
    assert (enemy_pose(warden).name, enemy_pose(warden).frame) == ("throw", 1)


def test_the_warden_turns_his_front_first_and_his_long_body_after_it() -> None:
    assert turned_front(1.0) == -1.0 and turned_front(0.5) == turned_front(0.0) == 1.0
    assert all(abs(turned_front(k / 20)) >= 0.4 for k in range(21))                       # never as thin as paper
    frames = [dragon_turn(1 - k / 100, 1, 5.0 + k / 100 * 0.6, 0.6).frame for k in range(100)]
    assert frames == sorted(frames) and frames[-1] - frames[0] == 9                       # one drawn turn, in order
    for name, count in (("dazed", 8), ("roar", 2)):
        mode = {"dazed": Mode.DAZED, "roar": Mode.ROAR}[name]
        poses = {enemy_pose(Enemy(1, Kind.WARDEN, Body(0, 0, grounded=True), 9, mode=mode, anim=k / 50)).frame
                 for k in range(60)}
        assert len(poses) == count


def test_mei_blinks_while_invulnerable() -> None:
    p = mei(Mode.STAND)
    p.invulnerable = 1.0
    seen = {player_visible(p, t / 100) for t in range(20)}
    assert seen == {True, False}
    p.invulnerable = 0.0
    assert player_visible(p, 0.05)
