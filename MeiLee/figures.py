"""The characters, rendered as lit pixel art from rigged skeletons.

* **Mei Lee**, the hero: slim and long-legged, in a fitted crimson jacket
  with gold trim and frog buttons, navy trousers, wrapped forearms, a gold
  sash, and a high bun with a jade pin, a ribbon and a long ponytail.
* **The Crow**: lean and quick, in a violet hooded cloak with a long beaked
  bone mask, feathered shoulders and a staff.
* **The Golem**: a hunched brute of mossy stone with boulder shoulders,
  huge fists and a glowing heart-stone.
* **The terracotta archers**: soldiers of baked clay with traces of red and
  green paint, lamellar armour, topknots and crossbows.
* **The Dragon Warden**: a festival lion-dragon come to life: a huge round
  red-and-gold head with lashed eyes, a mirror, a horn, fur brows and a
  bearded gaping mouth, a long scaled cloth body with a fur fringe, furry
  legs and a pom-pom tail. He breathes fire.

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
    "iris": Material(((40, 22, 14), (70, 40, 22), (104, 64, 34), (140, 92, 52))),
    "blush": Material(((214, 124, 110), (226, 138, 120), (236, 150, 130), (244, 164, 142))),
    "jade": Material(((14, 70, 54), (30, 120, 90), (64, 176, 132), (150, 230, 190)), shine=0.1),
}
#: Slim and long-legged: an acrobat's proportions.
MEI_BUILD = Build(head=3.4, neck=1.35, torso=8.2, shoulder=3.2, hip=2.4, thigh=7.6, shin=7.4, ankle=1.1,
                  upper_arm=5.0, forearm=4.7, foot=2.7)


def _mei_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 0.9, 0.78, "skin", layer, dim)
    cv.capsule(s, lerp(s, e, 0.55), 1.4, 1.1, "jacket", layer, dim)
    cv.capsule(lerp(s, e, 0.5), lerp(s, e, 0.57), 1.18, 1.18, "trim", layer, dim)
    cv.capsule(e, w, 0.82, 0.66, "wraps", layer, dim)
    cv.capsule(lerp(e, w, 0.45), lerp(e, w, 0.5), 0.86, 0.86, "jacket", layer, dim)   # red binding
    cv.ellipse(fist_at(j, i, 0.6), 1.0, 0.92, "skin", layer, dim=dim)


def _mei_head(cv: Canvas, h: Frame, rig: Rig, layer: int) -> None:
    """A soft oval face in three-quarter profile, fringe, bun and jade pin."""
    a = h.angle
    cv.ellipse(h.at(0.9, 0.1), 2.6, 2.9, "skin", layer, angle=a)                      # skull and cheek
    cv.polygon([h.at(1.2, -1.4), h.at(3.3, -1.0), h.at(3.05, -2.2), h.at(2.2, -2.95),
                h.at(1.0, -2.6)], "skin", layer)                                        # small rounded chin
    cv.polygon([h.at(3.2, 0.4), h.at(3.85, -0.55), h.at(3.25, -0.75)], "skin", layer)  # nose
    # hair: crown, fringe sweeping over the brow, sideburn, bun with a jade pin
    cv.ellipse(h.at(-0.9, 0.9), 2.7, 2.9, "hair", layer + 1, angle=a)
    cv.polygon([h.at(-1.8, 3.1), h.at(1.0, 3.35), h.at(2.8, 2.7), h.at(3.5, 1.65), h.at(2.6, 1.85),
                h.at(1.9, 1.45), h.at(1.3, 2.0), h.at(0.2, 1.5), h.at(-1.0, -0.4)], "hair", layer + 1)
    cv.capsule(h.at(-0.2, 0.9), h.at(0.1, -1.6), 0.5, 0.3, "hair", layer + 1)          # sideburn
    cv.ellipse(h.at(-1.9, 3.5), 1.75, 1.55, "hair", layer + 1)                         # bun
    cv.capsule(h.at(-3.6, 3.0), h.at(-0.6, 4.4), 0.22, 0.22, "jade", layer + 2)        # hairpin
    cv.ellipse(h.at(-0.6, 4.4), 0.42, 0.42, "jade", layer + 2)
    cv.capsule(h.at(-3.0, 2.6), h.at(-1.6, 2.4), 0.5, 0.45, "jacket", layer + 2)       # ribbon
    if cv.detail >= 3:
        cv.ellipse(h.at(2.3, 0.15), 0.78, 0.62, "white", layer + 3, angle=a)           # almond eye
        cv.ellipse(h.at(2.62, 0.12), 0.46, 0.56, "iris", layer + 4, angle=a)
        cv.ellipse(h.at(2.72, 0.1), 0.24, 0.3, "eye", layer + 5, angle=a)
        cv.pixel(h.at(2.5, 0.42), "white", 3)                                           # catch light
        cv.capsule(h.at(1.55, 0.72), h.at(3.0, 0.62), 0.16, 0.12, "eye", layer + 5)     # upper lash line
        cv.capsule(h.at(1.7, 1.3), h.at(2.95, 1.25), 0.16, 0.1, "hair", layer + 5)      # brow
        cv.ellipse(h.at(1.6, -0.9), 0.45, 0.26, "blush", layer + 3, angle=a)
        cv.capsule(h.at(2.65, -1.55), h.at(3.2, -1.45), 0.16, 0.12, "lip", layer + 4)  # mouth
    else:
        cv.pixel(h.at(2.45, 0.2), "eye")
        cv.pixel(h.at(2.45, 1.2), "hair", 1)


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
    trousers_up, trousers_low, shoe = ("trousers", 1.85, 1.45), ("trousers", 1.45, 0.95), ("shoe", 1.0, 0.72)
    leg(cv, j, 1, 10, FAR, trousers_up, trousers_low, shoe)
    _mei_arm(cv, j, 1, 12, FAR)
    # fitted jacket: broad at the shoulder, narrow at the waist
    cv.polygon([t.at(-1.3, 1.6), t.at(-2.5, 0.7), t.at(-2.3, -1.8), p.at(-1.8, 2.5), p.at(-2.2, -0.4),
                p.at(2.0, -0.4), p.at(1.6, 2.5), t.at(2.5, -1.2), t.at(2.3, 0.6), t.at(1.2, 1.6)], "jacket", 20)
    cv.capsule(t.at(-1.2, 1.5), t.at(1.3, 1.5), 0.55, 0.55, "trim", 21)                # mandarin collar
    cv.capsule(t.at(1.2, 1.3), t.at(2.2, -1.2), 0.38, 0.38, "trim", 21)               # diagonal placket
    for k in range(3):
        cv.ellipse(t.at(1.55 + 0.25 * k, 0.5 - 0.85 * k), 0.32, 0.26, "trim", 22)     # frog buttons
    cv.capsule(p.at(-2.0, 2.0), p.at(1.8, 2.0), 0.9, 0.9, "belt", 21)
    cv.ellipse(p.at(1.5, 2.0), 0.8, 0.75, "jade", 22)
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
    "raise": (                                                          # arms up to the great seal
        Rig(lean=-3, head=-14, thigh=(8, -8), knee=(6, 4), shoulder=(196, 148), elbow=(14, 18), flow=14),
        Rig(lean=-4, head=-16, thigh=(8, -8), knee=(6, 4), shoulder=(200, 152), elbow=(8, 12), flow=20, wave=1.6),
        Rig(lean=-4, head=-16, thigh=(8, -8), knee=(6, 4), shoulder=(202, 154), elbow=(6, 10), flow=24, wave=3.1),
        Rig(lean=-3, head=-14, thigh=(8, -8), knee=(6, 4), shoulder=(198, 150), elbow=(11, 15), flow=18, wave=4.7),
    ),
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
    "leap": (Rig(lean=16, thigh=(78, 40), knee=(100, 84), foot=(10, 20), shoulder=(140, 40), elbow=(40, 60),
                 weapon=60, flow=130),),                                  # knees tucked over a crate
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
#: A guardian at rest: the Golem's own stance, frozen in stone.
GOLEM_STATUE = breathe(GOLEM_STAND, depth=0.03)[0]
GOLEM_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(GOLEM_STAND, depth=0.03),
    "statue": (GOLEM_STATUE,),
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


# ----------------------------------------------------------------- Dragon Warden
WARDEN_MATERIALS = {
    "silk": Material(((70, 6, 14), (142, 16, 26), (208, 36, 36), (250, 104, 78))),
    "gold": Material(((96, 60, 10), (176, 124, 24), (236, 186, 54), (255, 236, 140)), shine=0.12),
    "fur": Material(((150, 140, 126), (204, 196, 182), (236, 232, 222), (255, 254, 248))),
    "jade": Material(((10, 62, 46), (24, 112, 80), (52, 170, 120), (130, 226, 180))),
    "white": Material(((200, 196, 196), (228, 226, 226), (246, 246, 246), (255, 255, 255))),
    "pupil": Material(((10, 8, 14),) * 4),
    "mouth": Material(((40, 4, 8), (80, 10, 16), (120, 20, 24), (160, 40, 40))),
    "claw": Material(((30, 26, 22), (64, 58, 50), (110, 102, 90), (170, 162, 150))),
    "glow": Material(((255, 236, 170),) * 4, emissive=True),
    "fire": Material(((255, 120, 30), (255, 170, 50), (255, 220, 110), (255, 250, 210)), emissive=True),
    "mane": Material(((255, 120, 30), (255, 170, 50), (255, 220, 110), (255, 250, 210)), emissive=True),
}
WARDEN_BUILD = Build(head=4.6, neck=2.0, torso=11.0, shoulder=5.0, hip=3.4, thigh=9.0, shin=8.8, ankle=1.4,
                     upper_arm=7.0, forearm=6.4, foot=3.6)


def _fur(cv: Canvas, points: list[Point], radius: float, layer: int, dim: float = 1.0) -> None:
    """A fluffy trim: overlapping tufts along a line of points."""
    for k, pt in enumerate(points):
        cv.ellipse(pt, radius * (1.0 if k % 2 else 0.8), radius * (0.9 if k % 2 else 1.05), "fur", layer, dim=dim)


def _warden_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    """The dancer's arm in a red sleeve with a fur cuff, ending in a gold-clawed paw."""
    s_, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s_, e, 1.8, 1.5, "silk", layer, dim)
    cv.capsule(e, w, 1.5, 1.3, "silk", layer, dim)
    _fur(cv, [lerp(e, w, 0.7), lerp(e, w, 0.85)], 1.6, layer + 1, dim)
    tip, paw = unit(sub(w, e)), fist_at(j, i, 0.5)
    cv.ellipse(paw, 1.5, 1.3, "gold", layer + 1, dim=dim)
    for k in (-1.0, 0.0, 1.0):
        root = add(paw, (-tip[1] * k * 0.9, tip[0] * k * 0.9))
        cv.capsule(root, add(root, tip, 1.6), 0.4, 0.12, "claw", layer + 2, dim)


