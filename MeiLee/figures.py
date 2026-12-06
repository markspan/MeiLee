"""The characters, rendered as lit pixel art from rigged skeletons.

* **Mei Lee**, the hero: a crimson jacket with gold trim, navy trousers, wrapped
  forearms, a gold sash, and a high bun with a ribbon and a long ponytail.
* **The Crow**: lean and quick, in a violet hooded cloak with a long beaked
  bone mask, feathered shoulders and a staff.
* **The Golem**: a hunched brute of mossy stone with boulder shoulders,
  huge fists and a glowing heart-stone.
* **The Warden**: tall, in bronze armour with great pauldrons, a crested
  helm, a crimson cape and plume, throwing ring blades.

A :class:`Character` holds a figure's proportions, materials, its drawing
function (shapes placed on the rig's joints, back to front) and its moves:
named loops of :class:`~MeiLee.poses.Rig`. :class:`FigureDrawer`
renders sprites through :mod:`MeiLee.raster` and caches them; facing
left is a mirror image.
"""

from __future__ import annotations

import math
import time
from collections.abc import Callable
from dataclasses import dataclass

import pygame

from .animation import Pose
from .poses import Build, Joints, Point, Rig, add, breathe, cloth, lerp, run_cycle, solve, walk_cycle
from .raster import Canvas, Material

FAR = 0.74                   # light on the far arm and leg


# ---------------------------------------------------------------- geometry
def unit(v: Point) -> Point:
    length = math.hypot(*v) or 1.0
    return v[0] / length, v[1] / length


def sub(p: Point, q: Point) -> Point:
    return p[0] - q[0], p[1] - q[1]


@dataclass(frozen=True, slots=True)
class Frame:
    """A local frame: ``at(forward, upward)`` gives a point in figure pixels."""

    origin: Point
    up: Point

    @property
    def forward(self) -> Point:
        return -self.up[1], self.up[0]

    @property
    def angle(self) -> float:
        f = self.forward
        return math.degrees(math.atan2(f[1], f[0]))

    def at(self, forward: float, upward: float) -> Point:
        f = self.forward
        return (self.origin[0] + f[0] * forward + self.up[0] * upward,
                self.origin[1] + f[1] * forward + self.up[1] * upward)


def frames(j: Joints) -> tuple[Frame, Frame, Frame]:
    """Pelvis, chest and head frames."""
    up = unit(sub(j.chest, j.pelvis))
    head_up = unit(sub(j.head, j.neck))
    return Frame(j.pelvis, up), Frame(j.chest, up), Frame(j.head, head_up)


def leg(cv: Canvas, j: Joints, i: int, layer: int, dim: float, upper: tuple[str, float, float],
        lower: tuple[str, float, float], shoe: tuple[str, float, float]) -> None:
    cv.capsule(j.hips[i], j.knees[i], upper[1], upper[2], upper[0], layer, dim)
    cv.capsule(j.knees[i], j.ankles[i], lower[1], lower[2], lower[0], layer, dim)
    heel = add(j.ankles[i], sub(j.ankles[i], j.toes[i]), 0.22)
    cv.capsule(heel, j.toes[i], shoe[1], shoe[2], shoe[0], layer, dim)


def fist_at(j: Joints, i: int, out: float = 0.7) -> Point:
    return add(j.wrists[i], unit(sub(j.wrists[i], j.elbows[i])), out)


def flap(j: Joints, i: int, reach: float, follow: float = 0.5) -> tuple[Point, Point, Point]:
    """Where a skirt or tabard hanging in front of thigh ``i`` ends: (centre, front, back unit)."""
    hang = unit(lerp((0.0, 1.0), unit(sub(j.knees[i], j.hips[i])), follow))
    bottom = add(j.hips[i], hang, reach)
    return bottom, (hang[1], -hang[0]), hang


# -------------------------------------------------------------------- Mei Lee
MEI_MATERIALS = {
    "skin": Material(((96, 46, 42), (180, 106, 84), (236, 170, 132), (255, 216, 184))),
    "hair": Material(((8, 8, 18), (24, 24, 44), (48, 50, 84), (92, 104, 152))),
    "jacket": Material(((66, 10, 24), (140, 24, 38), (208, 52, 56), (252, 116, 94))),
    "trim": Material(((100, 62, 16), (176, 126, 36), (234, 190, 72), (255, 240, 160)), shine=0.08),
    "trousers": Material(((14, 16, 34), (30, 36, 72), (56, 68, 120), (96, 114, 174))),
    "belt": Material(((10, 10, 14), (28, 26, 34), (54, 50, 62), (96, 90, 108))),
    "wraps": Material(((92, 86, 96), (156, 150, 158), (212, 206, 200), (246, 242, 232))),
    "shoe": Material(((8, 8, 10), (24, 22, 28), (46, 42, 52), (84, 78, 92))),
    "eye": Material(((26, 14, 30),) * 4),
    "white": Material(((206, 200, 204), (230, 226, 228), (246, 244, 244), (255, 255, 255))),
    "lip": Material(((120, 40, 44), (166, 62, 62), (196, 86, 82), (222, 120, 110))),
}
MEI_BUILD = Build(head=3.55, neck=1.3, torso=8.4, shoulder=3.5, hip=2.6, thigh=7.0, shin=6.8, ankle=1.1,
                  upper_arm=5.0, forearm=4.6, foot=2.8)


