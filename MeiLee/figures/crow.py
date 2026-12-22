"""The Crow: a violet hooded cloak, a beaked bone mask, feathered shoulders and a staff."""

from __future__ import annotations

import math

from ..poses import Build, Joints, Point, Rig, add, breathe, cloth, lerp, run_cycle
from ..raster import Canvas, Material
from .frame import FAR, Frame, fist_at, flap, frames, leg
from .mei_lee import CLIMB

CROW_MATERIALS = {
    "cloak": Material(((22, 12, 36), (52, 30, 78), (92, 56, 124), (142, 100, 176))),
    "garb": Material(((10, 10, 14), (26, 26, 36), (48, 48, 62), (80, 80, 100))),
    "wraps": Material(((44, 42, 50), (88, 84, 96), (138, 134, 144), (186, 182, 192))),
    "mask": Material(((92, 84, 80), (168, 158, 146), (228, 220, 206), (255, 250, 238))),
    "red": Material(((78, 10, 16), (148, 24, 30), (210, 48, 46), (252, 100, 86))),
    "wood": Material(((50, 28, 16), (100, 60, 30), (150, 100, 56), (198, 148, 94))),
    "metal": Material(((54, 56, 66), (102, 106, 120), (160, 166, 180), (224, 230, 240)), shine=0.15),
    "feather": Material(((6, 6, 12), (18, 20, 36), (36, 40, 66), (68, 76, 116))),
    "glow": Material(((255, 110, 60),) * 4, emissive=True),
}
CROW_BUILD = Build(head=3.0, neck=1.3, torso=8.0, shoulder=3.4, hip=2.4, thigh=7.2, shin=7.1, ankle=1.0,
                   upper_arm=5.2, forearm=5.0, foot=2.7)


def _crow_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 1.25, 1.0, "garb", layer, dim)
    cv.capsule(e, w, 1.0, 0.85, "wraps", layer, dim)
    cv.ellipse(fist_at(j, i, 0.6), 1.1, 1.05, "garb", layer, dim=dim)


def _staff(cv: Canvas, grip: Point, angle: float, layer: int, below: float = 9.0, above: float = 15.0) -> None:
    a = math.radians(angle)
    axis = (math.sin(a), -math.cos(a))
    low, high = add(grip, axis, -below), add(grip, axis, above)
    cv.capsule(low, high, 0.62, 0.62, "wood", layer)
    cv.capsule(low, add(low, axis, 1.6), 0.75, 0.75, "metal", layer)
    cv.capsule(add(high, axis, -1.6), high, 0.75, 0.75, "metal", layer)


def _crow_head(cv: Canvas, h: Frame, layer: int) -> None:
    cv.polygon([h.at(-1.2, 3.4), h.at(-5.4, 1.6), h.at(-3.4, -1.2)], "cloak", layer)
    cv.ellipse(h.at(-0.5, 0.4), 3.75, 3.6, "cloak", layer, angle=h.angle)
    cv.ellipse(h.at(1.05, -0.2), 2.35, 2.75, "mask", layer + 1, angle=h.angle)
    cv.polygon([h.at(2.4, 0.7), h.at(6.8, -2.4), h.at(6.2, -2.9), h.at(2.0, -1.8)], "mask", layer + 1)
    cv.capsule(h.at(5.6, -2.3), h.at(6.6, -2.7), 0.45, 0.4, "red", layer + 2)
    cv.capsule(h.at(-0.8, 2.1), h.at(2.8, 1.6), 0.95, 0.8, "cloak", layer + 3)
    if cv.detail >= 3:
        cv.ellipse(h.at(1.55, 0.5), 0.9, 0.6, "garb", layer + 4, angle=h.angle)
        cv.ellipse(h.at(1.75, 0.5), 0.42, 0.34, "glow", layer + 5, angle=h.angle)
    else:
        cv.pixel(h.at(1.85, 0.55), "glow")
        cv.pixel(h.at(0.85, 0.55), "garb")