LION_HEAD_SCALE = 1.35                 # the festival head is bigger than any natural head


class _Zoom:
    """A canvas seen through a uniform scale about one point (to draw a part bigger)."""

    def __init__(self, canvas: Canvas, centre: Point, k: float):
        self.canvas, self.centre, self.k, self.detail = canvas, centre, k, canvas.detail

    def _at(self, p: Point) -> Point:
        return (self.centre[0] + (p[0] - self.centre[0]) * self.k, self.centre[1] + (p[1] - self.centre[1]) * self.k)

    def capsule(self, a: Point, b: Point, ra: float, rb: float, material: str, layer: int, dim: float = 1.0) -> None:
        self.canvas.capsule(self._at(a), self._at(b), ra * self.k, rb * self.k, material, layer, dim)

    def ellipse(self, centre: Point, rx: float, ry: float, material: str, layer: int, angle: float = 0.0,
                dim: float = 1.0) -> None:
        self.canvas.ellipse(self._at(centre), rx * self.k, ry * self.k, material, layer, angle, dim)

    def polygon(self, points, material: str, layer: int, dim: float = 1.0, soft: float = 0.75) -> None:
        self.canvas.polygon([self._at(q) for q in points], material, layer, dim, soft)

    def pixel(self, point: Point, material: str, tone: int = 0) -> None:
        self.canvas.pixel(self._at(point), material, tone)