def _mei_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 1.05, 0.95, "skin", layer, dim)
    cv.capsule(s, lerp(s, e, 0.55), 1.6, 1.35, "jacket", layer, dim)
    cv.capsule(lerp(s, e, 0.5), lerp(s, e, 0.58), 1.4, 1.4, "trim", layer, dim)
    cv.capsule(e, w, 1.0, 0.85, "wraps", layer, dim)
    cv.ellipse(fist_at(j, i), 1.25, 1.15, "skin", layer, dim=dim)


def _mei_head(cv: Canvas, h: Frame, rig: Rig, layer: int) -> None:
    cv.ellipse(h.at(1.05, -0.25), 2.85, 3.15, "skin", layer, angle=h.angle)
    cv.capsule(h.at(2.6, -1.6), h.at(1.2, -2.9), 0.9, 0.9, "skin", layer)              # jaw and chin
    cv.ellipse(h.at(-1.45, 0.85), 2.55, 2.85, "hair", layer + 1, angle=h.angle)
    cv.polygon([h.at(-1.6, 3.4), h.at(1.4, 3.5), h.at(3.1, 2.6), h.at(3.8, 1.5), h.at(2.7, 1.75),
                h.at(1.4, 2.3), h.at(0.0, 1.6), h.at(-1.0, 0.0)], "hair", layer + 1)
    cv.capsule(h.at(-0.9, 0.8), h.at(-0.7, -2.4), 0.55, 0.35, "hair", layer + 1)
    cv.ellipse(h.at(-1.8, 3.2), 2.0, 1.8, "hair", layer + 1)
    cv.capsule(h.at(-3.1, 2.5), h.at(-1.5, 3.9), 0.62, 0.62, "jacket", layer + 2)
    if cv.detail >= 3:
        cv.ellipse(h.at(2.45, 0.3), 0.62, 0.52, "white", layer + 3, angle=h.angle)
        cv.ellipse(h.at(2.7, 0.28), 0.34, 0.46, "eye", layer + 4, angle=h.angle)
        cv.capsule(h.at(1.75, 1.3), h.at(3.0, 1.42), 0.2, 0.15, "hair", layer + 4)
        cv.capsule(h.at(2.95, -1.55), h.at(3.35, -1.62), 0.15, 0.12, "lip", layer + 4)
    else:
        cv.pixel(h.at(2.45, 0.35), "eye")
        cv.pixel(h.at(2.45, 1.35), "hair", 1)
        cv.pixel(h.at(3.45, -1.75), "skin", 1)


