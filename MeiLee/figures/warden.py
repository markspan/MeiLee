"""The Dragon Warden: the dancer in front, under a huge lion-dragon's head, and his fire."""

from __future__ import annotations

import math
from collections.abc import Sequence

from ..poses import Build, Joints, Point, Rig, add, breathe, lerp, walk_cycle
from ..raster import Canvas, Material
from .frame import FAR, Frame, catmull_rom, fist_at, frames, fur, leg, sub, tube, unit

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
    "fire": Material(((255, 176, 48),) * 4, emissive=True),
    "ember": Material(((246, 92, 24),) * 4, emissive=True),
}
WARDEN_BUILD = Build(head=4.6, neck=2.0, torso=11.0, shoulder=5.0, hip=3.4, thigh=9.0, shin=8.8, ankle=1.4,
                     upper_arm=7.0, forearm=6.4, foot=3.6)


def _warden_arm(cv: Canvas, j: Joints, i: int, layer: int, dim: float) -> None:
    """The dancer's arm in a red sleeve with a fur cuff, ending in a gold-clawed paw."""
    s_, e, w = j.shoulders[i], j.elbows[i], j.wrists[i]
    cv.capsule(s_, e, 1.8, 1.5, "silk", layer, dim)
    cv.capsule(e, w, 1.5, 1.3, "silk", layer, dim)
    fur(cv, [lerp(e, w, 0.7), lerp(e, w, 0.85)], 1.6, layer + 1, dim)
    tip, paw = unit(sub(w, e)), fist_at(j, i, 0.5)
    cv.ellipse(paw, 1.5, 1.3, "gold", layer + 1, dim=dim)
    for k in (-1.0, 0.0, 1.0):
        root = add(paw, (-tip[1] * k * 0.9, tip[0] * k * 0.9))
        cv.capsule(root, add(root, tip, 1.6), 0.4, 0.12, "claw", layer + 2, dim)


LION_HEAD_SCALE = 1.35                 # the festival head is bigger than any natural head


class _Zoom:
    """A canvas seen through a uniform scale about one point (to draw a part bigger)."""

    def __init__(self, canvas: Canvas, centre: Point, k: float) -> None:
        self.canvas, self.centre, self.k, self.detail = canvas, centre, k, canvas.detail

    def _at(self, p: Point) -> Point:
        return (self.centre[0] + (p[0] - self.centre[0]) * self.k, self.centre[1] + (p[1] - self.centre[1]) * self.k)

    def capsule(self, a: Point, b: Point, ra: float, rb: float, material: str, layer: int, dim: float = 1.0) -> None:
        self.canvas.capsule(self._at(a), self._at(b), ra * self.k, rb * self.k, material, layer, dim)

    def ellipse(self, centre: Point, rx: float, ry: float, material: str, layer: int, angle: float = 0.0,
                dim: float = 1.0) -> None:
        self.canvas.ellipse(self._at(centre), rx * self.k, ry * self.k, material, layer, angle, dim)

    def polygon(self, points: Sequence[Point], material: str, layer: int, dim: float = 1.0, soft: float = 0.75) -> None:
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
    fur(cv, [h.at(-4.6 + 0.2 * k, 4.0 - 1.6 * k) for k in range(6)], 1.6, layer)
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
    fur(cv, [h.at(1.8 + 0.9 * k, 3.4 + 0.15 * k) for k in range(4)], 0.9, layer + 6)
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
    fur(cv, [lerp(h.at(1.4, -2.0), jaw_tip, 0.2 * k) for k in range(5)], 1.3, layer + 6)
    if breathing and cv.detail >= 2:
        cv.ellipse(h.at(6.4, -1.6), 1.7, 1.1, "fire", layer + 4)


def _dragon_cape(cv: Canvas, j: Joints, t: Frame, layer: int) -> None:
    """The front dancer's part of the costume: a tube from the chest to the waist with a fur hem."""
    waist = add(j.pelvis, (-3.5, 0.5))
    spine = catmull_rom([t.at(0.4, 0.4), t.at(-2.0, -5.6), waist, add(waist, (-3.5, 0.4))], 10)
    girth = [7.0 - 0.2 * k / 9 for k in range(10)]
    ups = tube(cv, spine, girth, layer, bare=4)
    fur(cv, [add(spine[k], ups[k], -0.92 * girth[k]) for k in range(6)], 1.3, layer + 4)      # front hem
    end = spine[-1]
    fur(cv, [(end[0] - 5.2 * math.cos(math.radians(a)), end[1] + 7.0 * math.sin(math.radians(a)))
              for a in range(-80, 81, 20)], 1.5, layer + 5)                                    # the hem over the body