def _lion_head(cv: Canvas, h: Frame, rig: Rig, layer: int) -> None:
    """The festival head: round and huge, lashed eyes, mirror, horn, fur brows, gaping mouth and beard."""
    cv = _Zoom(cv, h.at(-1.0, -1.0), LION_HEAD_SCALE)  # type: ignore[assignment]
    breathing = not rig.holding                                  # the release frame of 'throw'
    gape = 1.3 if breathing else 0.9
    a = h.angle
    # fur ruff around the back of the head, then the head shell
    _fur(cv, [h.at(-4.6 + 0.2 * k, 4.0 - 1.6 * k) for k in range(6)], 1.6, layer)
    cv.ellipse(h.at(0.4, 0.6), 5.0, 4.6, "silk", layer + 1, angle=a)
    cv.polygon([h.at(1.6, 3.6), h.at(6.6, 2.0), h.at(7.4, -0.4), h.at(2.0, -0.8)], "silk", layer + 1)  # muzzle
    cv.ellipse(h.at(1.6, 2.4), 3.6, 2.0, "gold", layer + 2, angle=a)                                  # gold brow band
    for k in range(4):                                                                                 # scale studs
        cv.ellipse(h.at(-2.6 + 1.6 * k, 4.6 - 0.25 * k), 0.55, 0.5, "jade", layer + 3)
    cv.capsule(h.at(0.4, 4.6), h.at(1.0, 6.8), 0.9, 0.35, "gold", layer + 2)                          # single horn
    cv.ellipse(h.at(0.8, 3.6), 0.8, 0.8, "glow", layer + 4)                                           # forehead mirror
    # the great eye: white, dark pupil, gold lid and long lashes, a fur brow over it
    cv.ellipse(h.at(3.4, 1.6), 1.6, 1.3, "white", layer + 4, angle=a)
    cv.ellipse(h.at(3.9, 1.4), 0.75, 0.9, "pupil", layer + 5, angle=a)
    cv.pixel(h.at(3.6, 1.9), "white", 3)
    cv.capsule(h.at(2.0, 2.6), h.at(4.8, 2.7), 0.45, 0.35, "gold", layer + 5)
    for k in range(4):
        root = h.at(2.4 + 0.7 * k, 2.8)
        cv.capsule(root, h.at(2.2 + 0.9 * k, 3.9), 0.14, 0.08, "pupil", layer + 6)
    _fur(cv, [h.at(1.8 + 0.9 * k, 3.4 + 0.15 * k) for k in range(4)], 0.9, layer + 6)
    # mouth: gold lips, dark throat, white teeth, a red tongue curling out
    jaw_tip = h.at(6.8, -1.2 - 2.6 * gape)
    cv.polygon([h.at(1.6, -1.2), jaw_tip, h.at(6.2, -0.6 - 1.8 * gape), h.at(1.8, 0.2)], "silk", layer + 2)
    cv.polygon([h.at(2.2, -0.6), h.at(7.2, -0.6), jaw_tip, h.at(1.8, -1.2)], "mouth", layer + 3)
    cv.capsule(h.at(2.0, -0.4), h.at(7.2, -0.3), 0.55, 0.55, "gold", layer + 4)                       # upper lip
    cv.capsule(h.at(2.0, -1.4), jaw_tip, 0.5, 0.45, "gold", layer + 4)                                  # lower lip
    for k in range(4):
        x = 3.0 + 1.1 * k
        cv.polygon([h.at(x, -0.6), h.at(x + 0.45, -1.5), h.at(x + 0.9, -0.6)], "white", layer + 5)
    cv.capsule(h.at(4.0, -1.6 - gape), h.at(6.6, -2.4 - 1.4 * gape), 0.55, 0.4, "silk", layer + 5)    # tongue
    # fluffy beard under the jaw
    _fur(cv, [lerp(h.at(1.4, -2.0), jaw_tip, 0.2 * k) for k in range(5)], 1.3, layer + 6)
    if breathing and cv.detail >= 2:
        cv.ellipse(h.at(6.4, -1.6), 1.7, 1.1, "fire", layer + 4)