def draw_mei(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    if j.back:
        _mei_back(cv, j, rig, b)
        return
    p, t, h = frames(j)
    # behind the body: ponytail, ribbon ends, sash ends
    tail = cloth(h.at(-2.9, 2.7), 7, 1.95, rig.flow + 6, curl=4, wave=rig.wave, ripple=16, droop=0.45, limit=112)
    cv.chain(tail, 1.25, 0.35, "hair", 0)
    for k, off in enumerate((-14, 12)):
        cv.chain(cloth(h.at(-2.7, 3.2), 3, 1.4, rig.flow + off, curl=12, wave=rig.wave + k * 1.9, limit=110),
                 0.55, 0.3, "jacket", 1)
    for k, off in enumerate((-6, 10)):
        cv.chain(cloth(p.at(-2.3, 2.1), 4, 1.75, rig.flow * 0.8 + off, curl=6, wave=rig.wave + 1.7 * k,
                       droop=0.5, limit=100), 0.8, 0.45, "trim", 2)
    trousers_up, trousers_low, shoe = ("trousers", 2.15, 1.75), ("trousers", 1.8, 1.15), ("shoe", 1.2, 0.85)
    leg(cv, j, 1, 10, FAR, trousers_up, trousers_low, shoe)
    _mei_arm(cv, j, 1, 12, FAR)
    cv.polygon([t.at(-1.4, 1.6), t.at(-2.8, 0.7), t.at(-2.9, -1.6), p.at(-2.35, 2.4), p.at(-2.6, -0.6),
                p.at(2.4, -0.6), p.at(2.05, 2.4), t.at(2.8, -1.4), t.at(2.4, 0.6), t.at(1.3, 1.6)], "jacket", 20)
    cv.capsule(t.at(-1.3, 1.5), t.at(1.4, 1.5), 0.62, 0.62, "trim", 21)
    cv.capsule(t.at(1.3, 1.3), t.at(2.4, -1.3), 0.45, 0.45, "trim", 21)
    cv.capsule(p.at(-2.45, 2.0), p.at(2.25, 2.0), 1.05, 1.05, "belt", 21)
    cv.ellipse(p.at(1.9, 2.0), 0.95, 0.9, "trim", 21)
    leg(cv, j, 0, 30, 1.0, trousers_up, trousers_low, shoe)
    bottom, side, _ = flap(j, 0, b.thigh * 0.45)
    front, back = add(bottom, side, 2.3), add(bottom, side, -2.6)
    cv.polygon([p.at(-2.5, 1.0), p.at(2.3, 1.0), front, back], "jacket", 32)
    cv.capsule(back, front, 0.45, 0.45, "trim", 33)
    cv.capsule(t.at(0.0, 0.4), j.neck, 1.15, 1.05, "skin", 33)
    _mei_head(cv, h, rig, 34)
    _mei_arm(cv, j, 0, 40, 1.0)


def _mei_back(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    for i in (0, 1):
        cv.capsule(j.hips[i], j.knees[i], 2.1, 1.8, "trousers", 10)
        cv.capsule(j.knees[i], j.ankles[i], 1.8, 1.2, "trousers", 10)
        cv.ellipse(add(j.ankles[i], (0.0, 0.5)), 1.25, 0.95, "shoe", 10)
    cv.polygon([t.at(-3.0, 0.9), t.at(3.0, 0.9), t.at(3.4, -1.0), p.at(2.5, 2.6), p.at(3.0, -1.4),
                p.at(-3.0, -1.4), p.at(-2.5, 2.6), t.at(-3.4, -1.0)], "jacket", 20)
    cv.capsule(p.at(-2.6, 2.1), p.at(2.6, 2.1), 1.05, 1.05, "belt", 21)
    cv.ellipse(p.at(0.0, 2.1), 1.1, 1.0, "trim", 22)
    for k, off in enumerate((-1.0, 1.0)):
        cv.chain(cloth(p.at(off * 0.5, 1.8), 4, 1.7, 6 * off, wave=rig.wave + k, ripple=10, side=1),
                 0.8, 0.45, "trim", 22)
    for i in (0, 1):
        _mei_arm(cv, j, i, 40, 1.0)
    cv.capsule(t.at(0.0, 0.4), j.neck, 1.2, 1.1, "skin", 33)
    cv.ellipse(h.origin, 3.2, 3.35, "hair", 34)
    cv.ellipse(h.at(0.0, 3.1), 2.0, 1.75, "hair", 35)
    cv.capsule(h.at(-1.4, 2.2), h.at(1.4, 2.2), 0.6, 0.6, "jacket", 36)
    cv.chain(cloth(h.at(0.0, 1.8), 7, 2.0, 3, wave=rig.wave, ripple=9, side=1), 1.25, 0.35, "hair", 37)


MEI_STAND = Rig(lean=3, thigh=(10, -8), knee=(8, 5), shoulder=(18, 4), elbow=(104, 112), flow=8)
CLIMB = (
    Rig(back=True, thigh=(0, 52), shoulder=(168, 140), elbow=(40, 62), flow=0, wave=0.0),
    Rig(back=True, thigh=(24, 26), shoulder=(154, 154), elbow=(52, 52), flow=0, wave=1.6),
    Rig(back=True, thigh=(52, 0), shoulder=(140, 168), elbow=(62, 40), flow=0, wave=3.1),
    Rig(back=True, thigh=(26, 24), shoulder=(154, 154), elbow=(52, 52), flow=0, wave=4.7),
)
MEI_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(MEI_STAND),
    "run": run_cycle(8),
    "jump": (Rig(lean=8, thigh=(58, 6), knee=(74, 30), foot=(26, 30), shoulder=(155, 118), elbow=(14, 22),
                 flow=10),),
    "peak": (Rig(lean=6, thigh=(72, 22), knee=(98, 72), foot=(20, 20), shoulder=(100, 62), elbow=(42, 52),
                 flow=60),),
    "fall": (Rig(lean=0, thigh=(26, -10), knee=(30, 18), foot=(22, 10), shoulder=(122, 76), elbow=(26, 22),
                 flow=108, wave=1.0),),
    "duck": (Rig(crouch=0.42, lean=22, head=-14, thigh=(80, 38), knee=(118, 104), foot=(0, 14),
                 shoulder=(62, 34), elbow=(96, 104), flow=20),),
    "land": (Rig(crouch=0.3, lean=18, thigh=(60, 10), knee=(90, 66), shoulder=(52, 30), elbow=(70, 70), flow=30),),
    "punch": (
        Rig(crouch=0.05, lean=-2, thigh=(24, -22), knee=(14, 8), shoulder=(-34, 42), elbow=(124, 102), flow=12),
        Rig(crouch=0.06, lean=12, head=-6, thigh=(30, -26), knee=(16, 6), shoulder=(88, -24), elbow=(2, 126),
            flow=30),
        Rig(crouch=0.04, lean=6, thigh=(26, -22), knee=(14, 8), shoulder=(56, 8), elbow=(64, 92), flow=20),
    ),
    "kick": (
        Rig(lean=-8, thigh=(96, -10), knee=(130, 30), foot=(20, 20), shoulder=(42, -30), elbow=(82, 60), flow=70),
        Rig(lean=-24, head=10, thigh=(98, -30), knee=(0, 52), foot=(-12, 26), shoulder=(52, -62), elbow=(36, 30),
            flow=92),
        Rig(lean=-10, thigh=(72, -20), knee=(92, 40), shoulder=(46, -22), elbow=(62, 50), flow=80),
    ),
    "climb": CLIMB,
    "hurt": (Rig(crouch=0.05, lean=-26, head=22, thigh=(-10, 20), knee=(20, 10), shoulder=(72, 112),
                 elbow=(50, 40), tilt=-10, flow=96, wave=2.0),),
    "down": (Rig(lean=0, head=-12, thigh=(22, 8), knee=(34, 14), foot=(30, 30), shoulder=(140, 100),
                 elbow=(22, 34), tilt=-90, flow=90, wave=0.5),),
    "getup": (Rig(crouch=0.46, lean=26, thigh=(86, -30), knee=(96, 150), foot=(10, 40), shoulder=(62, 20),
                  elbow=(42, 62), flow=24),),
}


# ------------------------------------------------------------------- Crow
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
    "climb": CLIMB,
}


