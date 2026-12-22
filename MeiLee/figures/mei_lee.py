"""Mei Lee: a fitted crimson jacket, navy trousers, a gold sash, and a high bun with a long ponytail."""

from __future__ import annotations

import math
from dataclasses import replace

from ..poses import Build, Joints, Point, Rig, add, breathe, cloth, lerp, run_cycle
from ..raster import Canvas, Material
from .frame import FAR, Frame, fist_at, flap, frames, leg, sub, unit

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
    "pole": Material(((74, 58, 24), (132, 108, 48), (188, 162, 84), (236, 216, 142))),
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


def _reach(shoulder: Point, hand: Point, b: Build) -> tuple[Point, Point]:
    """Elbow and wrist of an arm stretched towards ``hand``, the elbow hanging down."""
    way, far = unit(sub(hand, shoulder)), math.dist(shoulder, hand)
    far = max(abs(b.upper_arm - b.forearm) + 0.4, min(far, b.upper_arm + b.forearm - 0.1))
    along_ = (b.upper_arm ** 2 - b.forearm ** 2 + far ** 2) / (2 * far)
    out = math.sqrt(max(0.0, b.upper_arm ** 2 - along_ ** 2))
    side = (-way[1], way[0]) if way[0] >= 0 else (way[1], -way[0])
    return add(add(shoulder, way, along_), side, out), add(shoulder, way, far)


def draw_mei_punting(cv: Canvas, j: Joints, rig: Rig, b: Build) -> None:
    """Mei Lee with both hands on the punt's pole, which goes down through the water (below her feet)."""
    foot = (rig.extras["foot"], rig.extras["depth"])                       # the pole's lower end
    grip = add(j.shoulders[0], (rig.extras["reach"], rig.extras["grip"]))  # and her upper hand on it
    way = unit(sub(grip, foot))
    hands = grip, add(grip, way, -6.5)
    arms = [_reach(j.shoulders[i], hands[i], b) for i in (0, 1)]
    j = replace(j, elbows=(arms[0][0], arms[1][0]), wrists=(arms[0][1], arms[1][1]))
    top = add(foot, way, POLE_LENGTH)
    cv.capsule(foot, top, 0.62, 0.5, "pole", 38)
    for k in range(1, 8):                                                  # the joints of the bamboo
        joint = add(foot, way, POLE_LENGTH * k / 8)
        cv.capsule(add(joint, way, -0.25), add(joint, way, 0.25), 0.82, 0.82, "pole", 38, 0.8)
    draw_mei(cv, j, rig, b)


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
    "search": (                                                         # on one knee, both hands in it
        Rig(crouch=0.46, lean=34, head=-6, thigh=(88, -26), knee=(98, 150), foot=(6, 40), shoulder=(44, 26),
            elbow=(16, 30), flow=16),
        Rig(crouch=0.47, lean=38, head=-2, thigh=(88, -26), knee=(98, 150), foot=(6, 40), shoulder=(62, 12),
            elbow=(6, 46), flow=20, wave=1.6),
        Rig(crouch=0.46, lean=36, head=-6, thigh=(88, -26), knee=(98, 150), foot=(6, 40), shoulder=(30, 48),
            elbow=(34, 10), flow=24, wave=3.1),
        Rig(crouch=0.47, lean=38, head=-2, thigh=(88, -26), knee=(98, 150), foot=(6, 40), shoulder=(14, 60),
            elbow=(44, 6), flow=20, wave=4.7),
    ),
    "swim": tuple(                                                      # breasting the water, arm over arm
        Rig(lean=8, head=-42, thigh=(18 * s, -18 * s), knee=(20, 20), foot=(40, 40), shoulder=(near, near - 170),
            elbow=(24, 24), tilt=48, flow=40, wave=1.6 * k)
        for k, (s, near) in enumerate(((1, 170), (0.2, 80), (-1, -10), (-0.2, 260)))
    ),
    "hurt": (Rig(crouch=0.05, lean=-26, head=22, thigh=(-10, 20), knee=(20, 10), shoulder=(72, 112),
                 elbow=(50, 40), tilt=-10, flow=96, wave=2.0),),
    "down": (Rig(lean=0, head=-12, thigh=(22, 8), knee=(34, 14), foot=(30, 30), shoulder=(140, 100),
                 elbow=(22, 34), tilt=-90, flow=90, wave=0.5),),
    "getup": (Rig(crouch=0.46, lean=26, thigh=(86, -30), knee=(96, 150), foot=(10, 40), shoulder=(62, 20),
                  elbow=(42, 62), flow=24),),
}

# ---------------------------------------------------------------- the punt
POLE_LENGTH = 58.0                   # of the punt's bamboo pole (units)
RIVERBED = 17.0                      # how far under the punt's deck the pole finds the bottom (units)


def _stroke(share: float) -> Rig:
    """Mei Lee ``share`` (0-1) of the way through a stroke: plunge the pole, push her weight along it, recover."""
    push = min(1.0, max(0.0, (share - 0.12) / 0.55))
    back = max(0.0, (share - 0.67) / 0.33)
    ease = (1 - math.cos(math.pi * push)) / 2 * (1 + math.cos(math.pi * back)) / 2
    lifted = math.sin(math.pi * back) + max(0.0, 1 - share / 0.12) * 0.25
    return Rig(crouch=0.03 + 0.12 * ease, lean=2 + 26 * ease, head=-10 * ease, thigh=(16 + 24 * ease, -10 - 18 * ease),
               knee=(12 + 34 * ease, 6 + 6 * ease), foot=(0, 8 * ease), flow=14 + 22 * ease, wave=math.tau * share,
               extras={"foot": 7 - 25 * ease, "depth": RIVERBED - 11 * lifted, "reach": 6.0 - 1.5 * ease,
                       "grip": -3.5 + 5.0 * ease - 2.5 * lifted})


PUNTING_MOVES: dict[str, tuple[Rig, ...]] = {
    "stand": tuple(replace(r, extras={"foot": 8.0, "depth": RIVERBED, "reach": 5.2, "grip": 1.0})
                   for r in breathe(MEI_STAND)),
    "pole": tuple(_stroke(k / 10) for k in range(10)),
}