# The festival costume's long body: a cloth tube that wraps the dancer's own
# body, arches back over a hump and then drags along the ground, ending in a
# fanned tail. The dancer is the thick front of the tail.
DRAGON_LENGTH = 56.0                  # units from the dancer's back to the tail tip
DRAGON_GIRTH = 7.0                    # tube radius around the dancer's chest (units)
DRAGON_TIP_GIRTH = 1.5                # tube radius at the tail (units)
DRAGON_SAMPLES = 34                   # points along the spine: more is smoother
DRAGON_TAPER = 1.3                    # how the girth falls off: above 1 keeps the front full longer


def dragon_girth(share: float) -> float:
    """Tube radius at ``share`` of the way from the chest (0) to the tail tip (1)."""
    return DRAGON_GIRTH + (DRAGON_TIP_GIRTH - DRAGON_GIRTH) * share ** DRAGON_TAPER


def _catmull_rom(points: list[Point], samples: int) -> list[Point]:
    """``samples`` points along a smooth curve through ``points`` (ends included)."""
    ext = [points[0], *points, points[-1]]
    out: list[Point] = []
    spans = len(points) - 1
    for k in range(samples):
        u = k / (samples - 1) * spans
        i = min(int(u), spans - 1)
        s = u - i
        p0, p1, p2, p3 = ext[i], ext[i + 1], ext[i + 2], ext[i + 3]
        out.append(tuple(                                                        # type: ignore[arg-type]
            0.5 * (2 * p1[c] + (p2[c] - p0[c]) * s + (2 * p0[c] - 5 * p1[c] + 4 * p2[c] - p3[c]) * s * s
                   + (3 * p1[c] - p0[c] - 3 * p2[c] + p3[c]) * s ** 3) for c in (0, 1)))
    return out


def dragon_spine(j: Joints, rig: Rig, t: Frame) -> list[Point]:
    """The body's centre line, from the dancer's chest to the tail tip.

    The first stretch runs down the dancer's torso (the costume wraps it); the rest is placed against the ground
    (``y`` = 0 is the floor) so it drags whatever the dancer does. A ripple
    runs along it with ``rig.wave``; ``rig.flow`` (the wind of a run or a
    leap) lifts the hump.
    """
    back_x = j.pelvis[0]
    lift = 0.06 * rig.flow
    rise = [math.sin(rig.wave - 1.3 * k) for k in range(5)]
    keys = [
        t.at(0.4, 0.4),                                                    # around the chest
        t.at(-2.0, -5.6),                                                  # the costume's waist
        (back_x - 14.0, -16.0 - lift - 1.2 * rise[0]),                     # the hump
        (back_x - 24.0, -8.0 - 0.6 * lift - 1.0 * rise[1]),
        (back_x - 34.0, -0.85 * dragon_girth(0.62) - 0.8 * max(0.0, rise[2])),  # lying on the floor
        (back_x - 44.0, -0.85 * dragon_girth(0.78) - 1.4 * max(0.0, rise[3])),
        (back_x - DRAGON_LENGTH + 3.0, -3.2 - 1.6 * max(0.0, rise[4])),
        (back_x - DRAGON_LENGTH, -6.0 - 0.8 * rise[4]),                    # the tip flicks up
    ]
    return _catmull_rom(keys, DRAGON_SAMPLES)


def _dragon_body(cv: Canvas, j: Joints, rig: Rig, t: Frame, layer: int) -> None:
    """Red silk tube, gold belly, scales and jade studs, a fur ridge, a fanned fur tail."""
    spine = dragon_spine(j, rig, t)
    n = len(spine)
    girth = [dragon_girth(k / (n - 1)) for k in range(n)]
    ups: list[Point] = []                                     # the side of the tube facing the sky
    for k in range(n):
        a, b_ = spine[max(0, k - 1)], spine[min(n - 1, k + 1)]
        d = unit(sub(b_, a))                                  # runs backwards (towards the tail)
        up = (d[1], -d[0])
        ups.append(up if up[1] <= 0 else (-up[0], -up[1]))   # the normal pointing up the screen
    for k in range(n - 1):
        cv.capsule(spine[k], spine[k + 1], girth[k], girth[k + 1], "silk", layer)
        lo_a, lo_b = add(spine[k], ups[k], -0.55 * girth[k]), add(spine[k + 1], ups[k + 1], -0.55 * girth[k + 1])
        cv.capsule(lo_a, lo_b, 0.42 * girth[k], 0.42 * girth[k + 1], "gold", layer + 1)        # belly
    for k in range(2, n - 2, 2):                                                               # scales
        r = girth[k]
        cv.ellipse(add(spine[k], ups[k], 0.15 * r), 0.55 * r, 0.45 * r, "gold", layer + 2)
        cv.ellipse(add(spine[k], ups[k], 0.25 * r), 0.32 * r, 0.26 * r, "silk", layer + 3)
        if k % 4 == 0:
            cv.ellipse(add(spine[k + 1], ups[k + 1], 0.45 * r), 0.22 * r, 0.22 * r, "jade", layer + 3)
    _fur(cv, [add(spine[k], ups[k], 0.9 * girth[k]) for k in range(1, n - 1, 2)],
         1.0, layer + 4)                                                                       # fur ridge
    front = n // 6
    _fur(cv, [add(spine[k], ups[k], -0.92 * girth[k]) for k in range(front + 1)], 1.3, layer + 4)  # hem
    # the tail: a fan of fur and gold plumes around the tip
    tip, back = spine[-1], unit(sub(spine[-1], spine[-3]))
    for k, spread in enumerate((-50.0, -20.0, 10.0, 40.0)):
        a = math.radians(spread + 8.0 * math.sin(rig.wave + k))
        d = (back[0] * math.cos(a) - back[1] * math.sin(a), back[0] * math.sin(a) + back[1] * math.cos(a))
        cv.capsule(tip, add(tip, d, 7.5), 1.6, 0.5, "gold" if k % 2 else "silk", layer + 5)
        _fur(cv, [add(tip, d, 5.0), add(tip, d, 7.8)], 1.4, layer + 6)
    _fur(cv, [tip, add(tip, back, 1.4)], 2.0, layer + 7)                                       # pom-pom