# ------------------------------------------------------------------ Golem
GOLEM_MATERIALS = {
    "stone": Material(((44, 44, 46), (92, 92, 86), (142, 140, 122), (194, 190, 164))),
    "slab": Material(((26, 26, 30), (56, 56, 58), (92, 92, 88), (132, 130, 118))),
    "moss": Material(((18, 42, 18), (42, 88, 32), (86, 136, 52), (146, 186, 86))),
    "rune": Material(((120, 255, 236),) * 4, emissive=True),
    "core": Material(((220, 255, 250),) * 4, emissive=True),
}
GOLEM_BUILD = Build(head=2.8, neck=0.2, torso=11.0, shoulder=5.5, hip=3.4, thigh=6.6, shin=6.2, ankle=2.0,
                    upper_arm=7.6, forearm=7.6, foot=3.6)


def _golem_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 2.4, 2.0, "stone", layer, dim)
    cv.capsule(e, w, 2.2, 2.9, "stone", layer, dim)
    cv.capsule(lerp(e, w, 0.42), lerp(e, w, 0.5), 2.6, 2.6, "slab", layer, dim)
    direction = unit(sub(w, e))
    fist = add(w, direction, 1.6)
    cv.ellipse(fist, 3.2, 2.8, "stone", layer, dim=dim, angle=math.degrees(math.atan2(direction[1], direction[0])))
    cv.capsule(add(fist, direction, 1.2), add(add(fist, direction, 1.2), (direction[1], -direction[0]), 1.6),
               0.3, 0.3, "slab", layer, dim)