def draw_warden(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    p, t, h = frames(j)
    _warden_arm(cv, j, 1, 8, FAR)
    dancer = (("silk", 2.4, 2.0), ("silk", 1.9, 1.5), ("claw", 1.5, 1.0))
    leg(cv, j, 1, 10, FAR, *dancer)
    fur(cv, [lerp(j.knees[1], j.ankles[1], 0.75), lerp(j.knees[1], j.ankles[1], 0.9)], 1.8, 11, FAR)  # fur leggings
    _dragon_cape(cv, j, t, 14)                                                   # wraps the dancer
    leg(cv, j, 0, 30, 1.0, *dancer)
    fur(cv, [lerp(j.knees[0], j.ankles[0], 0.75), lerp(j.knees[0], j.ankles[0], 0.9)], 1.8, 31)
    _lion_head(cv, h, rig, 34)
    _warden_arm(cv, j, 0, 46, 1.0)


def fireball(cv: Canvas, centre: Point, flicker: float, layer: int) -> None:
    """The Dragon Warden's breath: a burning ball with a trailing flame."""
    cv.capsule(centre, add(centre, (-5.0 - 1.6 * flicker, 0.9 * flicker)), 2.8, 0.3, "ember", layer)
    cv.capsule(add(centre, (0.0, 1.2)), add(centre, (-4.4 + flicker, 2.0)), 1.6, 0.25, "ember", layer)
    cv.ellipse(centre, 3.3, 2.9 + flicker * 0.4, "ember", layer)
    cv.capsule(add(centre, (0.4, 0.0)), add(centre, (-3.4 - flicker, -0.4 * flicker)), 2.1, 0.3, "fire", layer + 1)
    cv.ellipse(add(centre, (0.9, 0.0)), 1.3, 1.2, "glow", layer + 2)


WARDEN_STAND = Rig(crouch=0.08, lean=14, head=-8, thigh=(20, -14), knee=(18, 14), shoulder=(34, 6),
                   elbow=(60, 50), flow=15)
WARDEN_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": breathe(WARDEN_STAND, depth=0.012),
    "run": walk_cycle(8, stride=22, knee_lift=30, lean=4, arm=12, elbow=34, flow=35),
    "windup": (Rig(lean=-10, thigh=(28, -20), knee=(16, 8), shoulder=(170, -20), elbow=(20, 30), flow=30),),
    "strike": (Rig(lean=18, head=-6, thigh=(34, -26), knee=(20, 8), shoulder=(96, -30), elbow=(0, 40), flow=50),),
    "duck": (Rig(crouch=0.44, lean=40, head=-6, thigh=(84, 56), knee=(118, 122), foot=(0, -24),
                 shoulder=(112, 84), elbow=(74, 80), flow=10),),
    "brace": (                                                 # the hind legs gather, then kick out behind
        Rig(crouch=0.1, lean=2, head=-16, thigh=(26, -16), knee=(26, 22), shoulder=(30, -20), elbow=(60, 50)),
        Rig(crouch=0.22, lean=40, head=-22, thigh=(58, -6), knee=(62, 44), shoulder=(70, 40), elbow=(16, 24)),
    ),
    "throw": (
        Rig(lean=-6, thigh=(24, -20), knee=(14, 8), shoulder=(-42, 30), elbow=(102, 40), flow=25),
        Rig(lean=14, thigh=(32, -24), knee=(18, 8), shoulder=(86, -20), elbow=(6, 30), flow=40, holding=False),
    ),
    "inhale": (                                                # rears back, chest full of fire
        Rig(crouch=0.12, lean=-12, head=-12, thigh=(30, -16), knee=(26, 20), shoulder=(-30, -46), elbow=(64, 58)),
        Rig(crouch=0.05, lean=-20, head=-16, thigh=(26, -20), knee=(18, 14), shoulder=(-44, -60), elbow=(80, 72)),
    ),
    "rear": (                                                  # spits fire at the sky
        Rig(crouch=0.2, lean=10, head=14, thigh=(44, -14), knee=(50, 34), shoulder=(20, -20), elbow=(70, 60)),
        Rig(lean=-24, head=-46, thigh=(20, -18), knee=(8, 6), shoulder=(-30, -60), elbow=(20, 30), flow=50,
            holding=False),
    ),
    "crouch": (Rig(crouch=0.4, lean=44, head=-34, thigh=(88, 40), knee=(112, 104), foot=(0, -20),
                   shoulder=(-20, -50), elbow=(40, 30), flow=10),),
    "dazed": tuple(                                            # out of breath: doubled up, head swaying
        Rig(crouch=0.2 + 0.02 * bob, lean=46 + 3 * bob, head=18 + 10 * sway, thigh=(40, -8), knee=(48, 30),
            shoulder=(34 + 5 * sway, 14), elbow=(14, 20), flow=5)
        for sway, bob in ((0, 0), (0.8, 0.6), (1, 1), (0.8, 0.6), (0, 0), (-0.8, 0.6), (-1, 1), (-0.8, 0.6))),
    "roar": tuple(
        Rig(lean=-16 + k, head=-26 - 5 * k, thigh=(32, -28), knee=(18, 12), shoulder=(74 + 8 * k, -96 - 8 * k),
            elbow=(24, 20), flow=60 + 20 * k, holding=False) for k in (0, 1)),
    "stagger": (Rig(lean=-18, head=14, thigh=(-8, 14), knee=(14, 6), shoulder=(40, 90), elbow=(50, 40), tilt=-5,
                    flow=50),),
    "down": (Rig(crouch=0.46, lean=30, head=34, thigh=(70, -10), knee=(76, 120), foot=(0, 60),
                 shoulder=(50, 10), elbow=(10, 30), flow=0, holding=False),),
    "fall": (Rig(lean=4, thigh=(24, -10), knee=(30, 20), shoulder=(100, 50), elbow=(30, 30), flow=90),),
    "leap": (Rig(lean=12, thigh=(70, 34), knee=(96, 80), foot=(10, 20), shoulder=(110, 40), elbow=(40, 50),
                 flow=120),),
}