def draw_warden(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    _warden_arm(cv, j, 1, 8, FAR)
    dancer = (("silk", 2.4, 2.0), ("silk", 1.9, 1.5), ("claw", 1.5, 1.0))
    leg(cv, j, 1, 10, FAR, *dancer)
    _fur(cv, [lerp(j.knees[1], j.ankles[1], 0.75), lerp(j.knees[1], j.ankles[1], 0.9)], 1.8, 11, FAR)  # fur leggings
    _dragon_body(cv, j, rig, t, 14)                                              # wraps the dancer
    leg(cv, j, 0, 30, 1.0, *dancer)
    _fur(cv, [lerp(j.knees[0], j.ankles[0], 0.75), lerp(j.knees[0], j.ankles[0], 0.9)], 1.8, 31)
    _lion_head(cv, h, rig, 34)
    _warden_arm(cv, j, 0, 46, 1.0)


def fireball(cv: Canvas, centre: Point, flicker: float, layer: int) -> None:
    """The Dragon Warden's breath: a burning ball with a trailing flame."""
    cv.ellipse(add(centre, (-3.2, 0.0)), 2.2 + flicker, 1.4, "mane", layer)
    cv.ellipse(centre, 2.8, 2.4 + flicker * 0.5, "fire", layer + 1)
    cv.ellipse(add(centre, (0.6, 0.2)), 1.4, 1.2, "glow", layer + 2)


WARDEN_STAND = Rig(crouch=0.08, lean=14, head=-8, thigh=(20, -14), knee=(18, 14), shoulder=(34, 6),
                   elbow=(60, 50), flow=15)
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
    "leap": (Rig(lean=12, thigh=(70, 34), knee=(96, 80), foot=(10, 20), shoulder=(110, 40), elbow=(40, 50),
                 flow=120),),
}


def _weathered(materials: dict[str, Material]) -> dict[str, Material]:
    """The same materials as plain weathered stone: grey tones, nothing glowing."""
    def grey(colour: tuple[int, int, int]) -> tuple[int, int, int]:
        v = int(0.30 * colour[0] + 0.55 * colour[1] + 0.15 * colour[2])
        return int(v * 0.95), int(v * 0.95), v

    return {name: Material(tuple(grey(c) for c in m.ramp)) for name, m in materials.items()}  # type: ignore[misc]


# ------------------------------------------------------------ Terracotta archer
ARCHER_MATERIALS = {
    "clay": Material(((70, 38, 26), (126, 72, 48), (174, 112, 78), (214, 160, 120))),
    "armour": Material(((54, 34, 26), (98, 64, 46), (138, 98, 70), (180, 140, 104))),
    "rivet": Material(((60, 40, 22), (110, 84, 46), (160, 128, 74), (206, 178, 120))),
    "robe": Material(((52, 28, 34), (96, 52, 56), (140, 82, 80), (182, 122, 112))),   # faded red paint
    "paint": Material(((24, 44, 50), (44, 80, 86), (70, 118, 118), (112, 160, 150))),  # faded green paint
    "wood": Material(((40, 24, 12), (82, 52, 26), (126, 86, 46), (170, 124, 72))),
    "bronze": Material(((58, 40, 18), (118, 86, 38), (176, 136, 64), (226, 192, 118)), shine=0.1),
    "string": Material(((150, 140, 120),) * 4),
    "eye": Material(((30, 16, 12),) * 4),
}
ARCHER_BUILD = Build(head=3.1, neck=1.2, torso=9.0, shoulder=3.8, hip=2.8, thigh=7.0, shin=6.8, ankle=1.2,
                     upper_arm=5.0, forearm=4.6, foot=3.0)


def crossbow(cv: Canvas, grip: Point, aim: float, layer: int, drawn: bool = True) -> None:
    """A crossbow held at ``grip``, pointing ``aim`` degrees (0 = forward)."""
    d = (math.cos(math.radians(aim)), -math.sin(math.radians(aim)))
    n = (-d[1], d[0])
    butt, nose = add(grip, d, -3.0), add(grip, d, 6.5)
    cv.capsule(butt, nose, 0.7, 0.55, "wood", layer)                                  # stock
    cv.capsule(add(grip, d, -0.6), add(add(grip, d, -0.6), n, -1.6), 0.35, 0.35, "bronze", layer)  # trigger
    bow_mid = add(nose, d, -0.8)
    tips = (add(add(bow_mid, n, 4.0), d, -1.6), add(add(bow_mid, n, -4.0), d, -1.6))
    for tip in tips:
        cv.capsule(bow_mid, tip, 0.5, 0.3, "wood", layer + 1)                         # bow arms
    pull = add(grip, d, 0.4) if drawn else add(bow_mid, d, -1.2)
    for tip in tips:
        cv.capsule(tip, pull, 0.12, 0.12, "string", layer + 2)
    if drawn:
        cv.capsule(pull, add(nose, d, 1.4), 0.22, 0.18, "bronze", layer + 2)          # the bolt, loaded


def _archer_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    s, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s, e, 1.3, 1.1, "robe", layer, dim)
    cv.capsule(e, w, 1.0, 0.9, "clay", layer, dim)
    cv.capsule(lerp(e, w, 0.8), w, 1.1, 1.0, "robe", layer, dim)                       # cuff
    cv.ellipse(fist_at(j, i, 0.6), 1.1, 1.0, "clay", layer, dim=dim)