def draw_golem(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    stone_leg = (("stone", 2.8, 2.4), ("stone", 2.6, 2.2), ("slab", 2.0, 1.7))
    _golem_arm(cv, j, 1, 8, FAR)
    cv.ellipse(add(j.shoulders[1], t.up, 1.4), 3.4, 3.0, "stone", 8, dim=FAR, angle=t.angle)
    leg(cv, j, 1, 10, FAR, *stone_leg)
    body = [t.at(-4.4, 0.4), t.at(-3.0, 3.2), t.at(0.4, 3.8), t.at(3.6, 2.6), t.at(5.4, -0.6), t.at(4.6, -4.0),
            p.at(2.8, 2.4), p.at(2.6, -0.6), p.at(-2.6, -0.6), p.at(-3.6, 3.6), t.at(-5.0, -2.6)]
    cv.polygon(body, "stone", 20, soft=0.9)
    cv.capsule(t.at(-4.2, -1.2), t.at(2.0, -2.2), 0.32, 0.32, "slab", 21)
    cv.capsule(t.at(-3.4, -4.6), p.at(1.8, 2.8), 0.3, 0.3, "slab", 21)
    cv.capsule(t.at(-0.6, 3.4), t.at(-1.8, 0.6), 0.3, 0.3, "slab", 21)
    cv.ellipse(t.at(-2.0, 3.0), 2.8, 1.3, "moss", 21, angle=t.angle)
    for k, (x, length) in enumerate(((-3.6, 2.8), (-2.4, 2.0), (-1.0, 1.3))):
        cv.capsule(t.at(x, 2.6), t.at(x - 0.2, 2.6 - length), 0.45 - k * 0.05, 0.3, "moss", 21)
    core = t.at(4.3, -1.3)
    for end in (t.at(5.0, 0.4), t.at(4.0, -3.4), t.at(2.6, -0.6)):
        cv.capsule(core, end, 0.3, 0.25, "rune", 22)
    cv.ellipse(core, 1.2, 1.2, "core", 22)
    leg(cv, j, 0, 30, 1.0, *stone_leg)
    cv.polygon([p.at(-2.6, 1.6), p.at(2.8, 1.4), p.at(2.4, -2.0), p.at(-2.2, -1.8)], "slab", 32)
    shoulder = add(j.shoulders[0], t.up, 1.4)
    cv.ellipse(shoulder, 3.9, 3.4, "stone", 36, angle=t.angle)
    cv.capsule(add(shoulder, t.forward, -2.6), add(shoulder, t.forward, 2.2), 0.3, 0.3, "slab", 37)
    cv.capsule(add(add(shoulder, t.forward, 0.8), t.up, -0.4), add(add(shoulder, t.forward, 2.0), t.up, -2.4),
               0.28, 0.25, "rune", 37)
    cv.ellipse(add(shoulder, t.up, 2.0), 2.4, 1.1, "moss", 37, angle=t.angle)
    hd = Frame(t.at(4.2, 2.2), h.up)                 # jutting forward from the top of the chest
    cv.polygon([hd.at(-2.4, 2.2), hd.at(1.4, 2.8), hd.at(3.2, 1.2), hd.at(3.2, -1.6), hd.at(1.0, -2.6),
                hd.at(-2.2, -1.8)], "stone", 38, soft=0.8)
    cv.capsule(hd.at(-1.0, 1.6), hd.at(3.6, 1.2), 0.85, 0.8, "slab", 39)
    cv.capsule(hd.at(1.0, 0.2), hd.at(3.1, 0.1), 0.45, 0.45, "rune", 40)
    cv.ellipse(hd.at(-1.0, 2.5), 1.9, 0.8, "moss", 40, angle=hd.angle)
    _golem_arm(cv, j, 0, 42, 1.0)


GOLEM_STAND = Rig(crouch=0.1, lean=20, head=-10, thigh=(16, -10), knee=(18, 12), shoulder=(8, -4),
                  elbow=(14, 10), flow=0)
GOLEM_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(GOLEM_STAND, depth=0.03),
    "crouch": (Rig(crouch=0.32, lean=34, head=-18, thigh=(62, -34), knee=(70, 40), shoulder=(-36, -50),
                   elbow=(30, 24)),),
    "leap": (Rig(lean=16, head=-12, thigh=(74, 30), knee=(92, 84), foot=(20, 30), shoulder=(118, 94),
                 elbow=(18, 26)),),
    "heave": (Rig(crouch=0.06, lean=-8, head=-4, thigh=(18, -16), knee=(14, 10), shoulder=(168, 158),
                  elbow=(34, 40)),),
    "run": walk_cycle(8, stride=18, knee_lift=28, lean=22, arm=16, elbow=14, bob=0.04, head=-10),
    "windup": (Rig(crouch=0.12, lean=10, head=-6, thigh=(28, -20), knee=(22, 12), shoulder=(-74, 6),
                   elbow=(86, 12)),),
    "strike": (Rig(crouch=0.12, lean=30, head=-16, thigh=(38, -26), knee=(26, 10), shoulder=(84, -8),
                   elbow=(0, 18)),),
    "stagger": (Rig(crouch=0.06, lean=2, head=8, thigh=(-6, 14), knee=(12, 8), shoulder=(30, 52), elbow=(40, 30),
                    tilt=-5),),
    "down": (Rig(thigh=(30, 20), knee=(40, 30), shoulder=(24, 10), elbow=(16, 12), tilt=-86),),
    "fall": (Rig(lean=14, thigh=(16, -6), knee=(22, 16), shoulder=(62, 40), elbow=(30, 30)),),
}


