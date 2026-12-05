"""Skeletons and poses: from joint angles to joint positions.

A :class:`Rig` is a pose as angles in degrees: limb angles are measured
from straight down, positive towards the side the figure faces; knee bends
swing the shin back, elbow bends swing the forearm forward and up. Pairs are
(near limb, far limb). :func:`solve` turns a rig and a :class:`Build` (the
figure's proportions) into joint positions, in figure pixels with the feet
at the origin and y down, facing right.

Climbing is seen from behind (:attr:`Rig.back`): arm and leg angles then
mean raising sideways, and a raised thigh is foreshortened.

The cycle helpers make smooth loops (runs and walks with weight shift and
bob, breathing) so every figure moves with the same care.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field, replace

Point = tuple[float, float]
Pair = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Build:
    """Proportions in pixels."""

    head: float            # head radius
    neck: float
    torso: float           # pelvis to the base of the neck
    shoulder: float        # half the shoulder width (seen from behind)
    hip: float             # half the hip width (seen from behind)
    thigh: float
    shin: float
    ankle: float           # ankle height above the sole
    upper_arm: float
    forearm: float
    foot: float


@dataclass(frozen=True, slots=True)
class Rig:
    """One pose, as angles (degrees) and a few body offsets."""

    crouch: float = 0.0              # how far the pelvis drops, as a share of the leg
    lift: float = 0.0                # pixels the whole figure is raised
    lean: float = 4.0                # torso forward
    head: float = 0.0                # head nod forward
    thigh: Pair = (5.0, -4.0)
    knee: Pair = (6.0, 4.0)
    foot: Pair = (0.0, 0.0)          # toe pitch, positive = pointed down
    shoulder: Pair = (8.0, -6.0)
    elbow: Pair = (22.0, 18.0)
    tilt: float = 0.0                # whole body turned about the feet (falls)
    flow: float = 12.0               # cloth: 0 hangs down, 90 streams back, 180 lifts
    wave: float = 0.0                # cloth ripple phase (radians)
    weapon: float = 0.0              # held weapon, degrees from straight up, positive forward
    holding: bool = True             # the weapon is in hand (thrown discs leave it)
    back: bool = False               # seen from behind (climbing)
    extras: dict[str, float] = field(default_factory=dict, hash=False, compare=False)


@dataclass(frozen=True, slots=True)
class Joints:
    """Joint positions; pairs are (near, far)."""

    pelvis: Point
    chest: Point
    neck: Point
    head: Point
    up: Point                        # unit vector along the torso
    shoulders: tuple[Point, Point]
    hips: tuple[Point, Point]
    knees: tuple[Point, Point]
    ankles: tuple[Point, Point]
    toes: tuple[Point, Point]
    elbows: tuple[Point, Point]
    wrists: tuple[Point, Point]
    back: bool = False

    def points(self) -> list[Point]:
        out = [self.pelvis, self.chest, self.neck, self.head]
        for pair in (self.shoulders, self.hips, self.knees, self.ankles, self.toes, self.elbows, self.wrists):
            out += list(pair)
        return out


def along(angle: float, length: float) -> Point:
    """A vector ``length`` long at ``angle`` degrees from straight down (positive = forward)."""
    a = math.radians(angle)
    return math.sin(a) * length, math.cos(a) * length


def add(p: Point, q: Point, k: float = 1.0) -> Point:
    return p[0] + q[0] * k, p[1] + q[1] * k


def lerp(p: Point, q: Point, t: float) -> Point:
    return p[0] + (q[0] - p[0]) * t, p[1] + (q[1] - p[1]) * t


def _rotate(p: Point, degrees: float, pivot: Point = (0.0, 0.0)) -> Point:
    c, s = math.cos(math.radians(degrees)), math.sin(math.radians(degrees))
    x, y = p[0] - pivot[0], p[1] - pivot[1]
    return pivot[0] + x * c - y * s, pivot[1] + x * s + y * c


def solve(rig: Rig, b: Build, ground_pad: float = 1.5) -> Joints:
    """Joint positions for a pose."""
    return _solve_back(rig, b) if rig.back else _solve_side(rig, b, ground_pad)


def _solve_side(rig: Rig, b: Build, ground_pad: float) -> Joints:
    leg = b.thigh + b.shin
    pelvis = (0.0, -(leg * (1 - rig.crouch) + b.ankle) - rig.lift)
    lean = math.radians(rig.lean)
    up = (math.sin(lean), -math.cos(lean))
    front = (math.cos(lean), math.sin(lean))
    chest = add(pelvis, up, b.torso)
    neck = add(chest, up, b.neck)
    nod = math.radians(rig.lean + rig.head)
    head = add(neck, (math.sin(nod), -math.cos(nod)), b.head * 0.95)
    shoulders = (add(add(chest, up, -b.head * 0.25), front, 0.4), add(add(chest, up, -b.head * 0.2), front, -0.9))
    hips = (add(pelvis, front, 0.5), add(pelvis, front, -0.9))
    knees, ankles, toes, elbows, wrists = [], [], [], [], []
    for i in (0, 1):
        knee = add(hips[i], along(rig.thigh[i], b.thigh))
        shin_angle = rig.thigh[i] - rig.knee[i]
        ankle = add(knee, along(shin_angle, b.shin))
        knees.append(knee)
        ankles.append(ankle)
        toes.append(add(ankle, along(shin_angle + 90 - rig.foot[i], b.foot)))
        elbow = add(shoulders[i], along(rig.shoulder[i] + rig.lean * 0.5, b.upper_arm))
        elbows.append(elbow)
        wrists.append(add(elbow, along(rig.shoulder[i] + rig.lean * 0.5 + rig.elbow[i], b.forearm)))
    joints = Joints(pelvis, chest, neck, head, up, shoulders, hips, (knees[0], knees[1]), (ankles[0], ankles[1]),
                    (toes[0], toes[1]), (elbows[0], elbows[1]), (wrists[0], wrists[1]))
    if rig.tilt:
        joints = _tilted(joints, rig.tilt, ground_pad)
    return joints


def _tilted(j: Joints, degrees: float, ground_pad: float) -> Joints:
    """Turn the whole body about the feet, then rest its lowest point on the ground."""
    def turn(p: Point) -> Point:
        return _rotate(p, degrees)
    pts = [turn(p) for p in j.points()]
    shift = -max(p[1] for p in pts) - ground_pad

    def moved(p: Point) -> Point:
        q = turn(p)
        return q[0], q[1] + shift

    def pair(ps: tuple[Point, Point]) -> tuple[Point, Point]:
        return moved(ps[0]), moved(ps[1])

    up = _rotate(j.up, degrees)
    return Joints(moved(j.pelvis), moved(j.chest), moved(j.neck), moved(j.head), up, pair(j.shoulders),
                  pair(j.hips), pair(j.knees), pair(j.ankles), pair(j.toes), pair(j.elbows), pair(j.wrists))


def _solve_back(rig: Rig, b: Build) -> Joints:
    """Seen from behind: index 0 is the right-hand side of the picture."""
    leg = b.thigh + b.shin
    pelvis = (0.0, -(leg * (1 - rig.crouch) + b.ankle) - rig.lift)
    up = (0.0, -1.0)
    chest = add(pelvis, up, b.torso)
    neck = add(chest, up, b.neck)
    head = add(neck, up, b.head * 0.95)
    shoulders = ((b.shoulder, chest[1] + b.head * 0.25), (-b.shoulder, chest[1] + b.head * 0.25))
    hips = ((b.hip, pelvis[1]), (-b.hip, pelvis[1]))
    knees, ankles, toes, elbows, wrists = [], [], [], [], []
    for i, side in ((0, 1), (1, -1)):
        raise_ = math.radians(rig.thigh[i])
        knee = (hips[i][0] + side * 0.4, hips[i][1] + b.thigh * math.cos(raise_))
        ankle = (knee[0], knee[1] + b.shin)
        knees.append(knee)
        ankles.append(ankle)
        toes.append((ankle[0], ankle[1] + 0.5))
        a = math.radians(rig.shoulder[i])
        elbow = (shoulders[i][0] + side * math.sin(a) * b.upper_arm, shoulders[i][1] + math.cos(a) * b.upper_arm)
        # bends bring the hand in towards the body: up for raised arms, across for hanging ones
        f = math.radians(rig.shoulder[i] + rig.elbow[i] * (1 if rig.shoulder[i] >= 90 else -1))
        wrists.append((elbow[0] + side * math.sin(f) * b.forearm, elbow[1] + math.cos(f) * b.forearm))
        elbows.append(elbow)
    return Joints(pelvis, chest, neck, head, up, shoulders, hips, (knees[0], knees[1]), (ankles[0], ankles[1]),
                  (toes[0], toes[1]), (elbows[0], elbows[1]), (wrists[0], wrists[1]), back=True)


def cloth(start: Point, segments: int, length: float, flow: float, curl: float = 0.0, wave: float = 0.0,
          ripple: float = 10.0, side: int = -1, droop: float = 0.35, limit: float = 125.0) -> list[Point]:
    """Points along a hanging strip (hair, sash ends, a cape's edge).

    ``flow`` is the angle from straight down towards the back (``side`` = -1
    for a figure facing right), capped at ``limit``. Further segments sag
    back towards hanging by ``droop`` (the tip carries the least wind),
    ``curl`` bends each further segment, and a ripple travels along the strip
    with ``wave``.
    """
    flow = max(-limit, min(limit, flow))
    points = [start]
    for k in range(segments):
        share = k / max(1, segments - 1)
        a = math.radians(flow * (1 - droop * share) + curl * k
                         + ripple * math.sin(wave + k * 1.1) * (k + 1) / segments)
        points.append(add(points[-1], (side * math.sin(a) * length, math.cos(a) * length)))
    return points


# ------------------------------------------------------------------ cycles
def run_cycle(frames: int = 8, stride: float = 38, knee_lift: float = 75, lean: float = 14, arm: float = 48,
              elbow: float = 88, bob: float = 0.035, flow: float = 72, **fixed: float) -> tuple[Rig, ...]:
    """A running loop: flight phases, knees tucked when passing, arms pumping."""
    out = []
    for k in range(frames):
        phi = 2 * math.pi * k / frames
        legs = (phi, phi + math.pi)
        thigh = tuple(stride * math.sin(p) - 4 for p in legs)
        knee = tuple(16 + knee_lift * max(0.0, math.cos(p)) ** 0.9 for p in legs)
        foot = tuple(32 * max(0.0, -math.sin(p)) - 8 * max(0.0, math.sin(p)) for p in legs)
        shoulder = tuple(-arm * math.sin(p) + 8 for p in legs)
        elbows = tuple(elbow + 14 * math.sin(p) for p in legs)
        out.append(Rig(crouch=bob + bob * math.cos(2 * phi), lean=lean, head=-lean * 0.4, thigh=thigh, knee=knee,
                       foot=foot, shoulder=shoulder, elbow=elbows, flow=flow + 10 * math.sin(2 * phi),
                       wave=phi * 2, **fixed))  # type: ignore[arg-type]
    return tuple(out)


def walk_cycle(frames: int = 8, stride: float = 24, knee_lift: float = 38, lean: float = 6, arm: float = 22,
               elbow: float = 26, bob: float = 0.02, flow: float = 25, **fixed: float) -> tuple[Rig, ...]:
    """A walking loop: one foot always down, a gentle bob."""
    out = []
    for k in range(frames):
        phi = 2 * math.pi * k / frames
        legs = (phi, phi + math.pi)
        thigh = tuple(stride * math.sin(p) for p in legs)
        knee = tuple(6 + knee_lift * max(0.0, math.cos(p)) ** 1.4 for p in legs)
        foot = tuple(14 * max(0.0, -math.sin(p)) for p in legs)
        shoulder = tuple(-arm * math.sin(p) + 6 for p in legs)
        elbows = tuple(elbow + 8 * math.sin(p) for p in legs)
        out.append(Rig(crouch=bob - bob * math.cos(2 * phi), lean=lean, thigh=thigh, knee=knee, foot=foot,
                       shoulder=shoulder, elbow=elbows, flow=flow + 6 * math.sin(2 * phi), wave=phi * 2,
                       **fixed))  # type: ignore[arg-type]
    return tuple(out)


def breathe(base: Rig, frames: int = 4, depth: float = 0.018) -> tuple[Rig, ...]:
    """A standing loop: the body sinks and rises, arms and cloth sway a little."""
    out = []
    for k in range(frames):
        phi = 2 * math.pi * k / frames
        s = (1 - math.cos(phi)) / 2
        out.append(replace(base, crouch=base.crouch + depth * s,
                           shoulder=(base.shoulder[0] + 3 * s, base.shoulder[1] - 2 * s),
                           elbow=(base.elbow[0] + 4 * s, base.elbow[1] + 3 * s), wave=phi,
                           flow=base.flow + 4 * math.sin(phi)))
    return tuple(out)