def _lamellar(cv: Canvas, t: Frame, p: Frame, layer: int) -> None:
    """Armour of small plates laced in rows, with bronze rivets."""
    cv.polygon([t.at(-2.6, 1.8), t.at(2.8, 1.8), t.at(2.9, -2.0), p.at(2.6, 0.6), p.at(-2.4, 0.6),
                t.at(-2.8, -2.0)], "armour", layer)
    for row in range(4):
        y = 1.0 - 1.4 * row
        for col in range(4):
            x = -1.9 + 1.3 * col + (0.6 if row % 2 else 0.0)
            cv.ellipse(t.at(x, y), 0.18, 0.18, "rivet", layer + 1)
        cv.capsule(t.at(-2.6, y - 0.7), t.at(2.8, y - 0.7), 0.08, 0.08, "clay", layer + 1)
    cv.capsule(t.at(-2.4, 2.0), t.at(2.6, 2.0), 0.5, 0.5, "paint", layer + 1)          # painted collar


def _archer_head(cv: Canvas, h: Frame, layer: int) -> None:
    cv.ellipse(h.at(0.7, -0.1), 2.3, 2.6, "clay", layer, angle=h.angle)
    cv.polygon([h.at(1.0, -1.2), h.at(2.8, -0.9), h.at(2.6, -2.2), h.at(1.2, -2.6)], "clay", layer)     # square jaw
    cv.polygon([h.at(2.8, 0.2), h.at(3.3, -0.6), h.at(2.8, -0.7)], "clay", layer)                        # nose
    cv.ellipse(h.at(-0.9, 1.3), 1.9, 1.5, "armour", layer + 1, angle=h.angle)                            # combed hair
    for k in range(3):
        cv.capsule(h.at(-2.2 + 0.8 * k, 2.4), h.at(-1.6 + 0.8 * k, 0.6), 0.08, 0.08, "rivet", layer + 2)
    cv.ellipse(h.at(-1.2, 3.0), 1.1, 0.9, "armour", layer + 2)                                           # topknot
    cv.capsule(h.at(-2.1, 2.7), h.at(-0.3, 3.2), 0.28, 0.28, "paint", layer + 3)                         # hair tie
    if cv.detail >= 3:
        cv.capsule(h.at(1.7, 0.25), h.at(2.5, 0.2), 0.18, 0.14, "eye", layer + 3)                        # calm eye
        cv.capsule(h.at(1.5, 0.8), h.at(2.6, 0.75), 0.16, 0.1, "armour", layer + 3)                      # brow
        cv.capsule(h.at(1.9, -1.0), h.at(2.9, -0.9), 0.2, 0.12, "armour", layer + 3)                     # moustache
    else:
        cv.pixel(h.at(2.1, 0.25), "eye")


def draw_archer(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    trousers, shin, shoe = ("robe", 1.9, 1.6), ("clay", 1.4, 1.1), ("armour", 1.2, 0.9)
    leg(cv, j, 1, 10, FAR, trousers, shin, shoe)
    _archer_arm(cv, j, 1, 12, FAR)
    # long robe skirt under the armour
    bottom, side, _ = flap(j, 1, b.thigh * 0.85, 0.3)
    cv.polygon([p.at(-2.8, 1.0), p.at(2.8, 1.0), add(bottom, side, 2.6), add(bottom, side, -2.8)], "robe", 18)
    _lamellar(cv, t, p, 20)
    cv.capsule(p.at(-2.6, 0.9), p.at(2.6, 0.9), 0.7, 0.7, "paint", 23)                                  # sash
    leg(cv, j, 0, 30, 1.0, trousers, shin, shoe)
    bottom, side, _ = flap(j, 0, b.thigh * 0.8, 0.3)
    cv.polygon([p.at(-1.0, 1.0), p.at(2.8, 1.0), add(bottom, side, 2.4), add(bottom, side, -1.6)], "robe", 32)
    cv.capsule(t.at(0.0, 0.4), j.neck, 1.1, 1.0, "clay", 33)
    _archer_head(cv, h, 34)
    if rig.holding:                                    # the crossbow, levelled from the shoulder
        grip = fist_at(j, 0, 0.6)
        crossbow(cv, grip, -rig.weapon, 42, drawn=rig.flow < 50)
    _archer_arm(cv, j, 0, 44, 1.0)


ARCHER_STAND = Rig(lean=2, thigh=(14, -10), knee=(8, 6), shoulder=(70, 60), elbow=(20, 40), weapon=0, flow=10)
ARCHER_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(ARCHER_STAND, depth=0.012),
    "run": walk_cycle(8, stride=20, knee_lift=26, lean=4, arm=4, elbow=40, flow=20),
    "windup": (Rig(lean=-10, thigh=(26, -18), knee=(14, 8), shoulder=(150, 120), elbow=(30, 40), weapon=-60,
                   flow=20),),
    "strike": (Rig(lean=16, head=-6, thigh=(34, -24), knee=(20, 8), shoulder=(70, 30), elbow=(10, 30), weapon=-20,
                   flow=40),),
    "shoot": (Rig(lean=-4, thigh=(18, -14), knee=(10, 8), shoulder=(84, 74), elbow=(6, 24), weapon=0, flow=60),),
    "stagger": (Rig(lean=-18, head=14, thigh=(-8, 14), knee=(14, 6), shoulder=(40, 90), elbow=(50, 40), tilt=-5,
                    weapon=30, flow=50),),
    "down": (Rig(lean=0, head=-12, thigh=(22, 8), knee=(34, 14), foot=(30, 30), shoulder=(140, 100), elbow=(22, 34),
                 tilt=-90, flow=90, holding=False),),
    "fall": (Rig(lean=4, thigh=(24, -10), knee=(30, 20), shoulder=(100, 50), elbow=(30, 30), weapon=30, flow=90),),
    "leap": (Rig(lean=12, thigh=(70, 34), knee=(96, 80), foot=(10, 20), shoulder=(100, 40), elbow=(40, 50),
                 weapon=30, flow=110),),
    "climb": CLIMB,
}