def draw_crow(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    if j.back:
        _crow_back(cv, j, rig)
        return
    edge = cloth(t.at(-2.6, 0.9), 5, 3.3, rig.flow * 0.6 + 8, curl=4, wave=rig.wave, ripple=12, droop=0.3,
                 limit=95)
    hem_front = lerp(j.knees[1], j.ankles[1], 0.25)
    teeth = [lerp(edge[-1], hem_front, k / 4) for k in range(1, 4)]
    hem = [add(q, (0.0, -1.3 if k % 2 else 0.0)) for k, q in enumerate(teeth)]
    cv.polygon([t.at(-0.6, 1.4), *edge, *hem, hem_front, p.at(-0.8, -0.4)], "cloak", 2, soft=0.5)
    wraps = ("wraps", 1.35, 1.0)
    leg(cv, j, 1, 10, FAR, ("garb", 1.7, 1.35), wraps, ("garb", 1.0, 0.8))
    _crow_arm(cv, j, 1, 12, FAR)
    cv.polygon([t.at(-1.2, 1.5), t.at(-2.5, 0.4), p.at(-2.0, 2.5), p.at(-2.1, -0.4), p.at(2.0, -0.4),
                p.at(1.7, 2.5), t.at(2.4, -0.6), t.at(1.2, 1.5)], "garb", 20)
    cv.capsule(t.at(-2.2, 0.6), p.at(1.6, 2.2), 0.5, 0.5, "wood", 21)
    cv.capsule(p.at(-2.2, 1.9), p.at(2.0, 1.9), 0.85, 0.85, "red", 21)
    cv.polygon([t.at(-2.8, 1.2), t.at(2.6, 1.0), t.at(2.8, -1.8), t.at(0.4, -2.8), t.at(-3.0, -1.6)], "cloak", 22)
    leg(cv, j, 0, 30, 1.0, ("garb", 1.7, 1.35), wraps, ("garb", 1.0, 0.8))
    bottom, side, _ = flap(j, 0, b.thigh * 0.55, 0.45)
    cv.polygon([p.at(-1.6, 1.4), p.at(1.9, 1.4), add(bottom, side, 1.8), add(bottom, side, -1.6)], "cloak", 32)
    cv.capsule(t.at(0.2, 0.6), j.neck, 1.0, 0.9, "garb", 33)
    _crow_head(cv, h, 34)
    for k in range(3):
        a = math.radians(min(rig.flow, 90) * 0.4 + 30 + k * 22)
        root = add(j.shoulders[0], t.up, 0.6)
        cv.capsule(root, add(root, (-math.sin(a) * 3.6, math.cos(a) * 3.6)), 0.95, 0.3, "feather", 41)
    _crow_arm(cv, j, 0, 42, 1.0)
    if rig.holding:
        _staff(cv, fist_at(j, 0, 0.6), rig.weapon, 44)
        cv.ellipse(fist_at(j, 0, 0.6), 1.1, 1.05, "garb", 45)


def _crow_back(cv: Canvas, j: Joints, rig: Rig) -> None:
    p, t, h = frames(j)
    for i in (0, 1):
        cv.capsule(j.hips[i], j.knees[i], 1.7, 1.4, "garb", 10)
        cv.capsule(j.knees[i], j.ankles[i], 1.4, 1.0, "wraps", 10)
        cv.ellipse(add(j.ankles[i], (0.0, 0.5)), 1.1, 0.85, "garb", 10)
    cv.polygon([t.at(-3.2, 1.0), t.at(3.2, 1.0), t.at(3.8, -2.0), p.at(3.6, -3.4), p.at(-3.6, -3.4),
                t.at(-3.8, -2.0)], "cloak", 20, soft=0.5)
    _staff(cv, p.at(0.0, 4.0), 40, 24, below=10, above=11)
    for i in (0, 1):
        _crow_arm(cv, j, i, 40, 1.0)
    cv.ellipse(h.origin, 3.7, 3.6, "cloak", 34)
    cv.polygon([h.at(-1.5, 2.6), h.at(1.5, 2.6), h.at(0.0, 5.4)], "cloak", 35)


CROW_STAND = Rig(crouch=0.04, lean=8, thigh=(14, -10), knee=(14, 10), shoulder=(34, -10), elbow=(42, 30),
                 weapon=8, flow=10)
CROW_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(CROW_STAND),
    "run": run_cycle(8, stride=34, knee_lift=64, lean=16, arm=26, elbow=70, weapon=-62, flow=66),
    "windup": (Rig(crouch=0.06, lean=-12, thigh=(30, -25), knee=(20, 10), shoulder=(166, 20), elbow=(30, 40),
                   weapon=-58, flow=30),),
    "strike": (Rig(crouch=0.1, lean=20, head=-8, thigh=(40, -30), knee=(30, 10), shoulder=(80, -22),
                   elbow=(4, 40), weapon=102, flow=62),),
    "stagger": (Rig(lean=-22, head=16, thigh=(-12, 18), knee=(18, 8), shoulder=(40, 100), elbow=(60, 40),
                    weapon=-20, tilt=-6, flow=90),),
    "down": (Rig(thigh=(16, 6), knee=(26, 10), shoulder=(128, 90), elbow=(20, 20), weapon=86, tilt=-90, flow=90),),
    "fall": (Rig(lean=4, thigh=(25, -10), knee=(35, 25), shoulder=(120, 60), elbow=(30, 30), weapon=40, flow=110),),
    "leap": (Rig(lean=16, thigh=(78, 40), knee=(100, 84), foot=(10, 20), shoulder=(140, 40), elbow=(40, 60),
                 weapon=60, flow=130),),                                  # knees tucked over a crate
    "climb": CLIMB,
}