# ----------------------------------------------------------------- Warden
WARDEN_MATERIALS = {
    "bronze": Material(((58, 34, 14), (122, 80, 30), (188, 136, 58), (244, 204, 118)), shine=0.12),
    "iron": Material(((14, 14, 20), (34, 34, 46), (62, 64, 80), (106, 110, 130)), shine=0.06),
    "crimson": Material(((52, 8, 16), (110, 20, 30), (168, 36, 42), (222, 82, 72))),
    "leather": Material(((38, 22, 14), (74, 46, 28), (114, 76, 46), (160, 114, 74))),
    "glow": Material(((255, 200, 90),) * 4, emissive=True),
}
WARDEN_BUILD = Build(head=3.8, neck=1.4, torso=11.8, shoulder=5.0, hip=3.4, thigh=9.4, shin=9.0, ankle=1.4,
                     upper_arm=7.2, forearm=6.6, foot=3.6)


def _warden_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 1.7, 1.5, "iron", layer, dim)
    cv.capsule(e, w, 1.6, 1.8, "bronze", layer, dim)
    cv.capsule(lerp(e, w, 0.15), lerp(e, w, 0.2), 1.8, 1.8, "iron", layer, dim)
    cv.ellipse(fist_at(j, i, 0.9), 1.55, 1.45, "iron", layer, dim=dim)


def _pauldron(cv: Canvas, centre: Point, t: Frame, layer: int, dim: float) -> None:
    cv.ellipse(centre, 3.8, 3.0, "bronze", layer, angle=t.angle, dim=dim)
    lower = add(centre, t.up, -1.6)
    cv.ellipse(lower, 3.4, 1.8, "bronze", layer, angle=t.angle, dim=dim)
    cv.capsule(add(lower, t.forward, -3.2), add(lower, t.forward, 3.0), 0.4, 0.4, "iron", layer + 1, dim)


def disc(cv: Canvas, centre: Point, squash: float, layer: int) -> None:
    """A bronze ring blade; ``squash`` turns it towards edge-on."""
    cv.ellipse(centre, 3.2 * squash + 0.6, 3.2, "bronze", layer)
    cv.ellipse(centre, 1.3 * squash + 0.2, 1.3, "iron", layer + 1)