def draw_chariot(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    """A terracotta war chariot: galloping clay horse, spoked wheel, an archer standing in the car.

    Drawn about the wheel's ground point; ``rig.wave`` is the gallop phase, ``rig.tilt`` tips it over when wrecked.
    """
    phase = rig.wave
    tip = math.radians(rig.tilt)

    def at(x: float, y: float) -> Point:                     # y up, rotated about the ground point by ``tilt``
        return x * math.cos(tip) + y * math.sin(tip), -(-x * math.sin(tip) + y * math.cos(tip))

    bob = 0.8 * math.sin(phase * 2)
    # horse, in front (+x)
    body_c = at(15.0, 14.0 + bob)
    for k, (hip_x, swing, layer, dim) in enumerate(((19.5, 0.0, 2, FAR), (11.5, math.pi, 2, FAR),
                                                    (20.5, math.pi * 0.5, 9, 1.0), (12.5, math.pi * 1.5, 9, 1.0))):
        a_ = math.sin(phase + swing)
        knee = at(hip_x + 2.4 * a_, 7.0 + bob * 0.5 + max(0.0, a_) * 1.5)
        hoof = at(hip_x + 4.0 * a_ - (1.0 if k % 2 else -1.0), 0.6 + max(0.0, a_) * 2.6)
        cv.capsule(at(hip_x, 12.0 + bob), knee, 1.6, 1.0, "clay", layer, dim)
        cv.capsule(knee, hoof, 0.9, 0.7, "clay", layer, dim)
        cv.ellipse(hoof, 0.9, 0.6, "armour", layer, dim=dim)
    cv.ellipse(body_c, 7.0, 3.6, "clay", 5)
    cv.chain([at(8.5, 15.0 + bob), at(6.4, 13.4 + bob), at(5.8, 10.0 + bob)], 0.9, 0.5, "armour", 4)   # knotted tail
    neck_top = at(23.5, 21.5 + bob)
    cv.capsule(at(19.5, 15.5 + bob), neck_top, 2.6, 1.8, "clay", 6)
    cv.capsule(neck_top, at(27.0, 18.6 + bob), 1.6, 1.0, "clay", 7)                                    # head
    cv.capsule(at(19.8, 17.2 + bob), at(23.0, 22.6 + bob), 0.8, 0.6, "armour", 8)                      # cropped mane
    cv.polygon([at(23.4, 22.6 + bob), at(23.9, 24.4 + bob), at(24.6, 22.4 + bob)], "clay", 8)         # ear
    cv.capsule(at(20.2, 15.2 + bob), at(26.6, 18.2 + bob), 0.28, 0.28, "bronze", 9)                   # bridle and rein
    cv.ellipse(at(25.0, 19.6 + bob), 0.3, 0.3, "eye", 9)
    cv.capsule(at(-2.0, 11.0), at(17.0, 17.6 + bob), 0.45, 0.45, "wood", 10)                         # draught pole
    cv.capsule(at(15.5, 18.4 + bob), at(18.5, 18.4 + bob), 0.6, 0.6, "bronze", 10)                     # yoke
    # car, wheel and axle
    cv.polygon([at(-8.0, 7.0), at(4.0, 7.0), at(4.5, 15.5), at(-8.5, 15.0)], "armour", 12)
    cv.capsule(at(-8.0, 15.2), at(4.4, 15.6), 0.6, 0.6, "paint", 13)                                  # painted rail
    for k in range(3):
        cv.ellipse(at(-5.5 + 4.0 * k, 11.0), 0.5, 0.5, "rivet", 13)
    centre, rim = at(-2.0, 7.0), 6.8
    cv.ellipse(centre, rim, rim, "wood", 14)
    cv.ellipse(centre, rim - 1.2, rim - 1.2, "armour", 15)
    for k in range(8):                                                                                  # turning spokes
        angle = phase + k * math.pi / 8 * 2
        cv.capsule(centre, add(centre, (math.cos(angle) * (rim - 1.0), math.sin(angle) * (rim - 1.0))),
                   0.35, 0.35, "wood", 16)
    cv.ellipse(centre, 1.3, 1.3, "bronze", 17)
    # the archer, from the waist up, crossbow levelled over the horse
    hips = at(-2.0, 15.0)
    chest = at(-1.4, 24.0)
    cv.capsule(hips, chest, 3.0, 2.8, "armour", 20)
    for row in range(3):
        cv.capsule(at(-4.4, 17.0 + 2.2 * row), at(1.6, 17.2 + 2.2 * row), 0.1, 0.1, "rivet", 21)
    cv.capsule(at(-4.2, 24.6), at(1.6, 24.8), 0.5, 0.5, "paint", 21)
    head = Frame(at(-1.0, 28.6), unit(sub(at(0.0, 1.0), at(0.0, 0.0))))
    cv.capsule(chest, head.origin, 1.0, 0.9, "clay", 22)
    _archer_head(cv, head, 23)
    if rig.holding:
        hand = at(4.0, 24.0)
        cv.capsule(at(-1.0, 25.0), hand, 1.1, 0.9, "robe", 27)
        crossbow(cv, hand, 0.0, 28, drawn=rig.flow < 50)


CHARIOT_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": (Rig(wave=0.0, flow=10),),
    "run": tuple(Rig(wave=k * math.pi / 4, flow=10) for k in range(8)),
    "stagger": (Rig(wave=0.6, tilt=-6, flow=60),),
    "down": (Rig(wave=0.0, tilt=-24, flow=90, holding=False),),
    "strike": (Rig(wave=0.0, flow=60),),
}


def bolt_shape(cv: Canvas, layer: int) -> None:
    """A crossbow bolt flying right: bronze head, wooden shaft, fletching."""
    cv.capsule((-5.0, 0.0), (3.0, 0.0), 0.3, 0.3, "wood", layer)
    cv.polygon([(3.0, -0.8), (5.0, 0.0), (3.0, 0.8)], "bronze", layer + 1)
    cv.polygon([(-5.0, 0.0), (-3.6, -1.0), (-2.8, 0.0)], "paint", layer + 1)
    cv.polygon([(-5.0, 0.0), (-3.6, 1.0), (-2.8, 0.0)], "paint", layer + 1)


# -------------------------------------------------------------- characters
SOLE = 1.6                           # units the soles reach below the feet


class Scaled:
    """A canvas seen through a uniform scale about the feet, so a figure can be drawn bigger."""

    def __init__(self, canvas: Canvas, k: float):
        self.canvas, self.k, self.detail = canvas, k, canvas.detail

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
    "golem_statue": Character(GOLEM_BUILD, _weathered(GOLEM_MATERIALS), draw_golem, {"stand": (GOLEM_STATUE,)},
                              (124, 82), 74, GOLEM_SCALE),
    "chariot": Character(ARCHER_BUILD, ARCHER_MATERIALS, draw_chariot, CHARIOT_MOVES, (90, 60), 50),
    "archer": Character(ARCHER_BUILD, ARCHER_MATERIALS, draw_archer, ARCHER_MOVES, (88, 60), 52),
    "warden": Character(WARDEN_BUILD, WARDEN_MATERIALS, draw_warden, WARDEN_MOVES, (156, 84), 74),
}


def frame_count(style: str, name: str, cast: dict[str, Character] | None = None) -> int:
    character = (CHARACTERS if cast is None else cast)[style]
    return len(character.moves.get(name) or character.moves["stand"])


def crop(surface: pygame.Surface, anchor: tuple[int, int]) -> tuple[pygame.Surface, tuple[int, int]]:
    """Cut a sprite down to its visible pixels, moving the anchor with it."""
    box = surface.get_bounding_rect()
    if box.w == 0:
        return surface, anchor
    return surface.subsurface(box).copy(), (anchor[0] - box.x, anchor[1] - box.y)


class FigureDrawer:
    """Renders figures on demand and keeps them."""

    def __init__(self, detail: int = 1, cast: dict[str, Character] | None = None) -> None:
        """``cast`` is who can be drawn: the game's characters unless told otherwise."""
        self.detail = detail
        self.cast = CHARACTERS if cast is None else cast
        self._cache: dict[tuple[str, str, int, int, bool], tuple[pygame.Surface, tuple[int, int]]] = {}
        self._pending = [(style, name, k) for style, c in self.cast.items() for name, rigs in c.moves.items()
                         for k in range(len(rigs))]
        self._discs: list[tuple[pygame.Surface, tuple[int, int]]] = []
        self._bolts: list[tuple[pygame.Surface, tuple[int, int]]] = []

    def figure(self, style: str, pose: Pose, flash: bool = False) -> tuple[pygame.Surface, tuple[int, int]]:
        """The sprite for a pose and the pixel of its feet's centre."""
        frame = pose.frame % frame_count(style, pose.name, self.cast)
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
                surface, anchor = self.cast[style].render(pose.name, frame, self.detail)
            self._cache[key] = (surface, anchor)
        return self._cache[key]

    def blit(self, target: pygame.Surface, style: str, pose: Pose, x: float, y: float, flash: bool = False) -> None:
        surface, (ax, ay) = self.figure(style, pose, flash)
        target.blit(surface, (round(x - ax), round(y - ay)))

    def disc(self, spin: int) -> tuple[pygame.Surface, tuple[int, int]]:
        """A ball of dragon fire, in four flickering steps."""
        if not self._discs:
            for k in range(4):
                canvas = Canvas(16, 12, (9, 6), WARDEN_MATERIALS, self.detail)
                fireball(canvas, (0.0, 0.0), (0.0, 0.5, 0.9, 0.4)[k], 0)
                self._discs.append((canvas.to_surface(), (9 * self.detail, 6 * self.detail)))
        return self._discs[spin % 4]

    def bolt(self, left: bool) -> tuple[pygame.Surface, tuple[int, int]]:
        """A crossbow bolt in flight."""
        if not self._bolts:
            canvas = Canvas(12, 4, (6, 2), ARCHER_MATERIALS, self.detail)
            bolt_shape(canvas, 0)
            right = canvas.to_surface()
            self._bolts = [(right, (6 * self.detail, 2 * self.detail)),
                           (pygame.transform.flip(right, True, False), (6 * self.detail, 2 * self.detail))]
        return self._bolts[1 if left else 0]

    def warm(self, budget: float) -> bool:
        """Render waiting sprites for up to ``budget`` seconds; True once all are ready."""
        end = time.perf_counter() + budget
        while self._pending and time.perf_counter() < end:
            style, name, k = self._pending.pop()
            self.figure(style, Pose(name, k, 1))
        return not self._pending