def draw_warden(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    edge = cloth(t.at(-3.0, 1.8), 6, 3.6, rig.flow * 0.5 + 4, curl=2, wave=rig.wave, ripple=10, droop=0.65,
                 limit=60)
    hem = lerp(j.knees[1], j.ankles[1], 0.55)
    cv.polygon([t.at(-1.0, 2.2), *edge, add(lerp(edge[-1], hem, 0.5), (0.0, 1.0)), hem, t.at(-1.4, -3.0)],
               "crimson", 0, soft=0.45)
    _pauldron(cv, add(j.shoulders[1], t.up, 0.9), t, 8, FAR)
    armour_leg = (("iron", 2.6, 2.2), ("iron", 2.2, 1.8), ("iron", 1.7, 1.4))
    leg(cv, j, 1, 10, FAR, *armour_leg)
    cv.ellipse(j.knees[1], 1.8, 1.6, "bronze", 10, dim=FAR)
    _warden_arm(cv, j, 1, 12, FAR)
    cv.polygon([t.at(-2.0, 2.2), t.at(-3.8, 0.8), t.at(-3.4, -3.2), p.at(-2.6, 2.2), p.at(-3.0, -0.6),
                p.at(3.0, -0.6), p.at(2.5, 2.2), t.at(4.0, -2.8), t.at(3.8, 0.8), t.at(2.0, 2.2)], "bronze", 20)
    for k in range(3):
        cv.capsule(t.at(-3.0, -1.8 - 2.0 * k), t.at(3.4, -2.4 - 2.0 * k), 0.32, 0.32, "iron", 21)
    cv.capsule(t.at(-1.8, 2.1), t.at(2.0, 2.1), 1.05, 1.05, "iron", 21)
    cv.capsule(p.at(-2.9, 1.6), p.at(2.8, 1.6), 1.2, 1.2, "leather", 21)
    cv.ellipse(p.at(2.2, 1.6), 1.2, 1.1, "bronze", 22)
    leg(cv, j, 0, 30, 1.0, *armour_leg)
    cv.ellipse(j.knees[0], 1.8, 1.6, "bronze", 30)
    bottom, side, _ = flap(j, 0, b.thigh * 0.95, 0.35)
    cv.polygon([p.at(0.2, 1.0), p.at(3.0, 1.0), add(bottom, side, 2.0), add(bottom, side, -1.2)], "crimson", 32)
    cv.polygon([p.at(-2.8, 1.0), p.at(1.0, 1.2), p.at(1.4, -2.8), p.at(-2.8, -2.2)], "bronze", 33)
    plume = cloth(h.at(-0.6, 5.0), 6, 2.0, 165, wave=rig.wave, ripple=8, droop=0.95 - min(rig.flow, 90) / 400,
                  limit=170)
    cv.chain(plume, 1.5, 0.55, "crimson", 33)
    cv.ellipse(h.at(0.0, 0.3), 3.9, 4.1, "bronze", 34, angle=h.angle)
    cv.polygon([h.at(-2.2, 3.6), h.at(0.6, 5.6), h.at(1.6, 4.2), h.at(0.8, 3.2)], "bronze", 34)
    cv.polygon([h.at(0.6, 0.8), h.at(4.4, 0.6), h.at(4.2, -1.6), h.at(2.6, -3.6), h.at(0.8, -3.4)], "iron", 35)
    cv.capsule(h.at(1.6, 0.1), h.at(3.9, 0.0), 0.5, 0.5, "glow", 36)
    cv.capsule(h.at(-0.6, 1.4), h.at(4.4, 1.2), 0.62, 0.55, "bronze", 37)
    _pauldron(cv, add(j.shoulders[0], t.up, 1.0), t, 41, 1.0)
    _warden_arm(cv, j, 0, 44, 1.0)
    if rig.holding:
        disc(cv, fist_at(j, 0, 1.8), 1.0, 46)
        cv.ellipse(fist_at(j, 0, 0.9), 1.55, 1.45, "iron", 48)


WARDEN_STAND = Rig(lean=2, thigh=(12, -12), knee=(6, 6), shoulder=(10, -6), elbow=(34, 20), flow=15)
WARDEN_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(WARDEN_STAND, depth=0.012),
    "run": walk_cycle(8, stride=22, knee_lift=30, lean=4, arm=12, elbow=34, flow=35),
    "windup": (Rig(lean=-10, thigh=(28, -20), knee=(16, 8), shoulder=(170, -20), elbow=(20, 30), flow=30),),
    "strike": (Rig(lean=18, head=-6, thigh=(34, -26), knee=(20, 8), shoulder=(96, -30), elbow=(0, 40), flow=50),),
    "throw": (
        Rig(lean=-6, thigh=(24, -20), knee=(14, 8), shoulder=(-42, 30), elbow=(102, 40), flow=25),
        Rig(lean=14, thigh=(32, -24), knee=(18, 8), shoulder=(86, -20), elbow=(6, 30), flow=40, holding=False),
    ),
    "stagger": (Rig(lean=-18, head=14, thigh=(-8, 14), knee=(14, 6), shoulder=(40, 90), elbow=(50, 40), tilt=-5,
                    flow=50),),
    "down": (Rig(crouch=0.46, lean=30, head=34, thigh=(70, -10), knee=(76, 120), foot=(0, 60),
                 shoulder=(50, 10), elbow=(10, 30), flow=0, holding=False),),
    "fall": (Rig(lean=4, thigh=(24, -10), knee=(30, 20), shoulder=(100, 50), elbow=(30, 30), flow=90),),
}


# -------------------------------------------------------------- characters
SOLE = 1.6                           # units the soles reach below the feet


class Scaled:
    """A canvas seen through a uniform scale about the feet, so a figure can be drawn bigger."""

    def __init__(self, canvas: Canvas, k: float):
        self.canvas, self.k = canvas, k

    def _at(self, p: Point) -> Point:
        return p[0] * self.k, p[1] * self.k - (self.k - 1) * SOLE   # the soles stay on the ground

    def capsule(self, a: Point, b: Point, ra: float, rb: float, material: str, layer: int, dim: float = 1.0) -> None:
        self.canvas.capsule(self._at(a), self._at(b), ra * self.k, rb * self.k, material, layer, dim)

    def ellipse(self, centre: Point, rx: float, ry: float, material: str, layer: int, angle: float = 0.0,
                dim: float = 1.0) -> None:
        self.canvas.ellipse(self._at(centre), rx * self.k, ry * self.k, material, layer, angle, dim)

    def polygon(self, points, material: str, layer: int, dim: float = 1.0, soft: float = 0.75) -> None:
        self.canvas.polygon([self._at(p) for p in points], material, layer, dim, soft)

    def chain(self, points, r0: float, r1: float, material: str, layer: int, dim: float = 1.0) -> None:
        self.canvas.chain([self._at(p) for p in points], r0 * self.k, r1 * self.k, material, layer, dim)

    def pixel(self, point: Point, material: str, tone: int = 0) -> None:
        self.canvas.pixel(self._at(point), material, tone)


@dataclass(frozen=True, slots=True)
class Character:
    build: Build
    materials: dict[str, Material]
    draw: Callable[[Canvas, Joints, Rig, Build], None]
    moves: dict[str, tuple[Rig, ...]]
    size: tuple[int, int]            # canvas width, height (units, after scaling)
    feet_row: int                    # canvas row just below the feet
    scale: float = 1.0               # the whole figure drawn this much bigger

    def render(self, name: str, frame: int, detail: int = 1) -> tuple[pygame.Surface, tuple[int, int]]:
        """The sprite, cropped to the figure, and the pixel of its feet's centre."""
        rigs = self.moves.get(name) or self.moves["stand"]
        rig = rigs[frame % len(rigs)]
        width, height = self.size
        anchor = (width // 2, self.feet_row)
        canvas = Canvas(width, height, anchor, self.materials, detail)
        target = canvas if self.scale == 1.0 else Scaled(canvas, self.scale)
        self.draw(target, solve(rig, self.build), rig, self.build)  # type: ignore[arg-type]
        return crop(canvas.to_surface(), (anchor[0] * detail, anchor[1] * detail))


GOLEM_SCALE = 1.45                   # Golems tower over Mei Lee

CHARACTERS = {
    "mei": Character(MEI_BUILD, MEI_MATERIALS, draw_mei, MEI_MOVES, (80, 54), 48),
    "crow": Character(CROW_BUILD, CROW_MATERIALS, draw_crow, CROW_MOVES, (88, 64), 56),
    "golem": Character(GOLEM_BUILD, GOLEM_MATERIALS, draw_golem, GOLEM_MOVES, (124, 82), 74, GOLEM_SCALE),
    "warden": Character(WARDEN_BUILD, WARDEN_MATERIALS, draw_warden, WARDEN_MOVES, (100, 72), 64),
}


def frame_count(style: str, name: str) -> int:
    character = CHARACTERS[style]
    return len(character.moves.get(name) or character.moves["stand"])


def crop(surface: pygame.Surface, anchor: tuple[int, int]) -> tuple[pygame.Surface, tuple[int, int]]:
    """Cut a sprite down to its visible pixels, moving the anchor with it."""
    box = surface.get_bounding_rect()
    if box.w == 0:
        return surface, anchor
    return surface.subsurface(box).copy(), (anchor[0] - box.x, anchor[1] - box.y)


class FigureDrawer:
    """Renders figures on demand and keeps them."""

    def __init__(self, detail: int = 1) -> None:
        self.detail = detail
        self._cache: dict[tuple[str, str, int, int, bool], tuple[pygame.Surface, tuple[int, int]]] = {}
        self._pending = [(style, name, k) for style, c in CHARACTERS.items() for name, rigs in c.moves.items()
                         for k in range(len(rigs))]
        self._discs: list[tuple[pygame.Surface, tuple[int, int]]] = []

    def figure(self, style: str, pose: Pose, flash: bool = False) -> tuple[pygame.Surface, tuple[int, int]]:
        """The sprite for a pose and the pixel of its feet's centre."""
        frame = pose.frame % frame_count(style, pose.name)
        key = (style, pose.name, frame, pose.facing, flash)
        if key not in self._cache:
            if flash:
                surface, anchor = self.figure(style, Pose(pose.name, frame, pose.facing))
                surface = surface.copy()
                surface.fill((255, 255, 255, 0), special_flags=pygame.BLEND_RGBA_MAX)
            elif pose.facing < 0:
                surface, anchor = self.figure(style, Pose(pose.name, frame, 1))
                surface = pygame.transform.flip(surface, True, False)
                anchor = (surface.get_width() - anchor[0], anchor[1])
            else:
                surface, anchor = CHARACTERS[style].render(pose.name, frame, self.detail)
            self._cache[key] = (surface, anchor)
        return self._cache[key]

    def blit(self, target: pygame.Surface, style: str, pose: Pose, x: float, y: float, flash: bool = False) -> None:
        surface, (ax, ay) = self.figure(style, pose, flash)
        target.blit(surface, (round(x - ax), round(y - ay)))

    def disc(self, spin: int) -> tuple[pygame.Surface, tuple[int, int]]:
        """A thrown ring blade, in four turning steps."""
        if not self._discs:
            for k in range(4):
                canvas = Canvas(12, 12, (6, 6), WARDEN_MATERIALS, self.detail)
                disc(canvas, (0.0, 0.0), (1.0, 0.6, 0.15, 0.6)[k], 0)
                self._discs.append((canvas.to_surface(), (6 * self.detail, 6 * self.detail)))
        return self._discs[spin % 4]

    def warm(self, budget: float) -> bool:
        """Render waiting sprites for up to ``budget`` seconds; True once all are ready."""
        end = time.perf_counter() + budget
        while self._pending and time.perf_counter() < end:
            style, name, k = self._pending.pop()
            self.figure(style, Pose(name, k, 1))
        return not self._pending
